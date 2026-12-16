"""Web UI: watch the loop run live, browse past runs, read the rubric, inspect memory and give
feedback on a shipped lesson.

    uv run streamlit run lessonforge/ui.py

It drives the SAME graph as the CLI (graph.stream) and writes the same run folder, so anything
seen here is also on disk under runs/<run_id>/.
"""

from __future__ import annotations

import html
import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from lessonforge import checks_code, llm
from lessonforge.checks_judge import JUDGE_CHECKS, LEARNER_PASS_MAX_WRONG
from lessonforge.cli import apply_feedback, make_agents
from lessonforge.graph import stream
from lessonforge.memory import Memory
from lessonforge.models import Evaluation, LessonPlan
from lessonforge.prompts import LEARNER
from lessonforge.render import to_markdown
from lessonforge.runlog import RUNS_DIR, _flips, write_run

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

st.set_page_config(page_title="Lesson Forge", page_icon="📘", layout="wide")

st.markdown("""
<style>
.chips {display:grid; grid-template-columns:repeat(auto-fill,minmax(74px,1fr)); gap:6px;
        margin:6px 0 12px}
.chip {border-radius:8px; padding:6px 4px; text-align:center; font-size:12px; line-height:1.3;
       border:1px solid}
.chip b {display:block; font-size:15px}
.chip.ok  {background:#e8f6ec; color:#14532d; border-color:#9fd8b0}
.chip.bad {background:#fdecec; color:#7f1d1d; border-color:#f2a8a8}
.pipe {display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin:4px 0 14px}
.step {padding:6px 12px; border-radius:999px; font-size:13px; border:1px solid #c9ced6;
       color:#475069; background:#f4f6f9}
.step.done {background:#e8f6ec; color:#14532d; border-color:#9fd8b0}
.step.now  {background:#1d4ed8; color:#fff; border-color:#1d4ed8; font-weight:600}
.step.skip {opacity:.45}
.arrow {color:#8a93a6}
</style>""", unsafe_allow_html=True)

STEPS = ["load", "plan", "generate", "evaluate", "revise", "ship", "escalate", "reflect"]
RUNNING = {
    "load": "Loading the reference sheet and memory...",
    "plan": "Planner is choosing analogies and the worked-example question...",
    "generate": "Writer is drafting the lesson...",
    "evaluate": "Grading: 6 code checks + 8 LLM checks, run in parallel...",
    "reflect": "Scoring past rules and learning from this run...",
}
NEXT = {"load": "plan", "plan": "generate", "generate": "evaluate", "revise": "generate",
        "ship": "reflect", "escalate": "reflect"}


# ---------- rendering helpers -------------------------------------------------------------

def pipeline(done: list[str], now: str | None) -> str:
    parts = []
    for s in STEPS:
        cls = "now" if s == now else "done" if s in done else ""
        if s in ("ship", "escalate", "revise") and s not in done and s != now:
            cls = "skip"
        parts.append(f'<span class="step {cls}">{s}</span>')
    return '<div class="pipe">' + '<span class="arrow">→</span>'.join(parts) + "</div>"


def chips(ev: Evaluation) -> None:
    tiles = "".join(
        f'<div class="chip {"ok" if r.passed else "bad"}" title="{html.escape(r.name)}">'
        f'<b>{r.id}</b>{"PASS" if r.passed else "FAIL"}</div>' for r in ev.results)
    st.markdown(f'<div class="chips">{tiles}</div>', unsafe_allow_html=True)


def show_evaluation(ev: Evaluation, change_log: list[str] | None = None,
                    prev: Evaluation | None = None) -> None:
    n = sum(r.passed for r in ev.results)
    verdict = "PASSED" if ev.passed else "REJECTED"
    (st.success if ev.passed else st.error)(
        f"**Attempt {ev.attempt}: {verdict}** — {n}/{len(ev.results)} checks pass")
    if prev is not None:
        st.markdown("**What the writer says it changed:**")
        st.markdown("\n".join(f"- {c}" for c in (change_log or ["(no changes reported)"])))
        st.info("**What the rubric measured:** "
                + (", ".join(_flips(prev, ev)) or "no check changed result"))
    chips(ev)
    for r in ev.failures:
        with st.expander(f"✗ {r.id} · {r.name}", expanded=True):
            st.markdown(f"**Why:** {r.reason}")
            for e in r.evidence[:6]:
                st.markdown(f"> {e}")
            if r.fix_hint:
                st.markdown(f"**Fix requested:** {r.fix_hint}")
    for r in ev.results:
        if r.reason.startswith("OVERTURNED"):
            st.warning(f"Judge {r.id} overturned: {r.reason}")
    with st.expander("All results for this attempt"):
        st.dataframe(
            [{"Check": f"{r.id} {r.name}", "Kind": r.kind, "Result": "PASS" if r.passed
              else "FAIL", "Reason": r.reason} for r in ev.results],
            hide_index=True, width="stretch")


