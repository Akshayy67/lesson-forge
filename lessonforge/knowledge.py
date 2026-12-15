"""Grounding: a curated reference sheet per topic. The generator writes FROM it and the accuracy
judges check AGAINST it, so "accurate" means "agrees with a source a human vetted", not
"sounds right to another model"."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"


class Fact(BaseModel):
    id: str
    text: str


class KeyPoint(BaseModel):
    id: str
    text: str
    facts: list[str]


class QuizQuestion(BaseModel):
    q: str
    options: dict[str, str]
    answer: str


class Reference(BaseModel):
    topic: str
    aliases: list[str]
    facts: list[Fact]
    key_points: list[KeyPoint]
    jargon: list[str]
    comprehension_quiz: list[QuizQuestion]

    def facts_block(self) -> str:
        return "\n".join(f"[{f.id}] {f.text}" for f in self.facts)

    def key_points_block(self) -> str:
        return "\n".join(f"[{k.id}] {k.text}" for k in self.key_points)


def _norm(s: str) -> str:
    return " ".join(s.lower().replace("(", " ").replace(")", " ").split())


def load_reference(topic: str) -> Reference:
    """Find the reference whose topic or alias appears in the requested topic."""
    wanted = _norm(topic)
    for path in sorted(KNOWLEDGE_DIR.glob("*.json")):
        ref = Reference.model_validate(json.loads(path.read_text(encoding="utf-8")))
        names = [_norm(ref.topic), *(_norm(a) for a in ref.aliases)]
        if any(n == wanted or n in wanted for n in names):
            return ref
    available = ", ".join(p.stem for p in KNOWLEDGE_DIR.glob("*.json"))
    raise LookupError(
        f"No reference sheet for {topic!r}. Add knowledge/<topic>.json (available: {available}). "
        "The system refuses to write an ungrounded lesson rather than guess."
    )
