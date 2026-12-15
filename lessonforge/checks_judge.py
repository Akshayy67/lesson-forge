"""Checkpoints that need judgement. Each is a SEPARATE call with ONE criterion: a single call
grading six things drifts toward one overall impression (the halo effect) and its reasons blur.
Two guards keep an LLM judge honest:
  1. A quote-backed fail must quote the lesson EXACTLY; unverifiable quotes are discarded, and a
     fail left with no evidence is overturned (and the overturn is logged, never hidden).
  2. The learner simulation is graded by CODE against a held-out answer key the writer never saw.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from difflib import SequenceMatcher

from pydantic import BaseModel

from lessonforge import prompts
from lessonforge.knowledge import Reference
from lessonforge.llm import LLM, call_json
from lessonforge.models import CheckResult


@dataclass(frozen=True)
class JudgeCheck:
    id: str
    name: str
    dimension: str
    criterion: str
    needs_facts: bool
    quote_backed: bool  # a fail must point at text; False when the failure is an ABSENCE


JUDGE_CHECKS: list[JudgeCheck] = [
    JudgeCheck(
        "A1", "No factual errors", "accurate & grounded",
        "FAIL if any statement about the topic contradicts the REFERENCE FACTS or is technically "
        "wrong (e.g. says RAG retrains the model, or that RAG makes answers always correct). "
        "Clearly-marked analogies are not factual claims.",
        needs_facts=True, quote_backed=True,
    ),
    JudgeCheck(
        "A2", "No invented specifics", "accurate & grounded",
        "FAIL if the lesson states a specific fact that is NOT supported by the REFERENCE FACTS: "
        "numbers, dates, names of people/companies/products, performance claims, or history. "
        "General explanations and analogies are fine.",
        needs_facts=True, quote_backed=True,
    ),
    JudgeCheck(
        "B1", "Language this learner can read", "beginner-friendly language",
        "FAIL if the lesson contains any of: (a) idioms or figures of speech, (b) uncommon "
        "English words a learner at CEFR A2-B1 would not know, used without explanation, "
        "(c) references that assume a Western cultural background. Technical AI terms are NOT "
        "judged here (another check covers them). Report only words that would actually stop "
        "this learner.",
        needs_facts=False, quote_backed=True,
    ),
    JudgeCheck(
        "J1", "Jargon explained where it first appears", "clear, no unexplained jargon",
        "FAIL if a technical term (e.g. LLM, embedding, vector database, chunk, prompt, "
        "hallucination) is used in the lesson body BEFORE it is explained in plain words, or is "
        "never explained in the body at all. A glossary at the end does not count as explaining "
        "it where it is used. Quote the first sentence where the unexplained term appears.",
        needs_facts=False, quote_backed=True,
    ),
    JudgeCheck(
        "E1", "Teaches by example", "teaches by example",
        "PASS only if ALL hold: (1) the 'what', 'why' and 'how' parts each contain a concrete "
        "example or analogy from everyday life this learner knows; (2) each analogy says what "
        "maps to what; (3) the worked example follows ONE real question through every step from "
        "question to answer. FAIL otherwise and say which part lacks an example.",
        needs_facts=False, quote_backed=False,
    ),
    JudgeCheck(
        "F1", "Coherent teaching flow", "coherent teaching flow",
        "PASS only if ALL hold: (1) every idea is explained before it is used; (2) sections "
        "follow a logical order (problem -> idea -> how it works -> example -> limits); "
        "(3) no two parts contradict each other; (4) the recap and quiz cover only what was "
        "taught. FAIL otherwise and name the break.",
        needs_facts=False, quote_backed=False,
    ),
]


class _Verdict(BaseModel):
    passed: bool
    reason: str
    evidence: list[str] = []
    fix_hint: str = ""


class _Point(BaseModel):
    id: str
    covered: bool
    quote: str = ""
    why: str = ""


class _Coverage(BaseModel):
    points: list[_Point]


class _Answer(BaseModel):
    index: int
    choice: str
    why: str = ""


class _Answers(BaseModel):
    answers: list[_Answer]


def _norm(s: str) -> str:
    s = re.sub(r"[*_`#>]", "", s)
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    return " ".join(s.lower().split()).strip(" .\"'")


def _tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", _norm(s))


QUOTE_MATCH_SHARE = 0.85  # share of the quote's words found in order, in runs of 3+ words
QUOTE_MIN_RUN = 3


def quote_in(quote: str, text: str) -> bool:
    """Is `quote` really from `text`? Exact after normalising markdown and spacing; or, for
    quotes of 6+ words, 85% of its words appear IN ORDER in the text, counting only runs of
    3+ consecutive matching words. That tolerates what judges actually do - quote across
    list items, drop a word - while an invented sentence on the same topic still fails: it
    shares single words with the lesson, not runs."""
    q = _norm(quote)
    if not q:
        return False
    if q in _norm(text):
        return True
    qt = _tokens(quote)
    if len(qt) < 6:
        return False
    blocks = SequenceMatcher(None, qt, _tokens(text), autojunk=False).get_matching_blocks()
    matched = sum(b.size for b in blocks if b.size >= QUOTE_MIN_RUN)
    return matched / len(qt) >= QUOTE_MATCH_SHARE


def run_judge(llm: LLM, check: JudgeCheck, lesson_md: str, ref: Reference,
              notes: list[str]) -> CheckResult:
    v = call_json(
        llm,
        prompts.judge_system(check.id, check.name, check.criterion, notes),
        prompts.judge_user(lesson_md, ref, check.needs_facts),
        _Verdict,
    )
    passed, reason, evidence = v.passed, v.reason, v.evidence
    if not passed and check.quote_backed:
        verified = [q for q in evidence if quote_in(q, lesson_md)]
        if not verified:
            passed = True
            reason = (f"OVERTURNED: judge failed this but none of its {len(evidence)} quote(s) "
                      f"appear in the lesson. Original reason: {v.reason}")
        evidence = verified
    return CheckResult(
        id=check.id, name=check.name, dimension=check.dimension, kind="judge",
        passed=passed, reason=reason, evidence=evidence if not passed else [],
        fix_hint="" if passed else v.fix_hint,
    )


def run_coverage(llm: LLM, lesson_md: str, ref: Reference, notes: list[str]) -> CheckResult:
    system = prompts.coverage_system()
    if notes:
        system += "\nCALIBRATION NOTES FROM PAST REVIEWS:\n" + "\n".join(f"- {n}" for n in notes)
    cov = call_json(llm, system, prompts.coverage_user(lesson_md, ref), _Coverage)
    by_id = {p.id: p for p in cov.points}
    missing: list[str] = []
    for kp in ref.key_points:
        p = by_id.get(kp.id)
        # A "covered" claim must quote the lesson; otherwise the point is treated as missing.
        if p is None or not p.covered:
            missing.append(f"{kp.id} ({kp.text})" + (f": {p.why}" if p and p.why else ""))
        elif not quote_in(p.quote, lesson_md):
            missing.append(f"{kp.id} ({kp.text}): judge said covered, but its quote is not "
                           "in the lesson - unverified, so counted as missing")
    return CheckResult(
        id="C1", name="Covers every key point", dimension="covers the key points",
        kind="judge", passed=not missing,
        reason="All key points are taught." if not missing
        else f"{len(missing)} key point(s) not taught.",
        evidence=missing,
        fix_hint="" if not missing else "Teach each listed point with a plain explanation and "
        "an example, in the section where it belongs.",
    )


LEARNER_PASS_MAX_WRONG = 1


def run_learner_sim(llm: LLM, lesson_md: str, ref: Reference) -> CheckResult:
    quiz = [q.model_dump() for q in ref.comprehension_quiz]
    got = call_json(llm, prompts.learner_system(), prompts.learner_user(lesson_md, quiz),
                    _Answers, temperature=0.0)
    choice = {a.index: (a.choice.strip().upper()[:1], a.why) for a in got.answers}
    wrong: list[str] = []
    for i, q in enumerate(ref.comprehension_quiz):
        c, why = choice.get(i, ("X", "no answer"))
        if c != q.answer:
            wrong.append(f"Q: {q.q} | learner chose {c} (correct {q.answer}) | {why}")
    n = len(ref.comprehension_quiz)
    passed = len(wrong) <= LEARNER_PASS_MAX_WRONG
    return CheckResult(
        id="L1", name="A simulated beginner understands it", dimension="covers the key points",
        kind="simulation", passed=passed,
        reason=f"Simulated learner answered {n - len(wrong)}/{n} held-out questions correctly "
               f"(need {n - LEARNER_PASS_MAX_WRONG}).",
        evidence=wrong,
        fix_hint="" if passed else "The learner could not answer these from the lesson alone. "
        "Teach the idea behind each one explicitly, with an example.",
    )


def run_llm_checks(llm: LLM, lesson_md: str, ref: Reference,
                   judge_notes: dict[str, list[str]]) -> list[CheckResult]:
    """All judges in parallel: they are independent, and wall-clock is what a reviewer waits on."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(run_judge, llm, c, lesson_md, ref, judge_notes.get(c.id, []))
                   for c in JUDGE_CHECKS]
        futures.append(pool.submit(run_coverage, llm, lesson_md, ref, judge_notes.get("C1", [])))
        futures.append(pool.submit(run_learner_sim, llm, lesson_md, ref))
        return [f.result() for f in futures]
