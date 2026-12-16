"""Web UI: run the loop and watch it live, browse past runs, read the rubric, inspect memory and
give feedback on a shipped lesson.

    uv run streamlit run lessonforge/ui.py

It drives the SAME graph as the CLI (graph.stream) and writes the same run folder, so anything
seen here is also on disk under runs/<run_id>/.
"""

from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from lessonforge import checks_code, graph, llm
from lessonforge.checks_judge import JUDGE_CHECKS, LEARNER_PASS_MAX_WRONG, quote_in, run_llm_checks
from lessonforge.cli import apply_feedback, make_agents
from lessonforge.graph import Agents, build_graph, stream
from lessonforge.knowledge import load_reference
from lessonforge.memory import Memory
from lessonforge.models import Evaluation, Lesson, LessonPlan
from lessonforge.render import to_markdown
from lessonforge.runlog import RUNS_DIR, _flips, write_run
from lessonforge.sabotage import SABOTAGES, inject

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

st.set_page_config(page_title="Lesson Forge", page_icon="📘", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root { --ink:#0f172a; --muted:#64748b; --line:#e6e8ef; --card:#ffffff; --accent:#4f46e5;
        --ok:#15803d; --ok-bg:#ecfdf3; --ok-line:#bbe5c8; --bad:#b91c1c; --bad-bg:#fef2f2;
        --bad-line:#f6c4c4; --warn:#b45309; --warn-bg:#fffbeb; }
/* Text only: Streamlit draws its icons (expander arrows etc.) with an icon font, and forcing
   Inter onto them prints the icon's name - "_arrow_right" - instead of the arrow. */
html, body, body *:not([data-testid="stIconMaterial"]) {
  font-family: 'Inter', system-ui, sans-serif !important; }
[data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
#MainMenu, footer, [data-testid="stDecoration"] { display:none; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; max-width: 1320px; }
h1, h2, h3 { letter-spacing: -0.01em; }

.hero { display:flex; gap:16px; align-items:center; margin-bottom: 4px; }
.logo { width:48px; height:48px; border-radius:12px; background:linear-gradient(135deg,#4f46e5,#7c3aed);
        color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700;
        font-size:18px; box-shadow:0 4px 14px rgba(79,70,229,.3); flex:none; }
.hero h1 { font-size: 28px; margin:0; padding:0; color:var(--ink); font-weight:700; }
.hero p { margin:2px 0 0; color:var(--muted); font-size:15px; }
.tags { display:flex; flex-wrap:wrap; gap:6px; margin: 10px 0 18px; }
.tag { font-size:12px; color:#3730a3; background:#eef2ff; border:1px solid #dfe3ff;
       padding:3px 10px; border-radius:999px; }
.tag.grey { color:#475569; background:#f1f5f9; border-color:#e2e8f0; }

.stepper { display:flex; flex-wrap:wrap; align-items:center; gap:4px; margin: 6px 0 14px; }
.st-step { display:flex; align-items:center; gap:7px; padding:7px 13px; border-radius:999px;
           font-size:13px; font-weight:500; color:#64748b; background:#fff;
           border:1px solid var(--line); }
.st-step .dot { width:8px; height:8px; border-radius:50%; background:#cbd5e1; }
.st-step.done { color:var(--ok); border-color:var(--ok-line); background:var(--ok-bg); }
.st-step.done .dot { background:var(--ok); }
.st-step.now { color:#fff; background:var(--accent); border-color:var(--accent);
               box-shadow:0 4px 12px rgba(79,70,229,.35); }
.st-step.now .dot { background:#fff; animation: pulse 1s infinite alternate; }
.st-step.skip { opacity:.4; }
.st-sep { color:#cbd5e1; font-size:12px; }
@keyframes pulse { from { opacity:.35 } to { opacity:1 } }

.status { display:flex; align-items:center; gap:10px; padding:11px 14px; border-radius:10px;
          background:#eef2ff; color:#3730a3; font-size:14px; font-weight:500; margin-bottom:12px; }
.spin { width:15px; height:15px; border-radius:50%; border:2px solid #c7d2fe;
        border-top-color:#4f46e5; animation: spin .8s linear infinite; flex:none; }
@keyframes spin { to { transform: rotate(360deg) } }

.att-top { display:flex; align-items:center; gap:10px; }
.att-title { font-size:17px; font-weight:650; color:var(--ink); }
.pill { font-size:12px; font-weight:600; padding:3px 10px; border-radius:999px; }
.pill.ok { color:var(--ok); background:var(--ok-bg); border:1px solid var(--ok-line); }
.pill.bad { color:var(--bad); background:var(--bad-bg); border:1px solid var(--bad-line); }
.score { margin-left:auto; color:var(--muted); font-size:13px; font-weight:500; }
.bar { height:6px; border-radius:999px; background:var(--bad-bg); margin:10px 0 12px; overflow:hidden; }
.bar span { display:block; height:100%; background:#22c55e; border-radius:999px; }

.tiles { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); gap:6px; margin-bottom:6px; }
.tile { border-radius:9px; padding:7px 8px; border:1px solid; min-width:0; }
.tile b { display:block; font-size:14px; }
.tile small { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;
              overflow:hidden; font-size:10.5px; line-height:1.25; opacity:.85; }
.tile.ok { background:var(--ok-bg); color:#14532d; border-color:var(--ok-line); }
.tile.bad { background:var(--bad-bg); color:#7f1d1d; border-color:var(--bad-line); }

.retry { background:#f8fafc; border:1px solid var(--line); border-radius:10px; padding:10px 14px;
         margin: 4px 0 10px; font-size:13.5px; }
.retry .lbl { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.05em;
              color:var(--muted); margin: 4px 0 4px; }
.retry ul { margin:0 0 6px 18px; padding:0; }
.flip { display:inline-block; font-size:12px; font-weight:600; padding:2px 9px; border-radius:999px;
        margin: 2px 4px 2px 0; }
.flip.up { color:var(--ok); background:var(--ok-bg); border:1px solid var(--ok-line); }
.flip.down { color:var(--bad); background:var(--bad-bg); border:1px solid var(--bad-line); }

.fail { border:1px solid var(--bad-line); border-left:4px solid #ef4444; border-radius:10px;
        padding:11px 14px; margin:8px 0; background:#fff; font-size:14px; }
.fail-h { font-weight:600; color:var(--ink); margin-bottom:4px; }
.fail-h .cid { color:#fff; background:#ef4444; border-radius:6px; padding:1px 7px; font-size:12px;
               margin-right:6px; }
.fail-h .dim { color:var(--muted); font-weight:400; font-size:12px; margin-left:6px; }
.fail p { margin: 4px 0; color:#334155; }
.quote { border-left:3px solid #fca5a5; background:#fff7f7; padding:6px 10px; margin:6px 0;
         color:#7f1d1d; font-style:italic; border-radius:0 6px 6px 0; }
.fix { background:#f8fafc; border-radius:8px; padding:7px 10px; color:#334155; margin-top:6px; }
.over { font-size:13px; color:var(--warn); background:var(--warn-bg); border-radius:8px;
        padding:7px 10px; margin:6px 0; }

.banner { border-radius:14px; padding:18px 22px; display:flex; align-items:center; gap:22px;
          flex-wrap:wrap; margin: 6px 0 14px; }
.banner.ok { background:linear-gradient(135deg,#ecfdf3,#f0fdf9); border:1px solid var(--ok-line); }
.banner.warn { background:var(--warn-bg); border:1px solid #fde4a8; }
.banner .big { font-size:20px; font-weight:700; color:var(--ink); }
.banner .sub { color:var(--muted); font-size:13.5px; margin-top:2px; }
.stat { text-align:left; padding-left:22px; border-left:1px solid rgba(15,23,42,.08); }
.stat b { display:block; font-size:20px; color:var(--ink); }
.stat span { font-size:12px; color:var(--muted); }

.learned { border:1px solid #ddd6fe; background:linear-gradient(135deg,#f5f3ff,#faf5ff);
           border-radius:12px; padding:12px 16px; margin:8px 0; font-size:14px; color:#3b0764; }
.learned b { color:#6d28d9; }
.plan-chip { display:inline-block; background:#fff; border:1px solid var(--line); border-radius:8px;
             padding:5px 10px; margin:3px 4px 3px 0; font-size:13px; color:#334155; }
.section-h { font-size:13px; font-weight:600; text-transform:uppercase; letter-spacing:.06em;
             color:var(--muted); margin: 6px 0 8px; }
.empty { text-align:center; padding:40px 20px; color:var(--muted); }
.empty h3 { color:var(--ink); margin-bottom:6px; }
.howto { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin-top:18px;
         text-align:left; }
.howto div { background:#fff; border:1px solid var(--line); border-radius:12px; padding:14px;
             font-size:13.5px; color:#334155; }
.howto b { display:block; color:var(--ink); margin-bottom:4px; }
.mcard { background:#fff; border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
.mcard b { display:block; font-size:24px; color:var(--ink); }
.mcard span { font-size:12.5px; color:var(--muted); }
@media (max-width: 900px) { .tiles { grid-template-columns:repeat(4,minmax(0,1fr)); }
                            .howto { grid-template-columns:1fr; } }
</style>
"""
# st.html with only a <style> block applies it to the whole page. (Through st.markdown the sheet
# renders as visible text: markdown ends an HTML block at the first blank line.)
st.html(CSS)

STEPS = ["load", "plan", "generate", "evaluate", "revise", "ship", "escalate", "reflect"]
LABEL = {"load": "Load", "plan": "Plan", "generate": "Write", "evaluate": "Judge",
         "revise": "Revise", "ship": "Ship", "escalate": "Escalate", "reflect": "Reflect"}
NEXT = {"load": "plan", "plan": "generate", "generate": "evaluate", "revise": "generate",
        "ship": "reflect", "escalate": "reflect"}
PROVIDERS = {"anthropic": "Anthropic · live", "gemini": "Gemini · live",
             "openai": "OpenAI-compatible · live", "mock": "Offline demo (no key)"}


def esc(s: object) -> str:
    return html.escape(str(s))


def md(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


# ---------- building blocks ---------------------------------------------------------------

def stepper(done: list[str], now: str | None) -> str:
    finished = "reflect" in done
    out = []
    for s in STEPS:
        cls = "now" if s == now else "done" if s in done else ""
        if not cls and s in ("ship", "escalate") and (finished or now == "reflect"):
            cls = "skip"
        if not cls and s == "revise" and (finished or now in ("ship", "reflect")):
            cls = "skip"
        out.append(f'<span class="st-step {cls}"><span class="dot"></span>{LABEL[s]}</span>')
    return '<div class="stepper">' + '<span class="st-sep">›</span>'.join(out) + "</div>"


def status_line(text: str) -> str:
    return f'<div class="status"><div class="spin"></div>{esc(text)}</div>'


def eval_card(ev: Evaluation, change_log: list[str] | None, prev: Evaluation | None,
              title: str | None = None) -> None:
    n, total = sum(r.passed for r in ev.results), len(ev.results)
    with st.container(border=True):
        pill = ('<span class="pill ok">Passed</span>' if ev.passed
                else '<span class="pill bad">Rejected</span>')
        md(f'<div class="att-top"><span class="att-title">{esc(title or f"Attempt {ev.attempt}")}'
           f'</span>{pill}'
           f'<span class="score">{n} / {total} checks pass</span></div>'
           f'<div class="bar"><span style="width:{100 * n / total:.0f}%"></span></div>')
        if prev is not None:
            flips = _flips(prev, ev)
            pills = "".join(
                f'<span class="flip {"up" if f.endswith("PASS") else "down"}">'
                f'{esc(f.replace("->", "→"))}</span>' for f in flips) or "no check changed"
            items = "".join(f"<li>{esc(c)}</li>" for c in (change_log or ["(none reported)"]))
            md(f'<div class="retry"><div class="lbl">The writer says it changed</div>'
               f'<ul>{items}</ul><div class="lbl">What the rubric measured</div>{pills}</div>')
        tiles = "".join(
            f'<div class="tile {"ok" if r.passed else "bad"}" title="{esc(r.reason)}">'
            f'<b>{"✓" if r.passed else "✗"} {r.id}</b><small>{esc(r.name)}</small></div>'
            for r in ev.results)
        md(f'<div class="tiles">{tiles}</div>')
        for r in ev.failures:
            quotes = "".join(f'<div class="quote">“{esc(e)}”</div>' for e in r.evidence[:4])
            fix = (f'<div class="fix"><b>Fix requested:</b> {esc(r.fix_hint)}</div>'
                   if r.fix_hint else "")
            md(f'<div class="fail"><div class="fail-h"><span class="cid">{r.id}</span>'
               f'{esc(r.name)}<span class="dim">{esc(r.dimension)}</span></div>'
               f'<p>{esc(r.reason)}</p>{quotes}{fix}</div>')
        for r in ev.results:
            if r.reason.startswith("OVERTURNED"):
                md(f'<div class="over">⚖️ Judge {r.id} was overturned — {esc(r.reason)}</div>')
        with st.expander("All results"):
            st.dataframe(
                [{"Check": f"{r.id} {r.name}", "Kind": r.kind,
                  "Result": "✓ pass" if r.passed else "✗ fail", "Reason": r.reason}
                 for r in ev.results], hide_index=True, width="stretch")


def plan_block(plan: LessonPlan) -> None:
    with st.expander("Teaching plan — how the writer decided to teach it"):
        md('<div class="section-h">Analogies</div>'
           + "".join(f'<span class="plan-chip">{esc(a)}</span>' for a in plan.analogies))
        md('<div class="section-h">Worked-example question</div>'
           f'<span class="plan-chip">{esc(plan.worked_example_question)}</span>')
        md('<div class="section-h">Section order</div>'
           + " › ".join(f'<span class="plan-chip">{esc(s)}</span>' for s in plan.section_order))


def learned_block(learned: list[dict]) -> None:
    for x in learned:
        md(f'<div class="learned">🧠 <b>New rule learned for {esc(x["check"])}</b> — it failed '
           f"on the first try in 2+ runs, so every future draft now follows:<br>"
           f'“{esc(x["guideline"])}”</div>')


def banner(trace: dict, seconds: float | None = None) -> None:
    shipped = trace["status"] == "shipped"
    atts = trace["attempts"]
    first_fail = sum(not r["passed"] for r in atts[0]["evaluation"]["results"])
    calls = trace.get("llm_calls", {}).get("total", "—")
    title = (f"Shipped on attempt {len(atts)}" if shipped
             else f"Not shipped after {len(atts)} attempts — sent to a human")
    sub = ("All 14 checks pass." if shipped
           else "The best draft is saved and flagged NEEDS REVIEW.")
    stats = [(len(atts), "attempts"), (first_fail, "fails on 1st try"), (calls, "LLM calls"),
             (len(trace.get("learned", [])), "rules learned")]
    if seconds is not None:
        stats.append((f"{seconds / 60:.1f} min" if seconds >= 60 else f"{seconds:.0f} s",
                      "run time"))
    cells = "".join(f'<div class="stat"><b>{esc(v)}</b><span>{k}</span></div>'
                    for v, k in stats)
    md(f'<div class="banner {"ok" if shipped else "warn"}"><div><div class="big">'
       f'{"✅" if shipped else "⚠️"} {esc(title)}</div><div class="sub">{sub}</div></div>'
       f"{cells}</div>")


def run_view(d: Path, where: str, seconds: float | None = None) -> None:
    """A finished run, from its folder (trace.json + lesson files)."""
    trace = json.loads((d / "trace.json").read_text(encoding="utf-8"))
    shipped = trace["status"] == "shipped"
    banner(trace, seconds)
    learned_block(trace.get("learned", []))
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        md('<div class="section-h">How it got there</div>')
        plan_block(LessonPlan.model_validate(trace["plan"]))
        prev = None
        for a in trace["attempts"]:
            ev = Evaluation.model_validate(a["evaluation"])
            eval_card(ev, a["change_log"], prev)
            prev = ev
    with right:
        name = "lesson.md" if shipped else "best_draft_NEEDS_REVIEW.md"
        md(f'<div class="section-h">{"The lesson" if shipped else "Best draft — needs review"}'
           "</div>")
        lesson = (d / name).read_text(encoding="utf-8")
        with st.container(height=1000, border=True):
            # Two heading levels down, so the lesson's title doesn't outshout the page's.
            st.markdown(re.sub(r"^(#{1,4}) ", lambda m: "#" * (len(m[1]) + 2) + " ", lesson,
                               flags=re.MULTILINE))
        log = (d / "rejection_log.md").read_text(encoding="utf-8")
        b1, b2 = st.columns(2)
        b1.download_button("⬇ Lesson", lesson, file_name=name, key=f"dl-l-{where}-{d.name}",
                           width="stretch")
        b2.download_button("⬇ Rejection log", log, file_name="rejection_log.md",
                           key=f"dl-r-{where}-{d.name}", width="stretch")
        st.caption(f"Saved in `{d}`")


def run_dirs() -> list[Path]:
    base = Path(os.environ.get("LF_RUNS_DIR") or RUNS_DIR)
    found = list(base.glob("*/trace.json")) + list(base.glob("showcase/*/trace.json"))
    return sorted((p.parent for p in found),
                  key=lambda p: (p.parent.name != "showcase", p.name), reverse=True)


def run_label(d: Path) -> str:
    try:
        t = json.loads((d / "trace.json").read_text(encoding="utf-8"))
        outcome = "shipped" if t["status"] == "shipped" else "needs review"
        detail = f"{outcome} · {len(t['attempts'])} attempt(s)"
    except (OSError, ValueError, KeyError):
        detail = "unreadable"
    if d.parent.name == "showcase":
        return f"⭐ Showcase — {d.name.split('-', 1)[-1].replace('-', ' ')} ({detail})"
    s = d.name[:13]
    return f"{s[:4]}-{s[4:6]}-{s[6:8]} {s[9:11]}:{s[11:13]} UTC — {detail}"


# ---------- header + controls ------------------------------------------------------------

md('<div class="hero"><div class="logo">LF</div><div><h1>Lesson Forge</h1>'
   "<p>Writes a beginner lesson, grades it against 14 pass/fail checks, and rewrites it with "
   "the reasons — it ships only when every check passes.</p></div></div>"
   '<div class="tags"><span class="tag">Learner: Indian 12th-grade graduate</span>'
   '<span class="tag">Regional-medium school · English A2–B1</span>'
   '<span class="tag grey">LangGraph</span><span class="tag grey">6 code + 8 LLM checks</span>'
   '<span class="tag grey">Memory across runs</span></div>')

with st.container(border=True):
    c1, c2, c3, c4 = st.columns([3, 1.6, 1, 1.3], vertical_alignment="bottom")
    topic = c1.text_input("Topic", "Introduction to RAG")
    keys = list(PROVIDERS)
    default = os.environ.get("LF_PROVIDER", "mock")
    provider = c2.selectbox("Model", keys, format_func=PROVIDERS.get,
                            index=keys.index(default) if default in keys else keys.index("mock"))
    max_attempts = c3.selectbox("Max attempts", [1, 2, 3], index=2,
                                help="One first try plus up to two retries.")
    go = c4.button("▶  Generate lesson", type="primary", width="stretch", key="generate")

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

tab_run, tab_break, tab_arch, tab_rubric, tab_mem, tab_past = st.tabs(
    ["▶ Run", "🧨 Break it", "🧭 Architecture", "📏 Rubric", "🧠 Memory & feedback",
     "🗂 Past runs"])

# ---------- Break it: plant a deliberate error, watch the evaluator catch it -----------------

with tab_break:
    md('<div class="section-h">Does the evaluator really catch what it claims to?</div>')
    st.caption("Take a lesson that passed all 14 checks, plant ONE known error in it, and run "
               "only the evaluator. If the check that should catch it still passes, the rubric "
               "has a blind spot.")
    shipped = [d for d in run_dirs() if (d / "lesson.md").exists()]
    if not shipped:
        st.info("Ship a lesson first.")
    else:
        b1, b2 = st.columns([1.3, 1])
        src = b1.selectbox("Lesson to break (it passed all 14 checks)", shipped,
                           format_func=run_label, key="break-src")
        key = b2.selectbox("Deliberate error", list(SABOTAGES),
                           format_func=lambda k: SABOTAGES[k].label, key="break-kind")
        sab = SABOTAGES[key]
        md(f'<div class="fail"><div class="fail-h"><span class="cid">PLANTED</span>'
           f'in the “{esc(sab.where)}” part of the lesson'
           f'<span class="dim">should be caught by {", ".join(sab.expected)}</span></div>'
           f'<div class="quote">“{esc(sab.sentence)}”</div>'
           f'<p>{esc(sab.why)}</p></div>')
        if st.button("🧨  Run the evaluator on the broken lesson", type="primary",
                     key="break-run"):
            trace = json.loads((src / "trace.json").read_text(encoding="utf-8"))
            att = trace["attempts"][-1]
            clean = Lesson.model_validate(att["lesson"])
            broken = inject(clean, key)
            ref = load_reference(trace["topic"])
            box = st.empty()
            box.markdown(status_line("Judging the broken lesson: 6 code checks + 8 LLM checks "
                                     "in parallel…"), unsafe_allow_html=True)
            try:
                judge = make_agents(provider).judge
                results = checks_code.run_code_checks(broken, ref)
                results += run_llm_checks(judge, to_markdown(broken), ref,
                                          Memory.load().notes_for_judges())
            except Exception as e:  # noqa: BLE001 - the page is the boundary
                box.empty()
                st.error(f"Evaluation failed: {e}")
                st.stop()
            box.empty()
            st.session_state["break-result"] = (key, str(src), Evaluation(
                attempt=1, results=results).model_dump())
        res = st.session_state.get("break-result")
        if res and res[0] == key and res[1] == str(src):
            ev = Evaluation.model_validate(res[2])
            failed = {r.id: r for r in ev.failures}
            caught = [c for c in sab.expected if c in failed]
            quoted = any(quote_in(e, sab.sentence) or quote_in(sab.sentence[:80], e)
                         for r in failed.values() for e in r.evidence)
            if caught:
                extra = [c for c in failed if c not in sab.expected]
                md(f'<div class="banner ok"><div><div class="big">✅ Caught by '
                   f'{", ".join(caught)}</div><div class="sub">'
                   + ("The judge quoted the planted sentence as its evidence. "
                      if quoted else "")
                   + (f"Also flagged: {', '.join(extra)}. " if extra else "")
                   + "This lesson would not ship.</div></div></div>")
            else:
                md('<div class="banner warn"><div><div class="big">⚠️ Missed</div>'
                   f'<div class="sub">{", ".join(sab.expected)} still passed — a blind spot '
                   "worth a calibration note.</div></div></div>")
            eval_card(ev, None, None, title="The broken lesson")

# ---------- Architecture ----------------------------------------------------------------------

with tab_arch:
    g = build_graph(Agents(None, None)).get_graph()  # type: ignore[arg-type]
    colours = {"generate": "#4f46e5", "evaluate": "#4f46e5", "ship": "#15803d",
               "escalate": "#b45309", "revise": "#b91c1c", "reflect": "#7c3aed"}
    dot = ['digraph G { rankdir=LR; bgcolor="transparent"; nodesep=0.5; ranksep=0.55;',
           ('node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=13, '
            'fillcolor="#ffffff", color="#cbd5e1", penwidth=1.4, margin="0.25,0.12"];'),
           'edge [color="#94a3b8", fontname="Helvetica", fontsize=11, penwidth=1.3];']
    for n in g.nodes:
        if n in ("__start__", "__end__"):
            dot.append(f'"{n}" [label="{"START" if n == "__start__" else "END"}", '
                       'shape=circle, fixedsize=true, width=0.7, fillcolor="#0f172a", '
                       'fontcolor="#ffffff", fontsize=10];')
        else:
            c = colours.get(n, "#334155")
            dot.append(f'"{n}" [label="{LABEL.get(n, n)}\\n({n})", color="{c}", '
                       f'fontcolor="{c}"];')
    edge_label = {("evaluate", "ship"): "all 14 pass", ("evaluate", "revise"): "fail, tries left",
                  ("evaluate", "escalate"): "fail, out of tries",
                  ("revise", "generate"): "reasons + quotes"}
    for e in g.edges:
        lbl = edge_label.get((e.source, e.target), "")
        style = ', style="dashed"' if e.conditional else ""
        dot.append(f'"{e.source}" -> "{e.target}" [label="{lbl}"{style}];')
    dot.append("}")
    md('<div class="section-h">The real compiled LangGraph — drawn from the code</div>')
    st.graphviz_chart("\n".join(dot), width="stretch")
    st.dataframe([
        {"Node": "load", "Who": "code", "Job": "Load the topic's checked reference sheet "
         "(refuse unknown topics) and the memory."},
        {"Node": "plan", "Who": "writer LLM", "Job": "Choose everyday Indian analogies, the "
         "section order and the worked-example question."},
        {"Node": "generate", "Who": "writer LLM", "Job": "Write the lesson as structured JSON; "
         "on a retry, also the rejected draft, the reasons, and a change log."},
        {"Node": "evaluate", "Who": "code + judge LLM", "Job": "Run the 14 binary checks; "
         "the 8 LLM checks in parallel."},
        {"Node": "route", "Who": "code", "Job": "The only decision: ship, revise, or "
         "escalate. Termination is structural (max 3 attempts)."},
        {"Node": "revise", "Who": "code, no LLM", "Job": "Assemble feedback verbatim: "
         "failures, quoted evidence, fixes, and the checks that must keep passing."},
        {"Node": "ship / escalate", "Who": "code", "Job": "Ship, or hand the best draft to a "
         "human; a factual error always ranks worst."},
        {"Node": "reflect", "Who": "writer LLM", "Job": "Score old rules; learn a new one "
         "when a check keeps failing first time across runs."},
    ], hide_index=True, width="stretch")
    with st.expander("The graph's code (lessonforge/graph.py)"):
        st.code(Path(graph.__file__).read_text(encoding="utf-8"), language="python",
                line_numbers=True)

# ---------- Run ----------------------------------------------------------------------------

with tab_run:
    if go:
        llm.STATS.calls, llm.STATS.seconds = 0, 0.0
        llm.STATS.by_role.clear()
        try:
            agents = make_agents(provider)
        except Exception as e:  # noqa: BLE001 - missing key/model: say so on the page
            st.error(f"Could not start the {provider} provider: {e}")
            st.stop()
        st.caption(f"writer **{agents.writer.name}** · judge **{agents.judge.name}** · "
                   f"up to {max_attempts} attempt(s)")
        strip, status, body = st.empty(), st.empty(), st.container()
        done: list[str] = []
        strip.markdown(stepper(done, "load"), unsafe_allow_html=True)
        status.markdown(status_line("Loading the reference sheet and memory…"),
                        unsafe_allow_html=True)
        started, state = time.perf_counter(), None
        try:
            for node, state in stream(topic, agents, max_attempts=max_attempts):
                done.append(node)
                if node == "evaluate":
                    ev = state["evaluations"][-1]
                    nxt = ("ship" if ev.passed else
                           "revise" if state["attempt"] < state["max_attempts"] else "escalate")
                else:
                    nxt = NEXT.get(node)
                strip.markdown(stepper(done, nxt), unsafe_allow_html=True)
                msg = {
                    "plan": "Planning: choosing everyday analogies and a worked example…",
                    "generate": f"Writing attempt {state.get('attempt', 0) + 1} of "
                                f"{max_attempts}…",
                    "evaluate": "Judging: 6 code checks + 8 LLM checks in parallel…",
                    "reflect": "Reflecting: scoring old rules, learning from this run…",
                }.get(nxt or "")
                status.markdown(status_line(msg) if msg else "", unsafe_allow_html=True)
                with body:
                    if node == "plan":
                        plan_block(state["plan"])
                    elif node == "generate":
                        words = len(checks_code.words(state["lesson"].teaching_text()))
                        with st.expander(f"Draft {state['attempt']} — {words} words"):
                            st.markdown(to_markdown(state["lesson"]))
                    elif node == "evaluate":
                        evs = state["evaluations"]
                        eval_card(evs[-1], state["change_logs"][-1],
                                  evs[-2] if len(evs) > 1 else None)
                    elif node == "revise":
                        with st.expander("Feedback sent back to the writer (assembled by code)"):
                            st.code(state["feedback"], language=None)
        except Exception as e:  # noqa: BLE001 - the page is the boundary; show, never crash
            status.empty()
            st.error(f"Run failed: {e}")
            st.stop()
        out = write_run(state)
        st.session_state["last_run"] = (str(out), time.perf_counter() - started)
        st.rerun()  # redraw as the finished view: banner, attempts and the lesson side by side
    elif "last_run" in st.session_state:
        path, secs = st.session_state["last_run"]
        run_view(Path(path), "run", secs)
    else:
        md(stepper([], None))
        md('<div class="empty"><h3>Press ▶ Generate lesson to watch the loop run</h3>'
           "Pick <b>Offline demo</b> for a 5-second run with no key, or a live model for the "
           "real thing (about 3–4 minutes).<div class='howto'>"
           "<div><b>1 · Plan &amp; write</b>The writer picks everyday Indian analogies and "
           "writes the lesson as structured JSON from a checked reference sheet.</div>"
           "<div><b>2 · Judge</b>14 binary checks, no partial credit. An LLM failure must "
           "quote the lesson, or it is overturned.</div>"
           "<div><b>3 · Revise or ship</b>Failures, quotes and fixes go back to the writer. "
           "Max 3 attempts, then a human reviews it. Repeated failures become new rules."
           "</div></div></div>")

# ---------- Past runs -----------------------------------------------------------------------

with tab_past:
    dirs = run_dirs()
    if not dirs:
        st.info("No runs yet.")
    else:
        pick = st.selectbox("Choose a run", dirs, format_func=run_label, key="past-run")
        run_view(pick, "past")

# ---------- Rubric --------------------------------------------------------------------------

with tab_rubric:
    m1, m2, m3 = st.columns(3)
    for col, v, k in [(m1, "14", "binary checks — all must pass"),
                      (m2, "6 + 8", "code checks + LLM checks"),
                      (m3, "0", "partial credit")]:
        col.markdown(f'<div class="mcard"><b>{v}</b><span>{k}</span></div>',
                     unsafe_allow_html=True)
    md('<div class="section-h" style="margin-top:18px">Code checks — deterministic, '
       "same answer every time</div>")
    st.dataframe([
        {"Id": "S1", "Check": "Structure complete",
         "Pass rule": f"hook; what → why → how; worked example ≥ {checks_code.MIN_EXAMPLE_STEPS}"
                      " steps; 3–6 recap points; ≥ 3 quiz questions"},
        {"Id": "S2", "Check": "Right length", "Pass rule": "500–1300 words of teaching text"},
        {"Id": "R1", "Check": "Short sentences",
         "Pass rule": f"average ≤ {checks_code.MAX_AVG_SENTENCE_WORDS} words; at most "
                      f"{checks_code.MAX_LONG_SENTENCES} sentences over "
                      f"{checks_code.LONG_SENTENCE_WORDS} words"},
        {"Id": "R2", "Check": "Easy words", "Pass rule": f"Flesch ≥ {checks_code.MIN_FLESCH:g}"},
        {"Id": "G1", "Check": "Jargon in 'Words to know'",
         "Pass rule": "every reference jargon term used is in the glossary"},
        {"Id": "Q1", "Check": "Quiz well formed",
         "Pass rule": "answer is an option, 3–4 options, each answer explained"},
    ], hide_index=True, width="stretch")
    md('<div class="section-h" style="margin-top:18px">LLM checks — one criterion per call, '
       "run in parallel</div>")
    rows = [{"Id": c.id, "Check": c.name, "Brief dimension": c.dimension,
             "A fail must quote the lesson": "yes" if c.quote_backed else "no — it's an absence",
             "Criterion given to the judge": c.criterion} for c in JUDGE_CHECKS]
    rows += [
        {"Id": "C1", "Check": "Covers every key point", "Brief dimension": "covers the key points",
         "A fail must quote the lesson": "every 'covered' claim needs a quote",
         "Criterion given to the judge": "Each reference key point is TAUGHT, backed by a "
                                         "verbatim quote from the lesson."},
        {"Id": "L1", "Check": "A simulated beginner understands it",
         "Brief dimension": "the outcome", "A fail must quote the lesson": "graded by code",
         "Criterion given to the judge": "A model role-playing the learner answers a held-out "
                                         "quiz from the lesson alone; at most "
                                         f"{LEARNER_PASS_MAX_WRONG} wrong."},
    ]
    st.dataframe(rows, hide_index=True, width="stretch")

# ---------- Memory & feedback ---------------------------------------------------------------

with tab_mem:
    mem = Memory.load()
    if provider == "mock":
        st.caption("Showing the offline demo's separate memory. Pick a live model above to see "
                   "what the system has learned from real runs.")
    m1, m2, m3 = st.columns(3)
    for col, v, k in [(m1, len(mem.runs), "runs remembered"),
                      (m2, len(mem.active_guidelines()), "active learned rules"),
                      (m3, len(mem.feedback), "human feedback notes")]:
        col.markdown(f'<div class="mcard"><b>{v}</b><span>{k}</span></div>',
                     unsafe_allow_html=True)

    left, right = st.columns([1, 1.2], gap="large")
    with left:
        md('<div class="section-h" style="margin-top:18px">Which checks fail on the first try'
           "</div>")
        rows = [{"Check": cid,
                 "First-try fail rate": (100 * s.first_attempt_failed / s.first_attempt_runs
                                         if s.first_attempt_runs else 0.0),
                 "Fails / runs": f"{s.first_attempt_failed}/{s.first_attempt_runs}"}
                for cid, s in sorted(mem.check_stats.items())]
        st.dataframe(rows, hide_index=True, width="stretch", column_config={
            "First-try fail rate": st.column_config.ProgressColumn(
                min_value=0, max_value=100, format="%.0f%%")})
    with right:
        md('<div class="section-h" style="margin-top:18px">Learned rules — in every future '
           "writer prompt</div>")
        if not mem.guidelines:
            st.caption("None yet. A rule is learned when a check fails on the first try in "
                       "2 or more runs.")
        for g in mem.guidelines:
            state_ = "active" if g.active else "retired"
            md(f'<div class="learned"><b>{esc(g.target_check)}</b> · {esc(g.source)} · '
               f"{state_} · helped {g.helped}/{g.uses} runs<br>{esc(g.text)}</div>")
        for cid, notes in mem.judge_notes.items():
            for n in notes:
                md(f'<div class="over">⚖️ Judge note for <b>{esc(cid)}</b> ({esc(n.source)}): '
                   f"{esc(n.text)}</div>")

        md('<div class="section-h" style="margin-top:18px">Give feedback on a shipped lesson'
           "</div>")
        if mem.runs:
            with st.form("feedback"):
                run_id = st.selectbox("Run", [r.run_id for r in reversed(mem.runs)],
                                      key="feedback-run")
                text = st.text_area("Your feedback", placeholder="e.g. The word 'leverage' is "
                                    "too hard for this learner, but B1 passed it.")
                sent = st.form_submit_button("Send feedback", type="primary")
            st.caption("A routing model files it as a writer rule, a note for one judge, or "
                       "nothing. Notes can only make the system stricter.")
            if sent and text.strip():
                try:
                    fb, learned = apply_feedback(make_agents(provider), run_id, text.strip())
                    st.success(f"Filed under **{fb.routed_to}**: "
                               f"{learned or '(nothing to learn)'}")
                except Exception as e:  # noqa: BLE001 - the page is the boundary
                    st.error(str(e))
