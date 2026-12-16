"""The web UI drives the real graph end to end (offline mock) and writes the same run folder."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

UI = str(Path(__file__).resolve().parent.parent / "lessonforge" / "ui.py")


def test_ui_runs_the_loop_and_shows_the_rejection_then_the_lesson(tmp_path, monkeypatch):
    monkeypatch.setenv("LF_PROVIDER", "mock")
    monkeypatch.setenv("LF_MOCK_MEMORY_PATH", str(tmp_path / "mock-memory.json"))
    at = AppTest.from_file(UI, default_timeout=60).run()
    assert not at.exception
    at.sidebar.button[0].click().run()
    assert not at.exception
    errors = " ".join(e.value for e in at.error)
    successes = " ".join(s.value for s in at.success)
    assert "Attempt 1: REJECTED" in errors
    assert "Attempt 2: PASSED" in successes
    import os
    assert list(Path(os.environ["LF_RUNS_DIR"]).glob("*/lesson.md"))  # same artifacts as the CLI
    assert (tmp_path / "mock-memory.json").exists()  # the demo never touched the real memory
