"""The Codex harness's spawn side: what it adds to ``codex exec`` (the fold is xharness-analysis's)."""

# Standard Library
import tomllib
from pathlib import Path

# Our Libraries
from pytest_xharness_eval.harness import codex as codex_harness
from pytest_xharness_eval.model.permissions import Permissions, RulesFile


def test_the_workspace_is_the_project_root_so_no_enclosing_agents_md_is_read() -> None:
    """An empty marker list stops Codex walking up to the consuming repository's root (ADR 0084)."""
    flags = codex_harness._ISOLATION
    assert flags[flags.index("-c") + 1] == "project_root_markers=[]"
    assert {"--ignore-user-config", "--skip-git-repo-check"} <= set(flags)


def test_every_host_skill_is_disabled_by_path_and_none_means_no_override(tmp_path: Path) -> None:
    """A developer's own skills must not answer in place of the skill under test (ADR 0084)."""
    user = tmp_path / ".agents" / "skills"
    for name in ("beta", "alpha"):
        (user / name).mkdir(parents=True)
        (user / name / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
    (user / "no-skill-here").mkdir()
    roots = codex_harness.host_skill_roots(tmp_path)
    assert roots[0] == user and roots[1] == Path("/etc/codex/skills")
    flag, value = codex_harness.host_skills_off_argv([user, tmp_path / "absent"])
    assert flag == "-c"
    assert value == (
        f'skills.config=[{{ path = "{(user / "alpha" / "SKILL.md").resolve()}", enabled = false }}, '
        f'{{ path = "{(user / "beta" / "SKILL.md").resolve()}", enabled = false }}]'
    )
    assert tomllib.loads(value.replace("skills.config", "rules", 1))["rules"][0]["enabled"] is False
    assert codex_harness.host_skills_off_argv([tmp_path / "absent"]) == []


def test_auto_review_replaces_the_plain_sandbox_flag() -> None:
    """Each launch names one permission lever; both run in the workspace-write sandbox (ADR 0086)."""
    assert codex_harness.permission_argv(Permissions()) == ["--sandbox", "workspace-write"]
    assert codex_harness.permission_argv(Permissions(approval="auto-review")) == ["--approve-for-me"]


def test_rules_files_are_installed_where_codex_loads_user_rules_and_checked_by_its_own_parser(tmp_path: Path) -> None:
    source = tmp_path / "project" / "playwright.rules"
    source.parent.mkdir()
    source.write_text('prefix_rule(pattern=["npx", "playwright"], decision="allow")\n', encoding="utf-8")
    rules = (RulesFile.of(source),)

    codex_harness.install_rules(rules, tmp_path / "home")
    assert (tmp_path / "home" / "rules" / "playwright.rules").read_bytes() == source.read_bytes()
    assert codex_harness.execpolicy_argv(rules) == [
        "codex",
        "execpolicy",
        "check",
        "--rules",
        str(source),
        "true",
    ]
    # No rules: nothing installed, and nothing spawned to check them.
    codex_harness.install_rules((), tmp_path / "bare")
    assert not (tmp_path / "bare").exists()
    codex_harness.CODEX.check_rules(())
