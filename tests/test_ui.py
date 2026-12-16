"""The web UI drives the real graph end to end (offline mock) and writes the same run folder."""

import os
from pathlib import Path

from streamlit.testing.v1 import AppTest

UI = str(Path(__file__).resolve().parent.parent / "lessonforge" / "ui.py")


def test_ui_runs_the_loop_and_shows_the_rejection_then_the_lesson(tmp_path, monkeypatch):
    monkeypatch.setenv("LF_PROVIDER", "mock")
    monkeypatch.setenv("LF_MOCK_MEMORY_PATH", str(tmp_path / "mock-memory.json"))
    at = AppTest.from_file(UI, default_timeout=60).run()
    assert not at.exception
    at.button(key="generate").click().run()
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "Attempt 1" in page and "Rejected" in page  # the flawed first draft is caught
    assert "Shipped on attempt 2" in page              # ...and the retry ships
    assert "A1 FAIL → PASS" in page                    # the measured effect of the retry
    assert list(Path(os.environ["LF_RUNS_DIR"]).glob("*/lesson.md"))  # same files as the CLI
    assert (tmp_path / "mock-memory.json").exists()  # the demo never touched the real memory

    # Break it: plant run-on sentences in the lesson that just shipped; the evaluator catches it
    at.selectbox(key="break-kind").set_value("long").run()
    at.button(key="break-run").click().run()
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "Caught by R1" in page
