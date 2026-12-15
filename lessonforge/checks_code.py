"""Checkpoints decided by CODE. Same input -> same verdict, every time, for free. Each one is
binary and says exactly which sentence/term/field failed, because a retry can only fix what
it is shown."""

from __future__ import annotations

import re

from lessonforge.knowledge import Reference
from lessonforge.models import CheckResult, Lesson

# Thresholds live here, in code, and the self-improvement loop may not touch them: a system
# that can lower its own bar will eventually learn to pass by lowering it.
MIN_WORDS, MAX_WORDS = 500, 1300
MAX_AVG_SENTENCE_WORDS = 16
LONG_SENTENCE_WORDS = 25
MAX_LONG_SENTENCES = 2
MIN_FLESCH = 60.0
MIN_EXAMPLE_STEPS = 3
MIN_QUIZ, MIN_RECAP, MAX_RECAP = 3, 3, 6

_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        line = re.sub(r"^\s*([-*]|\d+[.)])\s+", "", line).strip()
        if not line:
            continue
        out += [s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if _WORD.search(s)]
    return out


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def syllables(word: str) -> int:
    w = word.lower().strip("'")
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:es|ed|e)$", "", w) or w
    groups = re.findall(r"[aeiouy]+", w)
    return max(1, len(groups))


def flesch_reading_ease(text: str) -> float:
    sents, ws = sentences(text), words(text)
    if not sents or not ws:
        return 0.0
    syl = sum(syllables(w) for w in ws)
    return 206.835 - 1.015 * (len(ws) / len(sents)) - 84.6 * (syl / len(ws))


def _result(cid, name, dim, passed, reason, evidence=None, fix=""):
    return CheckResult(
        id=cid, name=name, dimension=dim, kind="deterministic", passed=passed,
        reason=reason, evidence=evidence or [], fix_hint="" if passed else fix,
    )


def check_structure(lesson: Lesson) -> CheckResult:
    problems: list[str] = []
    roles = [s.role for s in lesson.sections]
    for needed in ("what", "why", "how"):
        if needed not in roles:
            problems.append(f"no section with role '{needed}'")
    present = [r for r in roles if r in ("what", "why", "how")]
    first_seen = list(dict.fromkeys(present))
    if len(first_seen) == 3 and first_seen != ["what", "why", "how"]:
        problems.append(f"core sections out of order: {first_seen} (want what -> why -> how)")
    if not lesson.hook.strip():
        problems.append("empty hook")
    if len(lesson.worked_example.steps) < MIN_EXAMPLE_STEPS:
        problems.append(f"worked example has {len(lesson.worked_example.steps)} steps "
                        f"(need >= {MIN_EXAMPLE_STEPS})")
    if not MIN_RECAP <= len(lesson.recap) <= MAX_RECAP:
        problems.append(f"recap has {len(lesson.recap)} bullets (need {MIN_RECAP}-{MAX_RECAP})")
    if len(lesson.quiz) < MIN_QUIZ:
        problems.append(f"quiz has {len(lesson.quiz)} questions (need >= {MIN_QUIZ})")
    return _result(
        "S1", "Structure complete", "coherent teaching flow", not problems,
        "All required parts present, in order." if not problems else "; ".join(problems),
        problems, "Add the missing parts; keep sections in the order what -> why -> how.",
    )


def check_length(lesson: Lesson) -> CheckResult:
    n = len(words(lesson.teaching_text()))
    ok = MIN_WORDS <= n <= MAX_WORDS
    return _result(
        "S2", "Right length", "covers the key points", ok,
        f"Teaching text is {n} words (allowed {MIN_WORDS}-{MAX_WORDS}).", [f"{n} words"],
        "Too short: add an example, not more definitions." if n < MIN_WORDS
        else "Too long: cut repetition; keep one example per idea.",
    )


