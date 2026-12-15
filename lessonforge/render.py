"""Structured lesson -> the markdown a learner reads. Judges see exactly this text, so what is
judged is what ships."""

from __future__ import annotations

from lessonforge.models import Lesson


def to_markdown(lesson: Lesson, *, with_answers: bool = True) -> str:
    out = [f"# {lesson.title}", "", lesson.hook, ""]
    for s in lesson.sections:
        out += [f"## {s.heading}", "", s.body.strip(), ""]
    out += [f"## Worked example: {lesson.worked_example.title}", ""]
    out += [f"{i}. {step}" for i, step in enumerate(lesson.worked_example.steps, 1)]
    out += ["", "## Words to know", ""]
    out += [f"- **{g.term}**: {g.meaning}" for g in lesson.glossary]
    out += ["", "## Quick recap", ""]
    out += [f"- {r}" for r in lesson.recap]
    out += ["", "## Check yourself", ""]
    for i, q in enumerate(lesson.quiz, 1):
        out += [f"**{i}. {q.question}**", ""]
        out += [f"- {k}) {v}" for k, v in q.options.items()]
        if with_answers:
            answer = f"<details><summary>Answer</summary>{q.answer} - {q.explanation}</details>"
            out += ["", answer]
        out.append("")
    return "\n".join(out).strip() + "\n"
