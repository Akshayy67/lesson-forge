"""Provider adapters behind one tiny interface. Every node asks for JSON and validates it with
pydantic; a parse failure is fed back to the model once, then raised (never silently patched)."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ValidationError

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4.1-mini", "mock": "mock"}


class LLM(Protocol):
    name: str

    def complete(self, system: str, user: str, *, json_mode: bool, temperature: float) -> str: ...


@dataclass
class CallStats:
    calls: int = 0
    seconds: float = 0.0
    by_role: dict[str, int] = field(default_factory=dict)


STATS = CallStats()


def _role_of(system: str) -> str:
    m = re.match(r"ROLE:\s*(\S+)", system)
    return m.group(1) if m else "unknown"


class GeminiLLM:
    def __init__(self, model: str):
        from google import genai

        self.name = f"gemini/{model}"
        self._model = model
        self._client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def complete(self, system: str, user: str, *, json_mode: bool, temperature: float) -> str:
        from google.genai import types

        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )
        resp = self._client.models.generate_content(model=self._model, contents=user, config=cfg)
        return resp.text or ""


class OpenAICompatLLM:
    """OpenAI, or anything speaking its API (Groq, OpenRouter, Ollama) via OPENAI_BASE_URL."""

    def __init__(self, model: str):
        from openai import OpenAI

        self.name = f"openai/{model}"
        self._model = model
        self._client = OpenAI(base_url=os.environ.get("OPENAI_BASE_URL") or None)
        self._fixed_temperature = False

    def complete(self, system: str, user: str, *, json_mode: bool, temperature: float) -> str:
        kwargs: dict = {
            "model": self._model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if not self._fixed_temperature:
            kwargs["temperature"] = temperature
        try:
            resp = self._client.chat.completions.create(**kwargs)
        except Exception as e:  # reasoning models accept only the default temperature
            if "temperature" in str(e) and not self._fixed_temperature:
                self._fixed_temperature = True
                return self.complete(system, user, json_mode=json_mode, temperature=temperature)
            raise
        return resp.choices[0].message.content or ""


class AnthropicLLM:
    """Official SDK. The model id is never hard-coded: it comes from LF_GEN_MODEL /
    LF_JUDGE_MODEL. Current models reject sampling parameters, so depth is set with
    `effort` instead of temperature: judges run at LF_JUDGE_EFFORT (default low, they
    answer one narrow question), the writer at LF_GEN_EFFORT (default medium)."""

    def __init__(self, model: str, effort: str):
        import anthropic

        self.name = f"anthropic/{model}"
        self._model = model
        self._effort = effort
        self._client = anthropic.Anthropic(max_retries=4)

    def complete(self, system: str, user: str, *, json_mode: bool, temperature: float) -> str:
        if json_mode:
            user += "\n\nReply with ONLY the JSON object - no prose, no code fences."
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": self._effort},
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("model declined the request (stop_reason=refusal)")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("reply hit max_tokens before the JSON was complete")
        return "".join(b.text for b in resp.content if b.type == "text")


def make_llm(provider: str, model: str | None, *, role: str = "writer") -> LLM:
    if provider == "anthropic":
        if not model:
            raise ValueError("LF_PROVIDER=anthropic needs LF_GEN_MODEL (and optionally "
                             "LF_JUDGE_MODEL) set in .env")
        effort = os.environ.get("LF_JUDGE_EFFORT" if role == "judge" else "LF_GEN_EFFORT")
        return AnthropicLLM(model, effort or ("low" if role == "judge" else "medium"))
    model = model or DEFAULT_MODELS[provider]
    if provider == "gemini":
        return GeminiLLM(model)
    if provider == "openai":
        return OpenAICompatLLM(model)
    if provider == "mock":
        from lessonforge.mock import MockLLM

        return MockLLM()
    raise ValueError(f"unknown provider {provider!r} (gemini | openai | mock)")


def _extract_json(text: str) -> str:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end != -1 else text


def call(llm: LLM, system: str, user: str, *, temperature: float = 0.0) -> str:
    """One provider call with bounded retry on transient errors; counted for the run trace."""
    role = _role_of(system)
    last: Exception | None = None
    for attempt in range(4):
        t0 = time.perf_counter()
        try:
            out = llm.complete(system, user, json_mode=True, temperature=temperature)
            STATS.calls += 1
            STATS.by_role[role] = STATS.by_role.get(role, 0) + 1
            STATS.seconds += time.perf_counter() - t0
            return out
        except Exception as e:
            msg = str(e)
            transient = any(s in msg for s in ("429", "500", "502", "503", "504", "overloaded"))
            if not transient or attempt == 3:
                raise
            last = e
            time.sleep(2 * (attempt + 1) ** 2)
    raise RuntimeError("unreachable") from last


def call_json[M: BaseModel](
    llm: LLM, system: str, user: str, schema: type[M], *, temperature: float = 0.0
) -> M:
    raw = call(llm, system, user, temperature=temperature)
    try:
        return schema.model_validate(json.loads(_extract_json(raw)))
    except (json.JSONDecodeError, ValidationError) as e:
        repair = (
            f"{user}\n\nYour previous reply was not valid JSON for the required shape.\n"
            f"Error: {str(e)[:800]}\nReply again with ONLY the corrected JSON object."
        )
        raw = call(llm, system, repair, temperature=temperature)
        return schema.model_validate(json.loads(_extract_json(raw)))
