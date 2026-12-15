from lessonforge.graph import Agents, run
from lessonforge.memory import Memory
from lessonforge.mock import MockLLM
from lessonforge.models import CheckResult
from lessonforge.runlog import write_run


def fail(cid):
    return CheckResult(id=cid, name=cid, dimension="d", kind="deterministic", passed=False,
                       reason="too long", evidence=["a long sentence"])


def test_memory_round_trips_through_disk():
    mem = Memory()
    mem.add_guideline("Keep sentences short.", "R1", "reflection")
    mem.save()
    assert Memory.load().guidelines[0].text == "Keep sentences short."


def test_learns_only_after_repeated_first_attempt_failures():
    mem = Memory()
    mem.record_evaluation([fail("R1")], attempt=1)
    assert mem.checks_needing_a_lesson({"R1"}) == []
    mem.record_evaluation([fail("R1")], attempt=1)
    assert mem.checks_needing_a_lesson({"R1"}) == ["R1"]
    mem.add_guideline("Split long sentences.", "R1", "reflection")
    assert mem.checks_needing_a_lesson({"R1"}) == []  # a guideline is already working on it


def test_a_guideline_that_does_not_help_is_retired_and_relearned():
    mem = Memory()
    g = mem.add_guideline("Be clear.", "R1", "reflection")
    for _ in range(3):
        mem.record_evaluation([fail("R1")], attempt=1)
        mem.score_guidelines({"R1"})
    assert not g.active and "helped 0/3" in g.retired_reason
    assert mem.checks_needing_a_lesson({"R1"}) == ["R1"]


def test_duplicate_guidelines_are_not_added():
    mem = Memory()
    assert mem.add_guideline("Short sentences.", "R1", "reflection")
    assert mem.add_guideline("short sentences.", "R1", "reflection") is None


def test_repeated_runs_teach_the_writer_and_the_rule_reaches_the_prompt():
    """Self-evolution end to end: two runs fail A1/G1 first-time -> the reflector writes a rule
    -> the third run's generator prompt carries it."""
    prompts_seen: list[str] = []

    class Spy(MockLLM):
        def complete(self, system, user, *, json_mode, temperature):
            if system.startswith("ROLE: generator"):
                prompts_seen.append(system)
            return super().complete(system, user, json_mode=json_mode, temperature=temperature)

    for _ in range(2):
        write_run(run("rag", Agents(Spy(), MockLLM())))
    mem = Memory.load()
    assert mem.active_guidelines(), "two repeated first-attempt failures should teach a rule"
    rule = mem.active_guidelines()[0].text
    prompts_seen.clear()
    write_run(run("rag", Agents(Spy(), MockLLM())))
    assert rule in prompts_seen[0]
    assert len(Memory.load().runs) == 3
