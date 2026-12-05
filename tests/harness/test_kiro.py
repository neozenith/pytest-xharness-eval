"""The Kiro harness's spawn side: how a skill is invoked and an effort asked for (the fold is xharness-analysis's)."""

# Our Libraries
from pytest_xharness_eval import harness as harnesses

KIRO = harnesses.get("kiro")


def test_a_skill_is_invoked_as_its_slash_command_and_effort_is_a_flag() -> None:
    assert KIRO.prompt(skill="file-summary", task="summarise README.md") == "/file-summary summarise README.md"
    assert KIRO.prompt(skill=None, task="summarise README.md") == "summarise README.md"
    assert (KIRO.effort_args("xhigh"), KIRO.effort_args(None)) == (["--effort", "xhigh"], [])
    assert [KIRO.resolve_effort(a) for a in ("min", "mid", "max")] == ["low", "high", "max"]
