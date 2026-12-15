import pytest

from lessonforge.llm import make_llm


def test_every_cli_provider_is_constructible(monkeypatch):
    """The CLI passes role=; a provider the factory cannot build is a broken command."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    for provider, model in [("mock", None), ("openai", None), ("gemini", None),
                            ("anthropic", "some-model")]:
        for role in ("writer", "judge"):
            assert make_llm(provider, model, role=role).name


def test_anthropic_refuses_without_a_model_id(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    with pytest.raises(ValueError, match="LF_GEN_MODEL"):
        make_llm("anthropic", None)


def test_judges_default_to_low_effort_and_the_writer_to_medium(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    assert make_llm("anthropic", "m", role="judge")._effort == "low"
    assert make_llm("anthropic", "m", role="writer")._effort == "medium"
