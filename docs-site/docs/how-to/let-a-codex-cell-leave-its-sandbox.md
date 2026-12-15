# Let a Codex cell leave its sandbox

A `codex` cell runs in the `workspace-write` sandbox: no network, and no writes outside its workspace.
Nobody is there to answer an approval request, so Codex rejects every one.
Two ini keys change that ([ADR 0086](../../../docs/adrs/0086-a-project-permits-a-harness-past-its-sandbox-and-its-reviewers-are-free.md)):

```toml
[tool.pytest.ini_options]
xharness_approval = ["codex: auto-review"]
xharness_rules = ["codex: evals/playwright.rules"]
```

```mermaid
flowchart TD
    C["a command the agent runs"] --> R{"matches an<br/>allow rule?"}
    R -->|yes| OUT["runs outside the sandbox,<br/>no review"]
    R -->|no| S{"sandbox<br/>allows it?"}
    S -->|yes| IN["runs in the sandbox"]
    S -->|no| A{"xharness_approval<br/>auto-review?"}
    A -->|yes| REV["Codex's automatic<br/>reviewer decides"]
    A -->|no| REJ["rejected"]
    classDef ask fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef pass fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef risk fill:#fba58729,stroke:#fba587,stroke-width:2px
    classDef stop fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    class C,R,S,A ask
    class IN,REV pass
    class OUT risk
    class REJ stop
```

## Send requests to the automatic reviewer

`codex: auto-review` keeps the sandbox and runs the cell with `--approve-for-me`, so each request goes to Codex's automatic reviewer.
Reviewer models are free: their tokens are recorded beside the run and never costed.

## Preapprove commands by prefix

A rules file preapproves commands by prefix, with no review.
Its path is relative to the project root, and Codex takes only `*.rules` files:

```python
# evals/playwright.rules
prefix_rule(pattern=["npx", "playwright"], decision="allow", match=["npx playwright test"])
```

> **WARNING:** a command that matches an `allow` rule runs outside the sandbox, with your own file and network access.
> Keep each pattern as narrow as the skill needs.

## What stops a sweep

Both stop before any spend, and under `--dry-run` too:

- **A missing rules file stops the session.**
- **A file Codex cannot parse stops collection,** because `codex execpolicy check` reads it first.

## Where it is recorded

Every record names the approval mode, and each rules file with a digest of its contents.
The report's session page shows them.