def show_plan(plan: LessonPlan) -> None:
    with st.expander("Teaching plan (planner output)"):
        st.markdown("**Analogies:**\n" + "\n".join(f"- {a}" for a in plan.analogies))
        st.markdown(f"**Worked-example question:** {plan.worked_example_question}")
        st.markdown("**Section order:** " + " → ".join(plan.section_order))
        st.markdown("**Pitfalls to avoid:**\n"
                    + "\n".join(f"- {p}" for p in plan.pitfalls_to_avoid))


def show_learned(learned: list[dict]) -> None:
    for x in learned:
        st.success(f"🧠 **Learned a new rule for {x['check']}:** {x['guideline']}")


def show_run_dir(d: Path, where: str) -> None:
    """Render a finished run from its folder (trace.json + lesson files)."""
    trace = json.loads((d / "trace.json").read_text(encoding="utf-8"))
    shipped = trace["status"] == "shipped"
    calls = trace.get("llm_calls", {})
    c1, c2, c3 = st.columns(3)
    c1.metric("Outcome", "Shipped" if shipped else "Needs human review")
    c2.metric("Attempts", len(trace["attempts"]))
    c3.metric("LLM calls", f"{calls.get('total', '?')}",
              help=json.dumps(calls.get("by_role", {})))
    show_plan(LessonPlan.model_validate(trace["plan"]))
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Attempts")
        prev = None
        for a in trace["attempts"]:
            ev = Evaluation.model_validate(a["evaluation"])
            show_evaluation(ev, a["change_log"], prev)
            prev = ev
        show_learned(trace.get("learned", []))
    with right:
        name = "lesson.md" if shipped else "best_draft_NEEDS_REVIEW.md"
        st.subheader("Shipped lesson" if shipped else "Best draft — needs human review")
        lesson = (d / name).read_text(encoding="utf-8")
        with st.container(height=900, border=True):
            st.markdown(lesson)
        log = (d / "rejection_log.md").read_text(encoding="utf-8")
        b1, b2 = st.columns(2)
        b1.download_button("Download lesson.md", lesson, file_name=name,
                           key=f"dl-l-{where}-{d.name}")
        b2.download_button("Download rejection_log.md", log, file_name="rejection_log.md",
                           key=f"dl-r-{where}-{d.name}")


def run_dirs() -> list[Path]:
    base = Path(os.environ.get("LF_RUNS_DIR") or RUNS_DIR)
    found = [p for p in base.glob("*/trace.json")] + [p for p in base.glob("showcase/*/trace.json")]
    return sorted((p.parent for p in found), key=lambda p: p.name, reverse=True)


# ---------- sidebar --------------------------------------------------------------------------

with st.sidebar:
    st.title("📘 Lesson Forge")
    st.caption("Generate → judge against 14 pass/fail checks → regenerate with the reasons. "
               "Ships only when every check passes.")
    providers = ["anthropic", "gemini", "openai", "mock"]
    default = os.environ.get("LF_PROVIDER", "mock")
    provider = st.selectbox("Model provider", providers,
                            index=providers.index(default) if default in providers else 3,
                            help="mock = offline demo: a flawed first draft, then a good one.")
    topic = st.text_input("Topic", "Introduction to RAG")
    max_attempts = st.slider("Max attempts", 1, 3, 3, help="1 first try + up to 2 retries.")
    go = st.button("▶ Generate lesson", type="primary", width="stretch")
    with st.expander("Who is the learner?"):
        st.markdown(LEARNER.replace("THE LEARNER\n", ""))

# Offline demo runs keep their own memory, so they never teach the real system anything.
# The script re-runs on every click, so the user's own LF_MEMORY_PATH is captured once.
if "real_memory" not in st.session_state:
    st.session_state["real_memory"] = os.environ.get("LF_MEMORY_PATH")
