# Cost and tokens

Every cell reports its cost in USD and two token figures that are easy to confuse.
A `kiro` cell's USD comes from the credits it metered, and both its token figures read 0.

## Why the plugin prices runs itself

The CLIs do not agree on cost:

| Harness | Reports a cost? |
| --- | --- |
| `claude` | Yes, as `harness_reported_cost_usd`. Kept for comparison, never used to price |
| `codex` | No; it reports tokens |
| `kiro` | No; it meters credits, per request where its log splits them (seen on 3.10.2), else per prompt turn |

Claude's figure covers one CLI only, uses the CLI's rates of the moment, and a replay cannot reproduce it.
So the plugin prices every run itself, and never as zero:

```mermaid
flowchart LR
    M["the cell's model"]:::input --> Q{"a price row in the<br/>bundled records or<br/>xharness_prices lines?"}:::step
    Q -->|"yes"| P["priced at the rates<br/>in effect on the run's day"]:::good
    Q -->|"no"| F{"LiteLLM's feed has<br/>its exact id?"}:::step
    F -->|"yes: written to<br/>cache/pricing/"| P
    F -->|"no"| S["the sweep stops at<br/>collection, unspent"]:::stop
    classDef input fill:#58d1e529,stroke:#58d1e5,stroke-width:2px
    classDef step fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef good fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef stop fill:#f2a0cb29,stroke:#f2a0cb,stroke-width:2px
```

A price change is a new record, never an edit, so an old run prices the same today as it did then.
Each subagent is priced at its own model's rate, not its parent's.

## Two token figures, two questions

| Figure | Answers | Compare it with |
| --- | --- | --- |
| `peak_context_tokens` | How full did the context window get, on the primary thread's largest call? | The window size |
| `accumulative_billed_tokens` | How many tokens were billed across every call? | The cost |

Each call re-sends the conversation, so the second figure grows with every turn:

```mermaid
flowchart LR
    C1["call 1<br/>prompt"]:::turn --> C2["call 2<br/>prompt + turn 1"]:::turn --> C3["call 3<br/>prompt + turns 1-2"]:::turn
    C3 -->|"the largest one call"| PK["peak_context_tokens"]:::peak
    C1 & C2 & C3 -->|"the sum of every call"| AB["accumulative_billed_tokens"]:::sum
    classDef turn fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef peak fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef sum fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
```

That is why a long run can bill 1.5 million tokens through a 1 million token window.
It is not an overflow: the same prefix is read from the cache again and again, at the cheaper cache-read rate.

## Pricing is per call

Some models charge a higher rate once one prompt passes a threshold.
That threshold belongs to one request.
So each call is priced at the tier its own prompt selects, never by comparing a whole run's total with it.

## Where to read more

The derivation, worked through a real session with every provider source cited, is [docs/token-accounting.md](../../../docs/token-accounting.md) in the repository.
