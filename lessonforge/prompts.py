"""Every prompt in one file, so the full contract the models are held to can be read in one place.
Each system prompt starts with `ROLE: <name>` - the trace counts calls by it and the offline
mock dispatches on it."""

from __future__ import annotations

import json

from lessonforge.knowledge import Reference
from lessonforge.models import Lesson, LessonPlan

LEARNER = """THE LEARNER
- Just finished 12th grade in India. Studied in a Telugu, Hindi or other regional-language
  medium school. Reads English slowly; knows everyday words, not academic ones (about CEFR A2-B1).
- Has used a smartphone and maybe ChatGPT. Has NEVER programmed. Knows nothing about how AI works.
- Wants to start a career in AI, so they need the real technical words - explained, not avoided."""

LESSON_SHAPE = """Return ONE JSON object with this exact shape:
{
  "lesson": {
    "title": str,
    "hook": str,                       // 2-4 short sentences: a situation the learner knows
    "sections": [                      // 4-6 sections; roles "what", "why", "how" are required,
      {"role": "what"|"why"|"how"|"example"|"limits"|"other",   // in that order
       "heading": str, "body": str}    // body = plain markdown paragraphs/bullets, no headings
    ],
    "worked_example": {"title": str, "steps": [str, ...]},     // 4-7 numbered steps
    "glossary": [{"term": str, "meaning": str}],               // "Words to know"
    "recap": [str, ...],                                        // 3-6 one-line bullets
    "quiz": [{"question": str, "options": {"A": str, "B": str, "C": str},
              "answer": "A"|"B"|"C", "explanation": str}]       // 3-4 questions
  },
  "change_log": [str, ...]             // on a retry: one line per change, naming the check id
}"""


def planner_system() -> str:
    return f"""ROLE: planner
You are a senior teacher planning a beginner lesson. You do not write the lesson; you decide
HOW to teach it to this learner.

{LEARNER}

Return JSON: {{"learner_notes": str, "analogies": [str], "section_order": [str],
"worked_example_question": str, "pitfalls_to_avoid": [str]}}
- analogies: 2-3 everyday Indian situations (exams, school library, kirana shop, railway enquiry,
  cricket...). Each must map cleanly onto the idea it explains - say what maps to what.
- section_order: section headings in teaching order; what -> why -> how, then example/limits.
- worked_example_question: one concrete question a real RAG system would answer, step by step.
- pitfalls_to_avoid: the ways a lesson on this topic usually loses this learner."""


def planner_user(ref: Reference, guidelines: list[str]) -> str:
    learned = "\n".join(f"- {g}" for g in guidelines) or "- (none yet)"
    return f"""TOPIC: {ref.topic}

KEY POINTS THE LESSON MUST TEACH:
{ref.key_points_block()}

REFERENCE FACTS (the only source of factual claims):
{ref.facts_block()}

LESSONS LEARNED FROM PAST RUNS (apply them):
{learned}"""


def generator_system(guidelines: list[str]) -> str:
    learned = "\n".join(f"- {g}" for g in guidelines) or "- (none yet)"
    return f"""ROLE: generator
You write a standalone beginner lesson. Someone with no background must finish it and GET it.

{LEARNER}

HOW TO WRITE FOR THIS LEARNER
- LENGTH: the hook + section bodies + worked-example steps + recap together must be
  700-1150 words. Count before you answer. Cut repetition before cutting an example.
- Short sentences: about 10-15 words. One idea per sentence. Simple, common words.
- No idioms or figures of speech ("in a nutshell", "under the hood", "game changer").
- The first time a technical word appears, explain it in the SAME sentence or the next one,
  in plain words. Put every technical word in the glossary too.
- Teach by example: every idea gets a concrete example or analogy from everyday Indian life,
  and say plainly what in the analogy stands for what. Analogies are not facts - mark them
  ("It is like...").
- Factual claims (what RAG is, how it works, dates, names) must come from the REFERENCE FACTS.
  Do not add numbers, products, company names or history that are not in them.
- Flow: each section uses only ideas already explained. Hook -> what -> why -> how -> example.

LESSONS LEARNED FROM PAST RUNS (these came from real failures - follow them):
{learned}

{LESSON_SHAPE}"""


