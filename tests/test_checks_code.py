from lessonforge.checks_code import (
    check_glossary,
    check_quiz,
    check_sentence_length,
    check_structure,
    flesch_reading_ease,
    jargon_used,
    sentences,
)
from lessonforge.knowledge import load_reference
from lessonforge.mock import GOOD
from lessonforge.models import Lesson

REF = load_reference("Introduction to RAG")


def lesson(**changes) -> Lesson:
    data = {**GOOD, **changes}
    return Lesson.model_validate(data)


def test_the_good_fixture_passes_every_code_check():
    from lessonforge.checks_code import run_code_checks

    assert [r.id for r in run_code_checks(lesson(), REF) if not r.passed] == []


def test_sentences_split_list_items_and_sentences():
    assert sentences("One. Two two!\n- Three is here\n1. Four") == [
        "One.", "Two two!", "Three is here", "Four"]


def test_simple_text_reads_easier_than_academic_text():
    simple = "The cat sat on the mat. It was a sunny day. We had tea."
    hard = ("Retrieval-augmented architectures operationalise heterogeneous institutional "
            "documentation through probabilistic vectorisation methodologies.")
    assert flesch_reading_ease(simple) > 80 > flesch_reading_ease(hard)


def test_longest_jargon_wins_so_a_compound_term_counts_once():
    used = jargon_used("Store it in a vector database.", ["vector", "vector database"])
    assert used == ["vector database"]


def test_unglossed_jargon_fails_and_names_the_term():
    glossary = [g for g in GOOD["glossary"] if g["term"] != "Embedding"]
    r = check_glossary(lesson(glossary=glossary), REF)
    assert not r.passed and any("embedding" in e for e in r.evidence)


def test_a_long_run_on_sentence_is_quoted_back():
    long = " ".join(["word"] * 40) + "."
    sections = [dict(s) for s in GOOD["sections"]]
    sections[0] = {**sections[0], "body": (long + " ") * 3}
    r = check_sentence_length(lesson(sections=sections))
    assert not r.passed and r.evidence and r.evidence[0].startswith("word word")


def test_sections_out_of_order_fail_structure():
    s = GOOD["sections"]
    r = check_structure(lesson(sections=[s[1], s[0], s[2], s[3]]))
    assert not r.passed and "out of order" in r.reason


def test_quiz_answer_must_be_an_option():
    quiz = [dict(q) for q in GOOD["quiz"]]
    quiz[0] = {**quiz[0], "answer": "D"}
    assert not check_quiz(lesson(quiz=quiz)).passed
