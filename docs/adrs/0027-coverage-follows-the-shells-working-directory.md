---
type: Architecture Decision
schemaVersion: 2
title: Skill coverage follows the shell's working directory
group: accounting
tags: [accounting, grading]
status: accepted
accepted_on: 2026-08-23
last_changed_on: 2026-08-23
relates_to:
  - relation: extends
    target: ADR-0022
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0023
    note: the record's status line says "refines"
---

# ADR-0027: Skill coverage follows the shell's working directory

## Relates to

- Refines [0022](0022-record-kind-catalogue-and-skill-coverage.md) (its detection rule) and [0023](0023-turn-boundaries-skill-ignore-and-replay.md) (replay re-annotates under the new rule).

## Decision

### The lens

#### Given

0022 detects that a tool call touched a skill file when the call's arguments contain `<skill>/<path>`.
0022's consequences already named the blind spot: a file reached through something the harness resolves itself is a miss.
The first paid run of the second suite (`eval_dual_density`, Claude Opus 5, 2026-08-23) hit that blind spot squarely.

The agent did `cd …/skills/mermaidjs-diagrams && cat SKILL.md`, then `cat resources/diagram_organization.md`, then `bun run scripts/mermaid_complexity.ts …`.
It relied on the one thing Claude Code's `Bash` tool promises and Codex's `exec` does not.
That thing: the shell is persistent, so a `cd` in one call is the working directory of the next.

None of those commands contains the literal `mermaidjs-diagrams/SKILL.md`.
The run was scored `skill 0/18 loaded 0/4 run`.
The grader's "did the agent run the gates it was told are mandatory" check failed, and $1.95 bought a wrong verdict.
Replaying the same log under a detector that follows the shell gives `7/18 loaded 3/4 run`, and re-grading the unchanged workspace passes every check.

The session log holds everything needed to do better.
The harness announces when it moves the shell back (`Shell cwd was reset to <dir>` inside the tool result).
Codex carries an explicit `workdir` on every exec, and the result records the workspace the run started in.

#### We prefer

Skill coverage that follows the shell's working directory from call to call, over matching only the literal `<skill>/<path>` in a call's arguments.

`annotate` models the shell per result.

- The working directory starts at the run's workspace.
- A `cd` segment in a persistent-shell tool call (`Bash`) moves it for the rest of that command and for the calls after it.
- A `Shell cwd was reset to <dir>` in a tool result moves it back.
- A `cd` whose target cannot be known makes it unknown until the next absolute `cd` or reset.
  Examples: `~`, `$VAR`, a bare `cd`.

Codex's exec tools run each call at their own `workdir` and a `cd` there does not persist.

Detection itself is unchanged.
A shell command is split at:

- `&&`
- `||`
- `;`
- `|`
- newlines

The rewrite applies in every segment whose working directory is the skill's root or a directory under it.
There, each relative token that looks like a file is rewritten to `<skill>/<sub>/<token>`.
A token looks like a file when it:

- contains a `.` or a `/`
- does not start with:
  - `/`
  - `-`
  - `$`
  - a redirection
- is not already qualified

The rewritten command is matched by 0022's rule.

- `bun run scripts/gate.ts` after `cd <skill>` becomes `bun run <skill>/scripts/gate.ts` and is a run.
- `cat SKILL.md` becomes `cat <skill>/SKILL.md` and is a load.
- `echo done` stays a word.

The shell state lives inside `annotate`, derived from `result.calls` in order.
So the plugin's live path and replay produce the same coverage from the same log, and nothing is shared between results.

#### Because

Read the log the way the harness executed it, not the way it was typed.
State that the tool keeps between calls is part of every call's meaning.

#### Unless

The harness runs each call at its own `workdir`, as Codex's exec tools do.
A `cd` there does not persist into the next call.

## Consequences

### Pros

- Coverage from a captured log can change when the detector improves; that is what replay is for.
  It is also why a verdict that depends on coverage should be re-graded rather than re-bought.

### Cons

- Replay keeps the verdict a cell was given at the time.
  So a run scored under the old rule still reads `fail` in the history until it is re-run or a regrade step exists.
  The report's raw records beside the coverage table show the difference.
- The model is a heuristic over text:
  - A `cd` inside a subshell or a function is taken as persisting.
  - A heredoc's body is split like a command (its tokens are rewritten but match no file).
  - A token with a `.` in a segment under the skill that happens to name a real skill file is counted.

  Each of those errs toward counting a file.
  That is the cheaper error for a tool whose purpose is to show the decision paths an agent never took.
