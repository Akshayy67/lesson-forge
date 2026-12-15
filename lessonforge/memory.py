"""Memory that persists across runs (memory/memory.json) and is how the system improves itself.

What it stores and who reads it:
  check_stats   per-check pass/fail counts            -> decides WHEN to learn
  failures      recent judge reasons per check        -> what the reflector learns FROM
  guidelines    learned writing rules + their record  -> injected into planner + generator
  judge_notes   rubric calibration (human-sourced)    -> appended to that judge's prompt
  feedback      raw human feedback on shipped lessons -> routed to a guideline or a judge note
  runs          one line per run                      -> history + the report

Guard rails: memory may only make the system STRICTER. Code thresholds are never written here,
and a guideline that does not help is retired rather than kept forever.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

MEMORY_PATH = Path(__file__).resolve().parent.parent / "memory" / "memory.json"


def memory_path() -> Path:
    """LF_MEMORY_PATH lets tests and dry runs use a scratch memory."""
    return Path(os.environ.get("LF_MEMORY_PATH") or MEMORY_PATH)

LEARN_AFTER_FIRST_ATTEMPT_FAILS = 2   # a check must fail first-time in 2+ runs before we learn
RETIRE_AFTER_USES = 3                 # judge a guideline after it has been tried this many runs
RETIRE_BELOW_HELP_RATE = 0.34         # ...and retire it if it helped in fewer than 1 in 3
MAX_ACTIVE_GUIDELINES = 10
MAX_FAILURE_REASONS = 8


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class CheckStat(BaseModel):
    evaluated: int = 0
    failed: int = 0
    first_attempt_runs: int = 0
    first_attempt_failed: int = 0


class Guideline(BaseModel):
    id: str = Field(default_factory=lambda: "g-" + uuid.uuid4().hex[:6])
    text: str
    target_check: str
    source: str  # "reflection" | "human"
    created: str = Field(default_factory=now)
    active: bool = True
    uses: int = 0
    helped: int = 0  # runs where it was active and its check passed on the FIRST attempt
    retired_reason: str = ""


class JudgeNote(BaseModel):
    text: str
    source: str
    created: str = Field(default_factory=now)


class Feedback(BaseModel):
    run_id: str
    text: str
    created: str = Field(default_factory=now)
    routed_to: str = ""


class RunSummary(BaseModel):
    run_id: str
    topic: str
    created: str
    status: str
    attempts: int
    first_attempt_failures: list[str]
    final_failures: list[str]


class Memory(BaseModel):
    version: int = 1
    check_stats: dict[str, CheckStat] = {}
    failures: dict[str, list[str]] = {}
    guidelines: list[Guideline] = []
    judge_notes: dict[str, list[JudgeNote]] = {}
    feedback: list[Feedback] = []
    runs: list[RunSummary] = []

    # ---- persistence -------------------------------------------------------------------
    @classmethod
    def load(cls, path: Path | None = None) -> Memory:
        path = path or memory_path()
        if path.exists():
            return cls.model_validate(json.loads(path.read_text(encoding="utf-8")))
        return cls()

    def save(self, path: Path | None = None) -> None:
        path = path or memory_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(path)  # atomic: a crash mid-write never leaves half a memory

    # ---- reads used by the pipeline ---------------------------------------------------------
    def active_guidelines(self) -> list[Guideline]:
        return [g for g in self.guidelines if g.active]

    def notes_for_judges(self) -> dict[str, list[str]]:
        return {cid: [n.text for n in notes] for cid, notes in self.judge_notes.items()}

    # ---- writes ---------------------------------------------------------------------------
    def record_evaluation(self, results: list, attempt: int) -> None:
        for r in results:
            st = self.check_stats.setdefault(r.id, CheckStat())
            st.evaluated += 1
            if attempt == 1:
                st.first_attempt_runs += 1
            if not r.passed:
                st.failed += 1
                if attempt == 1:
                    st.first_attempt_failed += 1
                reasons = self.failures.setdefault(r.id, [])
                detail = r.reason + (f" | e.g. {r.evidence[0]}" if r.evidence else "")
                reasons.append(detail[:400])
                del reasons[:-MAX_FAILURE_REASONS]

    def score_guidelines(self, first_attempt_failed: set[str]) -> None:
        """Each active guideline was in the prompt this run: did its check pass first time?"""
        for g in self.active_guidelines():
            g.uses += 1
            if g.target_check not in first_attempt_failed:
                g.helped += 1
            if g.uses >= RETIRE_AFTER_USES and g.helped / g.uses < RETIRE_BELOW_HELP_RATE:
                g.active = False
                g.retired_reason = (f"helped {g.helped}/{g.uses} runs; replaced by a "
                                    "re-learned rule")

    def checks_needing_a_lesson(self, failed_this_run: set[str]) -> list[str]:
        """Repeated first-attempt failures with no WORKING guideline -> worth reflecting on."""
        out = []
        for cid in sorted(failed_this_run):
            st = self.check_stats.get(cid)
            if not st or st.first_attempt_failed < LEARN_AFTER_FIRST_ATTEMPT_FAILS:
                continue
            if any(g.target_check == cid for g in self.active_guidelines()):
                continue
            out.append(cid)
        return out

    def add_guideline(self, text: str, target_check: str, source: str) -> Guideline | None:
        text = text.strip()
        if not text or any(g.text.lower() == text.lower() for g in self.guidelines if g.active):
            return None
        g = Guideline(text=text, target_check=target_check, source=source)
        self.guidelines.append(g)
        active = self.active_guidelines()
        if len(active) > MAX_ACTIVE_GUIDELINES:  # drop the least helpful, never the newest
            worst = min(active[:-1], key=lambda x: (x.helped / max(1, x.uses), x.created))
            worst.active = False
            worst.retired_reason = "guideline cap reached; least helpful"
        return g

    def add_judge_note(self, check_id: str, text: str, source: str) -> None:
        self.judge_notes.setdefault(check_id, []).append(JudgeNote(text=text, source=source))
