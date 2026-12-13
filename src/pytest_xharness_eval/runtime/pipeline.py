"""The one sequence that turns a folded session log into a stored, graded record.

A live cell and a replay reach this module by different routes -- one has just spawned a
CLI, the other is re-reading a capture -- but from the moment a :class:`RunResult` exists
they must do exactly the same things to it, in the same order: price it, annotate which
of the skill's files it touched, name the case that produced it, write its evidence, and
append its metrics. Those steps used to be written out twice, in ``plugin.py`` and in
``replay.py``, and nothing failed when they drifted: a replay would quietly produce a
record a live run never would (ADR 0034).

Everything here is free. The paid part -- invoking the CLI -- belongs to the harness.
"""

from __future__ import annotations

# Standard Library
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

# Our Libraries
from pytest_xharness_eval import harness
from pytest_xharness_eval.emit.metrics import CellMetrics
from pytest_xharness_eval.emit.unfolded import UnfoldedRecord
from pytest_xharness_eval.model.layout import SUBAGENTS_DIR
from xharness_analysis.derive import pricing, skillcov, toolcost

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Sequence
    from datetime import date

    # Our Libraries
    from pytest_xharness_eval.emit.metrics import Outcome
    from pytest_xharness_eval.harness.base import UnfoldedRun
    from pytest_xharness_eval.model.layout import CacheLayout, SessionDir
    from xharness_analysis.catalogue import ModelSpec
    from xharness_analysis.derive.skillcov import SkillFile
    from xharness_analysis.runresult import CaseRef, RunResult


def derive(
    result: RunResult,
    *,
    table: pricing.PriceTable,
    run_date: date | None,
    skill_files: list[SkillFile],
    case: CaseRef | None,
    effort: str | None = None,
    treatment: str | None = None,
    approval: str | None = None,
    rules: Sequence[str] = (),
    spec: ModelSpec | None = None,
    uncased_skill: str | None = None,
) -> RunResult:
    """Price the run, annotate skill coverage, name its case, effort, treatment and model kind -- in that order.

    ``run_date`` is the day the run was stamped on, and chooses the price record in effect
    then; both paths read it off the same ``{run}`` coordinate, so a replay prices a
    capture exactly as its live run did (ADR 0050).

    Coverage is annotated after pricing and before the case is attached only because that
    is the order the live path has always used; what matters is that both paths use one
    order, so a replay reproduces a live record exactly.

    ``effort`` is attached here rather than folded by a harness because no session log
    records the rung the CLI was *asked* for (ADR 0049). A live cell passes what its matrix
    entry resolved to; a replay passes what the stored result carried, which is the same
    value written by the live run -- so the two paths still agree field for field.
    ``treatment`` is attached the same way and for the same reason (ADR 0055), and so are
    ``approval`` and ``rules``, what the harness was permitted (ADR 0086).

    ``spec`` is the model's catalogue entry, and its line, frozen tier and release date
    are copied onto the record so the archived run stands alone (ADR 0057).

    The skill coverage is annotated against is the case's own ``skill_under_test``, so a
    scenario case annotates none (ADR 0074). ``uncased_skill`` is read only when there is no
    case, or a case naming no subject: a replay of a capture whose case can be neither carried forward nor
    recovered from its suite, annotated against its session's skill coordinate as before.
    """
    skill = case.skill_under_test if case is not None and case.subject else uncased_skill
    pricing.price(result, table, run_date)
    # A scenario case has no skill under test, so neither coverage nor a skill's use (ADR 0074).
    result.skill_coverage = skillcov.annotate(skill, skill_files, result) if skill else None
    result.case = case
    result.effort = effort
    result.treatment = treatment
    result.approval = approval
    result.rules = list(rules)
    result.line = spec.line if spec else None
    result.family_tier = spec.family_tier if spec else None
    result.released = spec.released.isoformat() if spec else None
    # Last, because a skill's use reads the costs and the case: the run's own invocation of the
    # skill is its first trigger (ADR 0073).
    result.tool_costs = toolcost.run_tool_costs(result, table, run_date)
    if not skill:
        result.skill_use = None
        return result
    invoked = (
        case is not None
        and case.subject == skill
        and result.calls
        and case.prompt == harness.get(result.harness).invoke(skill=skill, task=case.task)
    )
    result.skill_use = toolcost.SkillUse.of(
        skill,
        skillcov.accesses(skill, skill_files, result),
        result.tool_costs,
        prompt_at=result.calls[0].at if invoked else None,
    )
    return result


