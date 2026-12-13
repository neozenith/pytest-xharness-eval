"""``runtime.permissions``: the approval and rules lines, refused while a mistake is still free (ADR 0086)."""

# Standard Library
from pathlib import Path

# Third Party
import pytest

# Our Libraries
from pytest_xharness_eval import harness
from pytest_xharness_eval.model.permissions import Permissions
from pytest_xharness_eval.runtime import permissions


def _rules(root: Path, name: str, text: str = "# none\n") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_both_keys_resolve_to_one_permissions_per_harness_they_name(tmp_path: Path) -> None:
    path = _rules(tmp_path, "evals/playwright.rules")
    found = permissions.parse(["codex: auto-review"], ["codex: evals/playwright.rules"], tmp_path)
    assert list(found) == ["codex"]
    assert found["codex"].approval == "auto-review"
    assert [r.path for r in found["codex"].rules] == [path]
    assert permissions.parse([], [], tmp_path) == {}


def test_a_rules_file_is_recorded_with_its_digest_so_an_edit_shows(tmp_path: Path) -> None:
    """The name alone would call two different policies the same one."""

    def ids() -> list[str]:
        return permissions.parse([], ["codex: a.rules"], tmp_path)["codex"].rule_ids

    _rules(tmp_path, "a.rules", "one")
    before = ids()
    _rules(tmp_path, "a.rules", "two")
    assert before[0].startswith("a.rules@") and before != ids()


@pytest.mark.parametrize(
    ("approval", "rules", "message"),
    [
        (["auto-review"], [], "expected '<harness>: <value>'"),
        (["gemini: auto-review"], [], "unknown harness 'gemini'"),
        (["codex: yolo"], [], "codex takes auto-review, got 'yolo'"),
        (["claude: auto-review"], [], "claude takes no approval mode"),
        (["codex: auto-review", "codex: auto-review"], [], "two approval modes"),
        ([], ["claude: a.rules"], "claude takes no rules files"),
        ([], ["codex: a.txt"], "loads only \\*.rules"),
        ([], ["codex: absent.rules"], "no rules file at"),
        ([], ["codex: a.rules", "codex: sub/a.rules"], "two files named a.rules"),
    ],
)
def test_a_line_a_harness_cannot_honour_is_refused(
    tmp_path: Path, approval: list[str], rules: list[str], message: str
) -> None:
    for name in ("a.rules", "a.txt", "sub/a.rules"):
        _rules(tmp_path, name)
    with pytest.raises(ValueError, match=message):
        permissions.parse(approval, rules, tmp_path)


def test_a_harness_that_takes_no_rules_refuses_them_itself(tmp_path: Path) -> None:
    _rules(tmp_path, "a.rules")
    rules = permissions.parse([], ["codex: a.rules"], tmp_path)["codex"].rules
    with pytest.raises(harness.RunError, match="claude takes no rules files, got a.rules"):
        harness.get("claude").check_rules(rules)
    harness.get("claude").check_rules(Permissions().rules)
