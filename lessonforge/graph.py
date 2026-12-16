"""The loop, as a LangGraph state machine.

    load -> plan -> generate -> evaluate --pass--------------------> ship -----> reflect -> END
                       ^          |--fail, attempts left--> revise --^ (to generate)
                       |          '--fail, out of attempts---------> escalate -> reflect -> END
                       '--------------------- revise

Termination is structural, not hoped for: `route` sends to `revise` only while
attempt < max_attempts, and every other edge moves toward END.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel

from lessonforge import prompts
from lessonforge.checks_code import run_code_checks
from lessonforge.checks_judge import JUDGE_CHECKS, run_llm_checks
from lessonforge.knowledge import Reference, load_reference
from lessonforge.llm import LLM, call_json
from lessonforge.memory import Memory
from lessonforge.models import Evaluation, GeneratorOutput, Lesson, LessonPlan
from lessonforge.render import to_markdown


class State(TypedDict, total=False):
    topic: str
    run_id: str
    max_attempts: int
    ref: Reference
    memory: Memory
    plan: LessonPlan
    attempt: int
    lesson: Lesson
    change_logs: list[list[str]]
    lessons: list[Lesson]
    evaluations: list[Evaluation]
    feedback: str
    status: str
    final_index: int
    learned: list[dict[str, Any]]


class Agents:
    """Writer and judge may be different models: a model grading its own prose is lenient."""

    def __init__(self, writer: LLM, judge: LLM):
        self.writer, self.judge = writer, judge


class _Reflection(BaseModel):
    guideline: str
    rationale: str = ""


def build_graph(agents: Agents):
    def load(state: State) -> State:
        return {
            "ref": load_reference(state["topic"]),
            "memory": state.get("memory") or Memory.load(),
            "attempt": 0, "lessons": [], "evaluations": [], "change_logs": [], "learned": [],
        }

    def plan(state: State) -> State:
        guidelines = [g.text for g in state["memory"].active_guidelines()]
        p = call_json(agents.writer, prompts.planner_system(),
                      prompts.planner_user(state["ref"], guidelines), LessonPlan, temperature=0.4)
        return {"plan": p}

    def generate(state: State) -> State:
        attempt = state["attempt"] + 1
        guidelines = [g.text for g in state["memory"].active_guidelines()]
        previous = state["lessons"][-1] if state["lessons"] else None
        out = call_json(
            agents.writer,
            prompts.generator_system(guidelines),
            prompts.generator_user(state["ref"], state["plan"], state.get("feedback"), previous),
            GeneratorOutput,
            temperature=0.7 if attempt == 1 else 0.4,
        )
        return {
            "attempt": attempt, "lesson": out.lesson,
            "lessons": [*state["lessons"], out.lesson],
            "change_logs": [*state["change_logs"], out.change_log],
        }

    def evaluate(state: State) -> State:
        lesson, ref, mem = state["lesson"], state["ref"], state["memory"]
        results = run_code_checks(lesson, ref)
        results += run_llm_checks(agents.judge, to_markdown(lesson), ref, mem.notes_for_judges())
        ev = Evaluation(attempt=state["attempt"], results=results)
        mem.record_evaluation(results, state["attempt"])
        return {"evaluations": [*state["evaluations"], ev]}

    def route(state: State) -> str:
        if state["evaluations"][-1].passed:
            return "ship"
        return "revise" if state["attempt"] < state["max_attempts"] else "escalate"

    def revise(state: State) -> State:
        """Feedback is assembled by code from the verdicts - no LLM paraphrase between the judge
        and the writer, so nothing the judge said is softened or lost."""
        ev = state["evaluations"][-1]
        lines = []
        for r in ev.failures:
            lines.append(f"[{r.id}] {r.name} - FAILED: {r.reason}")
            lines += [f"    evidence: {e}" for e in r.evidence[:6]]
            if r.fix_hint:
                lines.append(f"    fix: {r.fix_hint}")
        passed = ", ".join(f"{r.id}" for r in ev.results if r.passed)
        lines.append(f"\nThese checks PASSED - keep them passing: {passed}")
        return {"feedback": "\n".join(lines)}

    def ship(state: State) -> State:
        return {"status": "shipped", "final_index": len(state["lessons"]) - 1}

    def escalate(state: State) -> State:
        """Out of attempts. Nothing ships; the best draft goes to a human, flagged as such.
        'Best' never trades accuracy for polish: factual failures rank worst."""
        def badness(i: int):
            fails = {r.id for r in state["evaluations"][i].failures}
            return ("A1" in fails, "A2" in fails, len(fails), -i)
        best = min(range(len(state["lessons"])), key=badness)
        return {"status": "needs_human_review", "final_index": best}

    def reflect(state: State) -> State:
        """Self-evolution step: score the guidelines that were in play, then learn a new one for
        any check that keeps failing on the first attempt with no working guideline."""
        mem, evs = state["memory"], state["evaluations"]
        first_failed = {r.id for r in evs[0].failures}
        failed_any = {r.id for ev in evs for r in ev.failures}
        mem.score_guidelines(first_failed)
        names = {c.id: (c.name, c.criterion) for c in JUDGE_CHECKS}
        learned = []
        for cid in mem.checks_needing_a_lesson(failed_any):
            name, criterion = names.get(cid, (cid, "see code check " + cid))
            retired = [g.text for g in mem.guidelines if g.target_check == cid and not g.active]
            user = (f"CHECK {cid}: {name}\nCRITERION: {criterion}\n\nRECENT FAILURE REASONS:\n"
                    + "\n".join(f"- {r}" for r in mem.failures.get(cid, []))
                    + "\n\nGUIDELINES ALREADY TRIED THAT DID NOT FIX IT:\n"
                    + ("\n".join(f"- {t}" for t in retired) or "- (none)"))
            rf = call_json(agents.writer, prompts.reflect_system(), user, _Reflection)
            g = mem.add_guideline(rf.guideline, cid, "reflection")
            if g:
                learned.append({"check": cid, "guideline": g.text, "rationale": rf.rationale})
        return {"learned": learned}

    g = StateGraph(State)
    for name, fn in [("load", load), ("plan", plan), ("generate", generate),
                     ("evaluate", evaluate), ("revise", revise), ("ship", ship),
                     ("escalate", escalate), ("reflect", reflect)]:
        g.add_node(name, fn)
    g.set_entry_point("load")
    g.add_edge("load", "plan")
    g.add_edge("plan", "generate")
    g.add_edge("generate", "evaluate")
    g.add_conditional_edges("evaluate", route,
                            {"ship": "ship", "revise": "revise", "escalate": "escalate"})
    g.add_edge("revise", "generate")
    g.add_edge("ship", "reflect")
    g.add_edge("escalate", "reflect")
    g.add_edge("reflect", END)
    return g.compile()


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def _initial(topic: str, max_attempts: int, memory: Memory | None) -> State:
    """max_attempts=3 means one first try plus at most two retries."""
    if not 1 <= max_attempts <= 3:
        raise ValueError("max_attempts must be 1-3 (the brief allows at most 2 retries)")
    init: State = {"topic": topic, "run_id": new_run_id(), "max_attempts": max_attempts}
    if memory is not None:
        init["memory"] = memory
    return init


def run(topic: str, agents: Agents, *, max_attempts: int = 3,
        memory: Memory | None = None) -> State:
    return build_graph(agents).invoke(_initial(topic, max_attempts, memory),
                                      {"recursion_limit": 40})


def stream(topic: str, agents: Agents, *, max_attempts: int = 3,
           memory: Memory | None = None) -> Iterator[tuple[str, State]]:
    """The same run, yielding (node, state so far) as each node finishes - for a live view.
    No key has a reducer, so merging each node's update reproduces invoke()'s final state."""
    state = _initial(topic, max_attempts, memory)
    for chunk in build_graph(agents).stream(dict(state), {"recursion_limit": 40},
                                            stream_mode="updates"):
        for node, update in chunk.items():
            state.update(update or {})
            yield node, state
