# How-to guides

Each guide solves one task, in order.
You will want a repository that already runs [the tutorial](../tutorial/index.md).
The [explanation](../explanation/index.md) pages say why it works that way.

Each guide changes one part of a sweep:

```mermaid
flowchart LR
    eval["<b>what you author</b><br/>a case, a fixture,<br/>a treatment, a golden"]:::author
    sweep["<b>what runs</b><br/>the matrix, its prices,<br/>its sandbox"]:::cell
    after["<b>after the sweep</b><br/>a replay, an analyzer"]:::out
    eval --> sweep --> after
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef cell fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    classDef out fill:#adca7b29,stroke:#adca7b,stroke-width:2px
```

| Guide | Use it when you want to |
| --- | --- |
| [Write a case](write-a-case.md) | Grade a skill with the shared checks |
| [Add a fixture](add-a-fixture.md) | Give the agent a workspace, committed or generated |
| [Add a treatment](add-a-treatment.md) | Test whether a change to the agent's standing instructions helps |
| [Compare against a golden](compare-against-a-golden.md) | Grade against a known-good answer, part by part |
| [Narrow the matrix](narrow-the-matrix.md) | Control what one sweep runs, and so what it spends |
| [Price a model](price-a-model.md) | Run a model the bundled prices do not cover |
| [Let a Codex cell leave its sandbox](let-a-codex-cell-leave-its-sandbox.md) | Give a `codex` cell network or file access its sandbox denies |
| [Replay a cache](replay-a-cache.md) | Rebuild results after a plugin upgrade, for free |
| [Hill-climb with an analyzer](hill-climb-with-an-analyzer.md) | Ask a question across every sample, such as whether a change regressed |
| [Analyse sessions without evals](analyse-sessions-without-evals.md) | Fold and price any session log, with no pytest |
