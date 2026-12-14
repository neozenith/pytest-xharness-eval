---
type: Architecture Decision
schemaVersion: 2
title: A workspace sees nothing of the repository that encloses it
group: harness
tags: [harness, evidence]
status: accepted
accepted_on: 2026-12-06
last_changed_on: 2026-12-06
relates_to:
  - target: ADR-0004
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0055
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0084: A workspace sees nothing of the repository that encloses it

## Relates to

- Status note: for issue #20.
- Extends [0004](0004-workspace-is-a-plain-copy.md) (a workspace has no git context) and [0055](0055-treatment-is-an-opt-in-axis-layered-over-the-fixture.md) (each CLI reads the workspace's own instructions file and nothing above it).

## Decision

### The lens

#### Given

A workspace lives under the cache, and a consuming project keeps the cache inside its own repository.
A paid smoke run on 2026-12-06, one Claude and one Codex cell, showed both CLIs reading that repository.

The Claude log carried a git status snapshot of the enclosing repository, with its branch, commits and author.
It also carried the enclosing project's auto-memory index, because Claude Code keys auto memory on the git repository.
The Codex log carried the enclosing repository's `AGENTS.md`, read from the git root down, and its commit, branch and remote URL.
A second run, with those closed, showed Codex listing the developer's own skills from `~/.agents/skills` beside the skill under test.

ADR 0004 says a workspace has no git context, and ADR 0055 says each CLI reads the workspace's instructions and nothing above them.
The flags had been trusted to deliver both, and neither held.

#### We prefer

Closing each path by which a CLI discovers context outside the workspace with its own lever, over trusting the earlier flags to isolate it.

**Git finds no repository above a workspace.**
Every harness runs its CLI with `GIT_CEILING_DIRECTORIES` set to the workspace's parent.
Git still looks in the workspace itself, so a workspace that holds a repository keeps it.

**Claude Code injects no auto memory and no git snapshot.**
A Claude run sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1`.
Neither is a settings level, so `--setting-sources ""` alone leaves both on.

**Codex treats the workspace as the project root.**
A Codex run passes `-c project_root_markers=[]`, so it reads the workspace's `AGENTS.md` alone.

**Codex loads no skill from the host.**
Codex reads `$HOME/.agents/skills` and `/etc/codex/skills` whatever its `CODEX_HOME`, and documents no switch for a whole location.
A Codex run therefore disables each skill found there by the path of its `SKILL.md`, through `-c skills.config`.
The skill under test is copied into the private `CODEX_HOME`, so it stays on even when a host skill shares its name.

The account context Claude Code attaches, the signed-in user's email, has no documented lever.
It stays in a genuine log, and a log committed as a test fixture replaces it with a placeholder.

#### Because

Isolation is a claim about what the agent saw, so prove it from a genuine session log rather than from the flags.
Each CLI discovers its context in its own way, so close each discovery path with a lever that CLI documents.

#### Unless

The CLI documents no lever for that context, as with the signed-in user's email that Claude Code attaches.
It stays in a genuine log, and a log committed as a test fixture replaces it with a placeholder.

## Consequences

### Pros

- An eval scores the skill and the workspace, not the instructions and history of whichever repository runs it.
- A run of the same case in two consuming projects now sees the same context.
- The levers are tested without spending: git's ceiling against a real repository, and each harness's flags and environment as values.

### Cons

- Kiro gains the git ceiling, but its instruction discovery has not been checked against a genuine log.
