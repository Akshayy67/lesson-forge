"""Run artifacts: the shipped lesson, every attempt, and the rejection log (what failed, why, and
what changed on the retry). Written for a human reviewer first, a machine second."""

from __future__ import annotations

import json
import os
from pathlib import Path

from lessonforge.graph import State
from lessonforge.llm import STATS
from lessonforge.memory import RunSummary, now
from lessonforge.models import Evaluation
from lessonforge.render import to_markdown

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def _mark(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _flips(prev: Evaluation, cur: Evaluation) -> list[str]:
    before = {r.id: r.passed for r in prev.results}
    out = []
    for r in cur.results:
        if before.get(r.id) is not None and before[r.id] != r.passed:
            out.append(f"{r.id} {_mark(before[r.id])} -> {_mark(r.passed)}")
    return out


def rejection_log_md(state: State) -> str:
    evs, logs = state["evaluations"], state["change_logs"]
    status = state["status"]
    head = (f"# Rejection log - {state['ref'].topic}\n\n"
            f"- Run: `{state['run_id']}`\n- Outcome: **{status}** after {len(evs)} attempt(s)\n"
            f"- Shipped attempt: {state['final_index'] + 1 if status == 'shipped' else 'none'}\n")
    out = [head]
    for i, ev in enumerate(evs):
        out.append(f"\n## Attempt {ev.attempt}: {'PASSED' if ev.passed else 'REJECTED'} "
                   f"({sum(r.passed for r in ev.results)}/{len(ev.results)} checks)\n")
        if i > 0:
            changes = logs[i] or ["(the writer reported no changes)"]
            out.append("**What changed on this retry** (writer's change log):\n")
            out += [f"- {c}" for c in changes]
            flips = _flips(evs[i - 1], ev)
            out.append(f"\n**Effect, measured by the rubric:** {', '.join(flips) or 'no change'}\n")
        out.append("| Check | Dimension | Kind | Result |\n|---|---|---|---|")
        out += [f"| {r.id} {r.name} | {r.dimension} | {r.kind} | {_mark(r.passed)} |"
                for r in ev.results]
        for r in ev.failures:
            out.append(f"\n### {r.id} failed: {r.name}\n\n**Why:** {r.reason}\n")
            out += [f"> {e}\n" for e in r.evidence[:6]]
            if r.fix_hint:
                out.append(f"**Fix requested:** {r.fix_hint}\n")
        overturned = [r for r in ev.results if r.reason.startswith("OVERTURNED")]
        for r in overturned:
            out.append(f"\n_Judge {r.id} was overturned: {r.reason}_\n")
    if state.get("learned"):
        out.append("\n## What the system learned from this run\n")
        out += [f"- **{x['check']}** -> new guideline: \"{x['guideline']}\" ({x['rationale']})"
                for x in state["learned"]]
    return "\n".join(out) + "\n"


def write_run(state: State) -> Path:
    d = Path(os.environ.get("LF_RUNS_DIR") or RUNS_DIR) / state["run_id"]
    (d / "attempts").mkdir(parents=True, exist_ok=True)
    final = state["lessons"][state["final_index"]]
    name = "lesson.md" if state["status"] == "shipped" else "best_draft_NEEDS_REVIEW.md"
    (d / name).write_text(to_markdown(final), encoding="utf-8")
    for i, lesson in enumerate(state["lessons"], 1):
        (d / "attempts" / f"attempt_{i}.md").write_text(to_markdown(lesson), encoding="utf-8")
    (d / "rejection_log.md").write_text(rejection_log_md(state), encoding="utf-8")
    trace = {
        "run_id": state["run_id"], "topic": state["ref"].topic, "status": state["status"],
        "plan": state["plan"].model_dump(),
        "attempts": [{"lesson": l.model_dump(), "change_log": c, "evaluation": e.model_dump()}
                     for l, c, e in zip(state["lessons"], state["change_logs"],
                                        state["evaluations"])],
        "learned": state.get("learned", []),
        "llm_calls": {"total": STATS.calls, "by_role": STATS.by_role,
                      "seconds": round(STATS.seconds, 1)},
    }
    (d / "trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False), "utf-8")

    mem, evs = state["memory"], state["evaluations"]
    mem.runs.append(RunSummary(
        run_id=state["run_id"], topic=state["ref"].topic, created=now(),
        status=state["status"], attempts=len(evs),
        first_attempt_failures=[r.id for r in evs[0].failures],
        final_failures=[r.id for r in evs[state["final_index"]].failures],
    ))
    mem.save()
    return d
