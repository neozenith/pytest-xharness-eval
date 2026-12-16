from pytest_xharness_eval import CaseOutput, evalcase
from pytest_xharness_eval.verify import check_files_written, check_rollout


@evalcase(task="for this release", skill="release-notes", fixture="three-changes")
def eval_every_change_is_noted(output: CaseOutput) -> None:
    check_rollout(output)
    check_files_written(output, "RELEASE_NOTES.md")
    notes = output.read("RELEASE_NOTES.md").lower()
    for word in ("export", "dark mode", "search"):
        assert word in notes, f"RELEASE_NOTES.md never mentions {word!r}"
