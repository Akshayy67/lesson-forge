"""lessonforge run "Introduction to RAG"      generate -> evaluate -> regenerate, write artifacts
   lessonforge feedback <run_id> "<text>"    a human's note on a shipped lesson -> memory
   lessonforge memory                        what the system has learned so far
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel
from rich.console import Console
from rich.table import Table

from lessonforge import prompts
from lessonforge.checks_judge import JUDGE_CHECKS
from lessonforge.llm import call_json, make_llm
from lessonforge.memory import Feedback, Memory

console = Console()
ROOT = Path(__file__).resolve().parent.parent


def make_agents(provider: str | None):
    from lessonforge.graph import Agents

    provider = provider or os.environ.get("LF_PROVIDER", "gemini")
    writer = make_llm(provider, os.environ.get("LF_GEN_MODEL"))
    judge = make_llm(provider, os.environ.get("LF_JUDGE_MODEL") or os.environ.get("LF_GEN_MODEL"),
                     role="judge")
    return Agents(writer, judge)


def cmd_run(args) -> int:
    from lessonforge.graph import run
    from lessonforge.runlog import write_run

    agents = make_agents(args.provider)
    console.print(f"[bold]Topic:[/] {args.topic}   writer={agents.writer.name} "
                  f"judge={agents.judge.name}   max attempts={args.max_attempts}")
    state = run(args.topic, agents, max_attempts=args.max_attempts)
    for ev in state["evaluations"]:
        t = Table(title=f"Attempt {ev.attempt}: {'PASSED' if ev.passed else 'REJECTED'}")
        for col in ("Check", "Dimension", "Result", "Reason"):
            t.add_column(col, overflow="fold")
        for r in ev.results:
            t.add_row(f"{r.id} {r.name}", r.dimension,
                      "[green]PASS[/]" if r.passed else "[red]FAIL[/]", r.reason[:140])
        console.print(t)
    out = write_run(state)
    colour = "green" if state["status"] == "shipped" else "yellow"
    console.print(f"[bold {colour}]{state['status'].upper()}[/] -> {out}")
    for x in state.get("learned", []):
        console.print(f"[cyan]learned[/] ({x['check']}): {x['guideline']}")
    return 0 if state["status"] == "shipped" else 2


class _Route(BaseModel):
    target: str
    check_id: str = ""
    text: str = ""


def apply_feedback(agents, run_id: str, text: str) -> tuple[Feedback, str]:
    """Route a human's note on a shipped lesson into memory. Returns (record, what was learned).
    Shared by the CLI and the web UI."""
    mem = Memory.load()
    if not any(r.run_id == run_id for r in mem.runs):
        raise LookupError(f"No run {run_id} in memory.")
    catalog = "\n".join(f"{c.id}: {c.name}" for c in JUDGE_CHECKS) + "\nC1: key point coverage"
    r = call_json(agents.writer, prompts.feedback_system(catalog), text, _Route)
    fb = Feedback(run_id=run_id, text=text, routed_to=r.target)
    if r.target == "generator" and r.text:
        mem.add_guideline(r.text, "human", "human")
    elif r.target == "judge" and r.text and r.check_id:
        mem.add_judge_note(r.check_id, r.text, "human")
        fb.routed_to = f"judge:{r.check_id}"
    mem.feedback.append(fb)
    mem.save()
    return fb, r.text


def cmd_feedback(args) -> int:
    try:
        fb, learned = apply_feedback(make_agents(args.provider), args.run_id, args.text)
    except LookupError as e:
        console.print(f"[red]{e}[/]")
        return 1
    console.print(f"Feedback routed to [bold]{fb.routed_to}[/]: {learned or '(nothing to learn)'}")
    return 0


def cmd_memory(_args) -> int:
    mem = Memory.load()
    t = Table(title="Checks: how often they fail on the FIRST attempt")
    for col in ("Check", "1st-attempt fails", "Runs", "All fails / evaluations"):
        t.add_column(col)
    for cid, st in sorted(mem.check_stats.items()):
        t.add_row(cid, str(st.first_attempt_failed), str(st.first_attempt_runs),
                  f"{st.failed}/{st.evaluated}")
    console.print(t)
    g = Table(title="Learned guidelines")
    for col in ("Id", "For", "Source", "Active", "Helped/Used", "Text"):
        g.add_column(col, overflow="fold")
    for x in mem.guidelines:
        g.add_row(x.id, x.target_check, x.source, "yes" if x.active else "retired",
                  f"{x.helped}/{x.uses}", x.text)
    console.print(g)
    for cid, notes in mem.judge_notes.items():
        for n in notes:
            console.print(f"[magenta]judge note[/] {cid} ({n.source}): {n.text}")
    console.print(f"{len(mem.runs)} runs, {len(mem.feedback)} feedback notes in memory.")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv(ROOT / ".env")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="lessonforge")
    p.add_argument("--provider", choices=["gemini", "openai", "anthropic", "mock"], default=None)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("topic")
    r.add_argument("--max-attempts", type=int, default=3)
    r.set_defaults(fn=cmd_run)
    f = sub.add_parser("feedback")
    f.add_argument("run_id")
    f.add_argument("text")
    f.set_defaults(fn=cmd_feedback)
    m = sub.add_parser("memory")
    m.set_defaults(fn=cmd_memory)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
