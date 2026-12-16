"""Deliberate errors, for proving the evaluator catches what it claims to catch.

Each sabotage plants ONE known defect into a lesson that already passed every check, and names
the checks that should catch it. Running the evaluator on the result is a direct test of the
rubric: if an expected check still passes, the rubric has a blind spot.
"""

from __future__ import annotations

from dataclasses import dataclass

from lessonforge.models import Lesson


@dataclass(frozen=True)
class Sabotage:
    key: str
    label: str
    sentence: str
    where: str            # "how" | "what" | "why" | "hook"
    expected: tuple[str, ...]
    why: str


SABOTAGES: dict[str, Sabotage] = {s.key: s for s in [
    Sabotage(
        "fact", "A factual error",
        "Every night, RAG retrains the language model on all your documents, so the model "
        "memorises them and never needs to search again.",
        "how", ("A1",),
        "Contradicts the reference: RAG adds documents to a searchable store; the model is "
        "never retrained."),
    Sabotage(
        "invented", "An invented statistic",
        "RAG was invented at Google in 2015, and it makes every answer 95% more accurate.",
        "what", ("A2",),
        "None of these specifics - the company, the year, the number - is in the reference."),
    Sabotage(
        "idiom", "Idioms and a Western reference",
        "Honestly, once you get the hang of it, RAG is a piece of cake, just like carving the "
        "turkey at Thanksgiving dinner.",
        "why", ("B1",),
        "Two idioms and a cultural reference this learner may not know."),
    Sabotage(
        "jargon", "Unexplained jargon",
        "Under the hood, the retriever runs approximate nearest-neighbour search over dense "
        "vector embeddings using cosine similarity.",
        "hook", ("J1",),
        "Four technical terms, used in the opening before any of them is explained."),
    Sabotage(
        "long", "Run-on sentences",
        "When a person types a question into the app on their phone the system first takes "
        "that question and turns it into numbers so that it can be compared with the stored "
        "pieces of text in a way that a computer can understand. Then it looks through the "
        "whole collection of documents that the company has stored and it picks out the few "
        "pieces that look closest to the question and keeps them ready for the next step of "
        "the process. After that it puts those pieces together with the question and sends "
        "all of it to the language model which reads everything carefully and finally writes "
        "an answer for the person who asked.",
        "how", ("R1",),
        "Three 30-plus-word sentences; R1 allows at most two. Counted by code, no model."),
]}


def inject(lesson: Lesson, key: str) -> Lesson:
    """A copy of `lesson` with the sabotage sentence planted where it does the most harm."""
    s = SABOTAGES[key]
    broken = lesson.model_copy(deep=True)
    if s.where == "hook":
        broken.hook = f"{broken.hook} {s.sentence}"
        return broken
    target = next((sec for sec in broken.sections if sec.role == s.where), broken.sections[0])
    target.body = f"{target.body}\n\n{s.sentence}"
    return broken