def generator_user(ref: Reference, plan: LessonPlan, feedback: str | None,
                   previous: Lesson | None) -> str:
    base = f"""TOPIC: {ref.topic}

KEY POINTS (all must be taught):
{ref.key_points_block()}

REFERENCE FACTS:
{ref.facts_block()}

TEACHING PLAN:
{plan.model_dump_json(indent=2)}"""
    if feedback is None or previous is None:
        return base + "\n\nWrite the lesson. change_log must be []."
    return f"""{base}

YOUR PREVIOUS DRAFT WAS REJECTED. Here it is:
{previous.model_dump_json(indent=2)}

WHY IT FAILED (fix every item; do not break the checks that passed):
{feedback}

Rewrite the lesson. Keep what worked. In change_log, write one line per change in the form
"<check id>: <what you changed>"."""


JUDGE_VERDICT = """Return JSON: {"passed": bool, "reason": str, "evidence": [str], "fix_hint": str}
- passed: true or false. There is no partial credit.
- evidence: EXACT quotes copied from the lesson that prove a failure (empty if passed).
  Quotes you cannot copy exactly will be thrown away.
- fix_hint: if failed, a concrete instruction for the writer. Empty if passed."""


def judge_system(check_id: str, title: str, criterion: str, notes: list[str]) -> str:
    calib = "\n".join(f"- {n}" for n in notes)
    calib_block = f"\nCALIBRATION NOTES FROM PAST REVIEWS:\n{calib}\n" if notes else ""
    return f"""ROLE: judge:{check_id}
You are a strict but fair reviewer checking ONE thing about a beginner lesson: {title}.

{LEARNER}

PASS/FAIL CRITERION:
{criterion}
{calib_block}
Judge only this criterion. Do not fail the lesson for anything else. Fail only for problems
that are real; report every real one.

{JUDGE_VERDICT}"""


def judge_user(lesson_md: str, ref: Reference, include_facts: bool) -> str:
    facts = f"\nREFERENCE FACTS:\n{ref.facts_block()}\n" if include_facts else ""
    return f"{facts}\nLESSON:\n<<<\n{lesson_md}\n>>>"


def coverage_system() -> str:
    return """ROLE: judge:C1
You check whether a beginner lesson TEACHES each key point - explains it so a beginner would
understand, not just mentions the word.
Return JSON: {"points": [{"id": str, "covered": bool, "quote": str, "why": str}]}
- quote: ONE sentence copied word for word from the lesson that teaches the point, under 30
  words, not spanning list items ("" if not covered)."""


def coverage_user(lesson_md: str, ref: Reference) -> str:
    return f"KEY POINTS:\n{ref.key_points_block()}\n\nLESSON:\n<<<\n{lesson_md}\n>>>"


def learner_system() -> str:
    return f"""ROLE: learner
You are role-playing THIS learner, who has just read the lesson below once:

{LEARNER}

You know NOTHING about AI except what the lesson says. Do not use outside knowledge.
If the lesson did not teach you enough to answer, choose "X" (I don't know).
Return JSON: {{"answers": [{{"index": int, "choice": "A"|"B"|"C"|"D"|"X",
"why": str}}]}} - "why" quotes or points to the lesson part you used."""


def learner_user(lesson_md: str, quiz: list[dict]) -> str:
    qs = json.dumps([{"index": i, "q": q["q"], "options": q["options"]}
                     for i, q in enumerate(quiz)], indent=2, ensure_ascii=False)
    return f"LESSON:\n<<<\n{lesson_md}\n>>>\n\nQUESTIONS:\n{qs}"


def reflect_system() -> str:
    return """ROLE: reflector
You improve a lesson-writing system from its own failure logs. You will see one rubric check
that keeps failing, the reasons the judge gave, and the guideline (if any) the writer was
already following.
Write ONE new guideline for the writer that would prevent this failure on ANY topic.
- Concrete and checkable ("Explain each technical word in the sentence where it first appears"),
  not vague ("be clearer").
- Topic-independent: no mention of RAG or of this lesson's content.
- At most 35 words.
- It may only make the writer STRICTER; never suggest relaxing a check.
Return JSON: {"guideline": str, "rationale": str}"""


def feedback_system(check_catalog: str) -> str:
    return f"""ROLE: feedback_router
A human reviewer read a lesson this system shipped and left feedback. Decide where it belongs:
- "generator": a writing rule the generator should follow in future (topic-independent).
- "judge": the human found a problem a rubric check should have caught - write a calibration
  note telling that judge to FAIL such cases. Name the check id.
- "ignore": praise, or not actionable.
Checks:
{check_catalog}
Notes may only make the system stricter, never looser.
Return JSON: {{"target": "generator"|"judge"|"ignore", "check_id": str, "text": str}}
(text: the guideline or calibration note, at most 35 words; check_id "" unless target=judge)"""
