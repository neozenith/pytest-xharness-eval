# xharness-analysis

Fold, price and analyse Claude Code, Codex and Kiro session logs, using only the Python standard library.

It works on sessions an eval captured, and equally on sessions the CLIs left on any machine.
It is part of [pytest-xharness-eval](https://github.com/neozenith/pytest-xharness-eval), whose wheel bundles it. The two share one version, and this package is not published to PyPI on its own (ADR 0087).

## Use it

Inside this repository:

```sh
uv run xharness-analysis find                      # every session on this machine
uv run xharness-analysis find --harness codex --latest 5
uv run xharness-analysis analyse --latest 1 --pretty
uv run xharness-analysis analyse ~/.claude/projects/<slug>/<session>.jsonl
uv run xharness-analysis analyse .xharness_eval_cache --detector cost.estimate
uv run xharness-analysis detectors
```

On another machine, run `uvx --from pytest-xharness-eval xharness-analysis ...` instead.

A path may be any of these:

- a captured session directory;
- a cache root;
- a single native log;
- a CLI home directory, either the local one (`~/.claude`, `~/.codex`, `~/.kiro`) or a copy from another computer.

With no path, each CLI's own home is searched. `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and `KIRO_HOME` override where those homes are.

`analyse` writes one JSON document to stdout with an entry per session.
Each entry gives where the session came from and the run-record fields its source cannot state.
A native Claude log, for example, has no exit code or reported cost.
Each entry also lists the facts every detector read from the session.
A session whose log will not fold is reported in its entry, and the exit status is 1.

## Detectors (experimental)

A detector is one deterministic question asked of one folded session.
Each fact it returns names the log lines it was read from:

```python
from xharness_analysis.detect import Fact, detector


@detector("tools.bash_share", needs=("tools.calls",))
def bash_share(session, prior):
    """What share of tool calls ran a shell."""
    calls = {f.key: f.value for f in prior["tools.calls"]}
    total = sum(calls.values())
    shell = sum(n for name, n in calls.items() if name in session.dialect.shell_tools)
    yield Fact("", "share", shell / total if total else None, "ratio")
```

A detector that cannot answer raises `Unmeasurable` with its reason.
Its fact is then reported unavailable rather than dropped.
The shipped detectors live in `xharness_analysis/detect/builtin.py`, and `xharness-analysis detectors` lists them.

## Layout

| Module | What it is |
|---|---|
| `runresult.py`, `clock.py`, `catalogue.py` | the run record, intervals (ADR 0080), and the model catalogue's nouns |
| `dialect/` | one dialect per CLI: its fold, record kinds, shell vocabulary and native session discovery |
| `derive/` | dated pricing, the model catalogue reader, the LiteLLM feed, tool cost, skill coverage |
| `capture.py`, `sources.py` | what a captured session holds, and resolving any path into sessions |
| `detect/` | the detector engine and the shipped detectors |
| `cli.py` | the `xharness-analysis` command |
