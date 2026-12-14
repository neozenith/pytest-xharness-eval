---
type: Architecture Decision
schemaVersion: 2
title: A run killed at the timeout keeps its evidence, fails if it was still working, and errors if it had stalled
group: grading
tags: [grading, harness]
status: accepted
accepted_on: 2026-10-08
last_changed_on: 2026-10-08
relates_to:
  - relation: extends
    target: ADR-0063
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0049
    note: the record's status line says "extends"
---

# ADR-0064: A run killed at the timeout keeps its evidence, fails if it was still working, and errors if it had stalled

## Relates to

- Refines [0063](0063-a-run-that-never-reached-the-model-is-an-error.md) (a run that never reached the model is an error) with the other way a run ends without finishing.
- Extends [0049](0049-effort-is-the-third-matrix-axis.md) (effort is the third matrix axis), whose top rungs are the runs most likely to meet the limit.

## Decision

### The lens

#### Given

Each CLI runs under a wall-clock limit, `xharness_timeout_s`.
At the limit, `subprocess.run` killed the CLI and raised `TimeoutExpired` straight out of the cell.
No result was folded, no record was written, and the report showed nothing.
Yet the run had been billed, and the session log it had written up to the kill was on disk.

The first effort sweep timed out twice, both Sonnet 5.5 at `max` on the heaviest case.
Given a 60-minute limit, the same two cells finished in about 25 to 29 minutes, one passing and one failing.
They had been working the whole time, and only the budget was too small.

A run can also stop making progress: blocked on a skill script, a prompt, the network or the harness itself.
That is not a judgement about the skill.

#### We prefer

Keeping a timed-out run's evidence and grading it by whether it was still working, over letting `TimeoutExpired` drop a billed run.

**A kill at the limit is not an exception.** `spawn` returns exit code 124, as GNU `timeout` does, with whatever the CLI printed.
Each harness then folds the session log it wrote, as for any run.
Claude prints its result envelope only at the end, so a killed run gets an envelope carrying only its minted session id.

**The run is priced and captured.** Its evidence is written like any other, so the money it spent appears on the report.

**`RunResult` records the kill.** `timed_out_after_s` is the limit it met.
`idle_before_timeout_s` is how long its session logs, subagent transcripts included, had been silent at that moment.
A replay carries both forward, because neither is in the log.

**Active within five minutes of the limit is a fail.** The agent was working and ran out of time.
That is a failure to complete in a timely manner, and a longer `xharness_timeout_s` might turn it into a pass.

**Silent for five minutes or more is an error.** Something stalled, so the run is not a clean run of the skill to call failed, and it warrants investigation.
A killed run with no session log at all is an error on the same ground.

**The timeout is decided before the grader runs.** A run that ran out of time is never graded on the partial work it left behind.

#### Because

Running out of time and getting stuck look the same from outside the process, and mean opposite things.
Ask the log when it last moved before you decide which one you are looking at.

#### Unless

Long silences inside a working run, such as a single slow tool call, prove common. The five-minute line then reads work as a stall, and `STALLED_AFTER_S` is raised.

## Consequences

### Pros

- Every killed run now appears on the report with a verdict, a reason and its cost.
- A timed-out run that a longer limit would rescue is told apart from one that would never finish.
- `result.json` gains `timed_out_after_s` and `idle_before_timeout_s`.
  The characterization goldens gain both, null.

### Cons

- The five-minute line is a constant, `STALLED_AFTER_S` in `plugin/cell.py`.
  Long silences inside a working run, such as a single slow tool call, read as a stall.
  Raising the constant is the remedy if that proves common.