if provider == "mock":
    os.environ["LF_MEMORY_PATH"] = os.environ.get("LF_MOCK_MEMORY_PATH") or str(
        ROOT / "memory" / "memory.mock.json")
elif st.session_state["real_memory"]:
    os.environ["LF_MEMORY_PATH"] = st.session_state["real_memory"]
else:
    os.environ.pop("LF_MEMORY_PATH", None)

tab_run, tab_past, tab_rubric, tab_mem = st.tabs(
    ["Run", "Past runs", "Rubric", "Memory & feedback"])

# ---------- Run --------------------------------------------------------------------------------

with tab_run:
    if go:
        llm.STATS.calls, llm.STATS.seconds = 0, 0.0
        llm.STATS.by_role.clear()
        try:
            agents = make_agents(provider)
        except Exception as e:  # noqa: BLE001 - missing key/model: say so on the page
            st.error(f"Could not start the {provider} provider: {e}")
            st.stop()
        st.caption(f"writer = {agents.writer.name} · judge = {agents.judge.name}")
        strip = st.empty()
        status = st.empty()
        body = st.container()
        done: list[str] = []
        strip.markdown(pipeline(done, "load"), unsafe_allow_html=True)
        status.info(RUNNING["load"])
        state = None
        try:
            for node, state in stream(topic, agents, max_attempts=max_attempts):
                done.append(node)
                if node == "evaluate":
                    ev = state["evaluations"][-1]
                    nxt = ("ship" if ev.passed else
                           "revise" if state["attempt"] < state["max_attempts"] else "escalate")
                else:
                    nxt = NEXT.get(node)
                strip.markdown(pipeline(done, nxt), unsafe_allow_html=True)
                msg = RUNNING.get(nxt or "", "")
                if nxt == "generate":
                    msg = f"Writer is drafting attempt {state['attempt'] + 1}..."
                if msg:
                    status.info(msg)
                with body:
                    if node == "plan":
                        show_plan(state["plan"])
                    elif node == "generate":
                        n = state["attempt"]
                        words = len(checks_code.words(state["lesson"].teaching_text()))
                        with st.expander(f"Draft {n} ({words} words of teaching text)"):
                            st.markdown(to_markdown(state["lesson"]))
                    elif node == "evaluate":
                        evs = state["evaluations"]
                        show_evaluation(evs[-1], state["change_logs"][-1],
                                        evs[-2] if len(evs) > 1 else None)
                    elif node == "revise":
                        with st.expander("Feedback sent back to the writer (built by code)"):
                            st.code(state["feedback"], language=None)
                    elif node == "reflect":
                        show_learned(state.get("learned", []))
        except Exception as e:  # noqa: BLE001 - the page is the boundary; show, never crash
            status.error(f"Run failed: {e}")
            st.stop()
        status.empty()
        out = write_run(state)
        st.session_state["last_run"] = str(out)
        strip.markdown(pipeline(done, None), unsafe_allow_html=True)
        st.divider()
        st.caption(f"Saved to {out}")
        show_run_dir(out, "run")
    elif "last_run" in st.session_state:
        show_run_dir(Path(st.session_state["last_run"]), "run")
    else:
        st.markdown("### Press **▶ Generate lesson** to watch the loop run")
        st.markdown(pipeline([], None), unsafe_allow_html=True)
        st.markdown(
            "- **plan**: the writer decides how to teach (analogies, worked example)\n"
            "- **generate**: writes the lesson as structured JSON\n"
            "- **evaluate**: 14 binary checks; no partial credit\n"
            "- **revise**: failures + quotes + fix hints go back to the writer (by code)\n"
            "- **ship / escalate**: all 14 pass, or out of attempts → human review\n"
            "- **reflect**: learns a rule when a check keeps failing across runs")

# ---------- Past runs -----------------------------------------------------------------------

with tab_past:
    dirs = run_dirs()
    if not dirs:
        st.info("No runs yet.")
    else:
        labels = {d: (f"⭐ {d.name}" if d.parent.name == "showcase" else d.name) for d in dirs}
        pick = st.selectbox("Run", dirs, format_func=lambda d: labels[d], key="past-run")
        show_run_dir(pick, "past")

# ---------- Rubric ------------------------------------------------------------------------------