def capture_subagents(result: RunResult, session: SessionDir) -> None:
    """Copy every spawned thread's transcript into ``<session dir>/subagents/``, and point its ``log`` there.

    Each subagent's, with its Claude ``.meta.json`` sidecar, and each automatic reviewer's
    beside them (ADR 0086). The evidence then survives the private ``CODEX_HOME`` teardown,
    and a replay re-derives the same ledgers from the session directory alone.
    """
    if not result.subagents and not result.reviewers:
        return
    directory = session.subagents
    directory.mkdir(parents=True, exist_ok=True)
    for sub in result.subagents:
        # Every subagent was folded from its transcript (ADR 0072), so one that has gone is a
        # lost piece of evidence, and the capture stops rather than writing a result without it.
        source = Path(sub.log)
        (directory / source.name).write_bytes(source.read_bytes())
        sidecar = source.with_name(f"{source.stem}.meta.json")
        if sidecar.is_file():
            (directory / sidecar.name).write_bytes(sidecar.read_bytes())
        sub.log = f"{SUBAGENTS_DIR}/{source.name}"
    captured = []
    for reviewer in result.reviewers:
        source = Path(reviewer.log)
        (directory / source.name).write_bytes(source.read_bytes())
        captured.append(replace(reviewer, log=f"{SUBAGENTS_DIR}/{source.name}"))
    result.reviewers = captured


def capture(result: RunResult, session: SessionDir) -> SessionDir:
    """Write one session's evidence: the log, any subagent transcripts, and the result.

    One directory per session and no shared file: the convention that makes parallel
    workers conflict-free (ADR 0032). Never inside ``fixtures/`` -- a fixture is copied
    into every workspace, so anything there would leak into the next agent's cwd.
    """
    session.mkdir()
    session.log.write_bytes(Path(result.session_log).read_bytes())
    capture_subagents(result, session)
    result.write(session.result)
    return session


def quarantine(
    err: UnfoldedRun,
    session: SessionDir,
    *,
    case: CaseRef,
    effort: str | None,
    treatment: str | None,
    approval: str | None = None,
    rules: Sequence[str] = (),
) -> SessionDir:
    """Keep a billed run whose logs would not fold: the log, every transcript, and why (ADR 0072).

    The ``unfolded.json`` written in place of ``result.json`` leaves the directory a partial
    capture, so the report skips it, and carries what a replay needs to retry the fold.
    """
    evidence = err.evidence
    session.mkdir()
    session.log.write_bytes(evidence.log.read_bytes())
    if evidence.transcripts:
        session.subagents.mkdir(parents=True, exist_ok=True)
        for source in evidence.transcripts:
            (session.subagents / source.name).write_bytes(source.read_bytes())
    UnfoldedRecord.of(
        evidence, str(err), case=case, effort=effort, treatment=treatment, approval=approval, rules=rules
    ).write(session.unfolded)
    return session


def record_metrics(result: RunResult, session: SessionDir, *, outcome: Outcome, cache: CacheLayout) -> CellMetrics:
    """Build this cell's metrics record and write it beside its evidence (ADR 0018).

    ``cache`` is a declared field of the record, not a key written onto it afterwards
    (ADR 0037): the controller reads it to know which cache root to run the combine step
    against (ADR 0032).
    """
    metrics = CellMetrics.of(result, outcome=outcome, cache=cache)
    metrics.write(session.history)
    return metrics
