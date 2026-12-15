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


LIST = (
    "# Intro\n\nRAG has three steps.\n\n"
    "1. Retrieve: the system finds the chunks closest to the question.\n"
    "2. Augment: it adds those chunks to the prompt.\n"
)


def test_a_quote_spanning_list_items_or_missing_a_word_still_verifies():
    assert quote_in("Retrieve: the system finds the chunks closest to the question. Augment: "
                    "it adds those chunks to the prompt.", LIST)
    assert quote_in("the system finds chunks closest to the question", LIST)


def test_an_invented_sentence_on_the_same_topic_does_not_verify():
    assert not quote_in("RAG trains the model again on every new document it is given.", LIST)


def test_unverified_coverage_says_so_instead_of_repeating_the_judges_praise():
    points = [{"id": k.id, "covered": True, "quote": "made up text",
               "why": "explained well"} for k in REF.key_points]
    r = run_coverage(Scripted({"points": points}), LESSON, REF, [])
    assert all("unverified" in e and "explained well" not in e for e in r.evidence)
