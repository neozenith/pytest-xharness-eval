# Cost and tokens

Every cell reports what it cost in USD, and two token figures that are easy to confuse.
This page explains where each comes from.

## Why the plugin prices runs itself

The CLIs do not agree on cost:

| Harness | Reports a cost? |
| --- | --- |
| `claude` | Yes, as `harness_reported_cost_usd`. Kept for comparison, never used to price |
| `codex` | No; it reports tokens |
| `kiro` | No; it meters credits per request |

So the plugin prices every run itself, from dated price records bundled with it.
The rates applied are the ones in effect on the day the run happened.
A price change is a new record, never an edit, so an old run prices the same today as it did then.

An unknown model is never priced as zero.
It stops the sweep at collection, before anything is spent.

## Two token figures, two questions

| Figure | Answers | Compare it with |
| --- | --- | --- |
| `peak_context_tokens` | How full did the context window get, on the largest call? | The window size |
| `accumulative_billed_tokens` | How many tokens were billed across every call? | The cost |

`accumulative_billed_tokens` grows with every turn, because each call re-sends the cached conversation.
That is why a long run can bill 1.5 million tokens through a 1 million token window.
It is not an overflow.
It is the same prefix, read from the cache again and again, at the cheaper cache-read rate.

## Pricing is per call

Some models charge a higher rate once one prompt passes a threshold.
That threshold belongs to one request.
So the plugin prices each call at the tier its own prompt selects, and never compares a whole run's total with it.

## Where to read more

The derivation, worked through a real session with every provider source cited, is [docs/token-accounting.md](../../../docs/token-accounting.md) in the repository.
