"""Deliberate errors land where intended, leave the original alone, and the code checks catch
theirs. (Whether the LLM judges catch theirs is a live property - shown in the UI's Break-it
tab against a real model.)"""

import pytest

from lessonforge.checks_code import run_code_checks
from lessonforge.knowledge import load_reference
from lessonforge.mock import GOOD
from lessonforge.models import Lesson
from lessonforge.sabotage import SABOTAGES, inject

REF = load_reference("rag")
CLEAN = Lesson.model_validate(GOOD)


def test_the_clean_lesson_passes_every_code_check():
    assert all(r.passed for r in run_code_checks(CLEAN, REF))


@pytest.mark.parametrize("key", list(SABOTAGES))
def test_each_sabotage_plants_its_sentence_and_leaves_the_original_alone(key):
    broken = inject(CLEAN, key)
    assert SABOTAGES[key].sentence in broken.all_text()
    assert SABOTAGES[key].sentence not in CLEAN.all_text()


def test_run_on_sentences_are_caught_by_code_alone():
    results = {r.id: r for r in run_code_checks(inject(CLEAN, "long"), REF)}
    assert not results["R1"].passed