def check_sentence_length(lesson: Lesson) -> CheckResult:
    sents = sentences(lesson.teaching_text())
    lens = [len(words(s)) for s in sents]
    avg = sum(lens) / max(1, len(lens))
    long = [s for s, n in zip(sents, lens) if n > LONG_SENTENCE_WORDS]
    ok = avg <= MAX_AVG_SENTENCE_WORDS and len(long) <= MAX_LONG_SENTENCES
    return _result(
        "R1", "Short sentences", "beginner-friendly language", ok,
        f"Average sentence {avg:.1f} words (max {MAX_AVG_SENTENCE_WORDS}); "
        f"{len(long)} sentences over {LONG_SENTENCE_WORDS} words (max {MAX_LONG_SENTENCES}).",
        long[:6], "Split each listed sentence into two or three short ones. One idea per sentence.",
    )


def check_readability(lesson: Lesson) -> CheckResult:
    score = flesch_reading_ease(lesson.teaching_text())
    ok = score >= MIN_FLESCH
    hard = sorted({w for w in words(lesson.teaching_text()) if syllables(w) >= 4}, key=len)
    return _result(
        "R2", "Easy words (Flesch >= 60)", "beginner-friendly language", ok,
        f"Flesch reading ease {score:.1f} (need >= {MIN_FLESCH}).",
        hard[-12:] if not ok else [],
        "Swap long words for short everyday ones (e.g. 'use' not 'utilise'); keep "
        "the technical term but explain it with short words.",
    )


def _contains(term: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z]){re.escape(term)}s?(?![A-Za-z])", text, re.IGNORECASE) is not None


def jargon_used(text: str, jargon: list[str]) -> list[str]:
    """Jargon terms in `text`, longest first, so 'vector database' is not also counted as
    'vector' - the learner met one term there, not two."""
    used: list[str] = []
    masked = text
    for term in sorted(jargon, key=len, reverse=True):
        if _contains(term, masked):
            used.append(term)
            masked = re.sub(rf"(?<![A-Za-z]){re.escape(term)}s?(?![A-Za-z])", " ", masked,
                            flags=re.IGNORECASE)
    return used


def check_glossary(lesson: Lesson, ref: Reference) -> CheckResult:
    body = "\n".join([lesson.hook, *(s.body for s in lesson.sections),
                      *lesson.worked_example.steps, *lesson.recap])
    glossary_text = " | ".join(g.term for g in lesson.glossary)
    missing = [t for t in jargon_used(body, ref.jargon) if not _contains(t, glossary_text)]
    empty = [g.term for g in lesson.glossary if len(words(g.meaning)) < 4]
    problems = [f"'{t}' is used but not in 'Words to know'" for t in missing]
    problems += [f"glossary meaning for '{t}' is too thin" for t in empty]
    return _result(
        "G1", "Every technical word is in 'Words to know'", "clear, no unexplained jargon",
        not problems, "All jargon is in the glossary." if not problems else "; ".join(problems),
        problems, "Add each listed term to the glossary with a one-line, plain-English meaning, "
        "or replace it with an everyday word.",
    )


def check_quiz(lesson: Lesson) -> CheckResult:
    problems: list[str] = []
    seen: set[str] = set()
    for i, q in enumerate(lesson.quiz, 1):
        if q.answer not in q.options:
            problems.append(f"Q{i}: answer '{q.answer}' is not one of the options")
        if not 3 <= len(q.options) <= 4:
            problems.append(f"Q{i}: has {len(q.options)} options (need 3-4)")
        if len(words(q.explanation)) < 4:
            problems.append(f"Q{i}: explanation missing or too short")
        key = q.question.strip().lower()
        if key in seen:
            problems.append(f"Q{i}: duplicate question")
        seen.add(key)
    return _result(
        "Q1", "Quiz is well formed", "teaches by example", not problems,
        "Every question has a valid answer key and an explanation." if not problems
        else "; ".join(problems), problems,
        "Fix the listed questions: answer must be an option key; explain why it is right.",
    )


def run_code_checks(lesson: Lesson, ref: Reference) -> list[CheckResult]:
    return [
        check_structure(lesson),
        check_length(lesson),
        check_sentence_length(lesson),
        check_readability(lesson),
        check_glossary(lesson, ref),
        check_quiz(lesson),
    ]
