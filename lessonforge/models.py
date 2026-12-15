"""Data shapes shared by every node. The lesson is STRUCTURED on purpose: a structure can be
checked by code, so the expensive and noisy LLM judge is only used where meaning matters."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SectionRole = Literal["what", "why", "how", "example", "limits", "other"]


class Section(BaseModel):
    role: SectionRole
    heading: str
    body: str = Field(description="Plain markdown paragraphs. No headings inside.")


class GlossaryEntry(BaseModel):
    term: str
    meaning: str


class WorkedExample(BaseModel):
    title: str
    steps: list[str]


class QuizItem(BaseModel):
    question: str
    options: dict[str, str]
    answer: str
    explanation: str


class Lesson(BaseModel):
    title: str
    hook: str = Field(description="2-4 sentences that make the learner care.")
    sections: list[Section]
    worked_example: WorkedExample
    glossary: list[GlossaryEntry]
    recap: list[str]
    quiz: list[QuizItem]

    def all_text(self) -> str:
        """Every word the learner reads, in reading order (the glossary and quiz included)."""
        parts = [self.title, self.hook]
        for s in self.sections:
            parts += [s.heading, s.body]
        parts += [self.worked_example.title, *self.worked_example.steps]
        parts += [f"{g.term}: {g.meaning}" for g in self.glossary]
        parts += self.recap
        for q in self.quiz:
            parts += [q.question, *q.options.values(), q.explanation]
        return "\n".join(parts)

    def teaching_text(self) -> str:
        """The prose a learner reads BEFORE the glossary/quiz - what readability is judged on."""
        parts = [self.hook]
        parts += [s.body for s in self.sections]
        parts += self.worked_example.steps
        parts += self.recap
        return "\n".join(parts)


class GeneratorOutput(BaseModel):
    lesson: Lesson
    change_log: list[str] = Field(
        default_factory=list,
        description="On a retry: one line per change made, naming the failed check it fixes.",
    )


class LessonPlan(BaseModel):
    learner_notes: str
    analogies: list[str]
    section_order: list[str]
    worked_example_question: str
    pitfalls_to_avoid: list[str]


class CheckResult(BaseModel):
    id: str
    name: str
    dimension: str
    kind: Literal["deterministic", "judge", "simulation"]
    passed: bool
    reason: str
    evidence: list[str] = Field(default_factory=list)
    fix_hint: str = ""


class Evaluation(BaseModel):
    attempt: int
    results: list[CheckResult]

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if not r.passed]
