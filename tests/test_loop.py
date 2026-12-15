import json

import pytest

from lessonforge.graph import Agents, run
from lessonforge.mock import MockLLM, _bad_draft
from lessonforge.runlog import write_run


def test_rejects_then_ships_on_the_retry_and_logs_why():
    state = run("Introduction to RAG", Agents(MockLLM(), MockLLM()))
    assert state["status"] == "shipped"
    assert [ev.passed for ev in state["evaluations"]] == [False, True]
    first_fails = {r.id for r in state["evaluations"][0].failures}
    assert {"A1", "G1"} <= first_fails
    out = write_run(state)
    log = (out / "rejection_log.md").read_text(encoding="utf-8")
    assert "A1 FAIL -> PASS" in log and "What changed on this retry" in log
    assert (out / "lesson.md").exists()


class AlwaysBad(MockLLM):
    """A writer that never improves: the loop must still terminate and must not ship."""

    def complete(self, system, user, *, json_mode, temperature):
        if system.startswith("ROLE: generator"):
            return json.dumps({"lesson": _bad_draft(), "change_log": ["tried"]})
        return super().complete(system, user, json_mode=json_mode, temperature=temperature)


@pytest.mark.parametrize("max_attempts", [1, 2, 3])
def test_loop_always_terminates_and_never_ships_a_failing_lesson(max_attempts):
    state = run("rag", Agents(AlwaysBad(), MockLLM()), max_attempts=max_attempts)
    assert state["status"] == "needs_human_review"
    assert len(state["evaluations"]) == max_attempts
    out = write_run(state)
    assert (out / "best_draft_NEEDS_REVIEW.md").exists() and not (out / "lesson.md").exists()


def test_more_than_two_retries_is_refused():
    with pytest.raises(ValueError):
        run("rag", Agents(MockLLM(), MockLLM()), max_attempts=4)


def test_unknown_topic_refuses_instead_of_writing_ungrounded():
    with pytest.raises(LookupError):
        run("Quantum chromodynamics", Agents(MockLLM(), MockLLM()))


def test_judge_notes_from_memory_reach_the_judge_prompt():
    from lessonforge.memory import Memory

    seen: list[str] = []

    class Spy(MockLLM):
        def complete(self, system, user, *, json_mode, temperature):
            seen.append(system)
            return super().complete(system, user, json_mode=json_mode, temperature=temperature)

    mem = Memory()
    mem.add_judge_note("B1", "Fail the word 'leverage'.", "human")
    run("rag", Agents(MockLLM(), Spy()), memory=mem)
    assert any("ROLE: judge:B1" in s and "leverage" in s for s in seen)
