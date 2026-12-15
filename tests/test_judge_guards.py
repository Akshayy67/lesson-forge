import json

from lessonforge.checks_judge import JUDGE_CHECKS, quote_in, run_coverage, run_judge
from lessonforge.knowledge import load_reference

REF = load_reference("rag")
LESSON = "# Intro\n\nRAG stands for Retrieval-Augmented Generation. It looks things up."


class Scripted:
    name = "scripted"

    def __init__(self, reply: dict):
        self.reply = reply

    def complete(self, system, user, *, json_mode, temperature):
        return json.dumps(self.reply)


def test_quote_matching_ignores_markdown_and_spacing():
    assert quote_in("rag  stands for retrieval-augmented generation", "**RAG** stands for "
                    "Retrieval-Augmented Generation.")
    assert not quote_in("RAG retrains the model", LESSON)


def test_a_fail_with_an_invented_quote_is_overturned_and_says_so():
    a1 = next(c for c in JUDGE_CHECKS if c.id == "A1")
    llm = Scripted({"passed": False, "reason": "wrong", "evidence": ["RAG retrains the model"],
                    "fix_hint": "x"})
    r = run_judge(llm, a1, LESSON, REF, [])
    assert r.passed and r.reason.startswith("OVERTURNED")


def test_a_fail_with_a_real_quote_stands():
    a1 = next(c for c in JUDGE_CHECKS if c.id == "A1")
    llm = Scripted({"passed": False, "reason": "wrong", "evidence": ["It looks things up."],
                    "fix_hint": "x"})
    r = run_judge(llm, a1, LESSON, REF, [])
    assert not r.passed and r.evidence == ["It looks things up."]


def test_absence_checks_are_not_overturned_for_lacking_quotes():
    e1 = next(c for c in JUDGE_CHECKS if c.id == "E1")
    r = run_judge(Scripted({"passed": False, "reason": "no example in 'why'", "evidence": []}),
                  e1, LESSON, REF, [])
    assert not r.passed


def test_coverage_claim_without_a_real_quote_counts_as_missing():
    points = [{"id": k.id, "covered": True, "quote": "made up text"} for k in REF.key_points]
    r = run_coverage(Scripted({"points": points}), LESSON, REF, [])
    assert not r.passed and len(r.evidence) == len(REF.key_points)
