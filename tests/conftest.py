import pytest


@pytest.fixture(autouse=True)
def scratch_state(tmp_path, monkeypatch):
    """Every test gets its own memory file and runs dir - never the real ones."""
    monkeypatch.setenv("LF_MEMORY_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setenv("LF_RUNS_DIR", str(tmp_path / "runs"))
    from lessonforge import llm

    llm.STATS.calls = 0
    llm.STATS.by_role.clear()
    yield