with tab_rubric:
    st.markdown("Every check is **pass/fail**. The lesson ships only if **all 14** pass.")
    st.markdown("#### Code checks (deterministic)")
    st.dataframe([
        {"Id": "S1", "Check": "Structure complete",
         "Pass rule": f"hook; what → why → how; worked example ≥ {checks_code.MIN_EXAMPLE_STEPS}"
                      " steps; 3-6 recap points; ≥ 3 quiz questions"},
        {"Id": "S2", "Check": "Right length", "Pass rule": "500-1300 words of teaching text"},
        {"Id": "R1", "Check": "Short sentences",
         "Pass rule": f"average ≤ {checks_code.MAX_AVG_SENTENCE_WORDS} words; at most "
                      f"{checks_code.MAX_LONG_SENTENCES} sentences over "
                      f"{checks_code.LONG_SENTENCE_WORDS} words"},
        {"Id": "R2", "Check": "Easy words", "Pass rule": f"Flesch ≥ {checks_code.MIN_FLESCH:g}"},
        {"Id": "G1", "Check": "Jargon in 'Words to know'",
         "Pass rule": "every reference jargon term used is in the glossary"},
        {"Id": "Q1", "Check": "Quiz well formed",
         "Pass rule": "answer is an option, 3-4 options, each answer explained"},
    ], hide_index=True, width="stretch")
    st.markdown("#### LLM checks (one criterion per call, in parallel)")
    rows = [{"Id": c.id, "Check": c.name, "Dimension": c.dimension,
             "Fail needs a quote": "yes" if c.quote_backed else "no (an absence)",
             "Criterion": c.criterion} for c in JUDGE_CHECKS]
    rows += [
        {"Id": "C1", "Check": "Covers every key point", "Dimension": "covers the key points",
         "Fail needs a quote": "every 'covered' claim needs one",
         "Criterion": "Each of the reference key points is TAUGHT, backed by a verbatim quote."},
        {"Id": "L1", "Check": "A simulated beginner understands it",
         "Dimension": "the outcome", "Fail needs a quote": "graded by code",
         "Criterion": "A model role-playing the learner answers a held-out quiz from the lesson "
                      f"alone; at most {LEARNER_PASS_MAX_WRONG} wrong."},
    ]
    st.dataframe(rows, hide_index=True, width="stretch")

# ---------- Memory & feedback ----------------------------------------------------------------

with tab_mem:
    mem = Memory.load()
    if provider == "mock":
        st.caption("Showing the offline demo's separate memory. Pick a real provider to see "
                   "what the system has learned from live runs.")
    m1, m2, m3 = st.columns(3)
    m1.metric("Runs remembered", len(mem.runs))
    m2.metric("Active learned rules", len(mem.active_guidelines()))
    m3.metric("Human feedback notes", len(mem.feedback))
    st.markdown("#### Which checks fail on the first attempt")
    st.dataframe([{"Check": cid, "1st-attempt fails": s.first_attempt_failed,
                   "Runs": s.first_attempt_runs, "All fails / evaluations":
                   f"{s.failed}/{s.evaluated}"} for cid, s in sorted(mem.check_stats.items())],
                 hide_index=True, width="stretch")
    st.markdown("#### Learned rules (go into every future writer prompt)")
    if mem.guidelines:
        st.dataframe([{"For": g.target_check, "Source": g.source,
                       "Status": "active" if g.active else "retired",
                       "Helped / used": f"{g.helped}/{g.uses}", "Rule": g.text}
                      for g in mem.guidelines], hide_index=True, width="stretch")
    else:
        st.caption("None yet: a rule is learned when a check fails on the first attempt in "
                   "2+ runs.")
    for cid, notes in mem.judge_notes.items():
        for n in notes:
            st.info(f"Judge note for **{cid}** ({n.source}): {n.text}")

    st.markdown("#### Give feedback on a shipped lesson")
    st.caption("A routing model files it as a writer rule, a calibration note for one judge, "
               "or nothing. Notes can only make the system stricter.")
    if mem.runs:
        run_id = st.selectbox("Run to give feedback on", [r.run_id for r in reversed(mem.runs)],
                              key="feedback-run")
        text = st.text_area("Your feedback", placeholder="e.g. The word 'leverage' is too hard "
                            "for this learner, but B1 passed it.")
        if st.button("Submit feedback") and text.strip():
            try:
                fb, learned = apply_feedback(make_agents(provider), run_id, text.strip())
                st.success(f"Routed to **{fb.routed_to}**: {learned or '(nothing to learn)'}")
            except Exception as e:  # noqa: BLE001 - the page is the boundary
                st.error(str(e))
