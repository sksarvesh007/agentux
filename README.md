# AgentUX

[![Checks](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml/badge.svg)](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml)

Find where a coding agent struggled with an SDK, what evidence supports the diagnosis and whether the same friction returns after a change.

[Explore a recorded run](https://sksarvesh007.github.io/agentux/#report) · [Benchmark](https://sksarvesh007.github.io/agentux/#results) · [Reproduce the results](benchmarks/) · [Decisions](DECISIONS.md)

## Install

Python 3.10 or newer and Git.

```sh
python -m pip install git+https://github.com/sksarvesh007/agentux.git
agentux-raven --help
```

The distribution is agentux-raven. The separate PyPI distribution named agentux is unrelated.

## Python

```python
from agentux_raven import analyze, compare, matrix, normalize, summarize
from pathlib import Path

raw = Path("session.jsonl").read_text()
messages = normalize(raw)  # local only
print(messages)            # inspect for sensitive content before continuing
```

Only use sessions you can share. Set OPENROUTER_API_KEY in your environment. Analysis sends the normalized transcript and questions to OpenRouter and the model provider. Secret masking is best effort. Code, private data, tool arguments and quotes may survive. Review reports before sharing them too.

```python
report = analyze(messages, questions={"stale_example": "Did an outdated example mislead the agent?"})
print(report["findings"]["friction"])
print(report["flags"])
print(matrix([("Codex", "OAuth", report)]))
```

The only model used by this package is [Raven-1 through OpenRouter Decisions](https://openrouter.ai/langchain/raven-1:free/). Check availability, provider retention and pricing before running. Six initial yes/no questions cover friction, repetition, unsupported claims, abandonment, recovery and verification. Add up to four custom questions phrased as risks. If friction, repetition, abandonment or unsupported success reaches the threshold (default 0.70), a second pass checks documentation, API use, environment, installation, authentication and runtime issues.

Reports include model IDs, usage, probabilities, flags and evidence linked to one-based normalized message numbers. Evidence can be missing or span multiple steps. Treat inferred causes as hypotheses. Use real tests for release decisions. Very long or incomplete traces can yield missed signals.

## CLI

From the repository root, preview the sample, evaluate it and inspect a report in the [local browser viewer](https://sksarvesh007.github.io/agentux/#report). The viewer reads report files in the tab. It never needs your API key.

```sh
agentux-raven preview examples/oauth.json
agentux-raven analyze examples/oauth.json --threshold 0.7 > run.json
agentux-raven summary docs/oauth.report.json run.json
agentux-raven compare docs/oauth.report.json run.json --fail-on friction,api
```

Preview, summary and compare work offline. Compare runs of the same task using identical questions and thresholds. Exit 1 means a selected risk was flagged (newly flagged for compare), 2 means command failure. A skipped follow-up is reported under not_retested. A newly observed flag may come from a newly asked question.

Supported inputs include OpenAI messages arrays, Codex response_item JSONL, Claude Code message records and OpenCode messages with info and parts. Exports vary. Metadata, reasoning and unsupported records are omitted. Check previews for lost context. No automatic session discovery or splitting.

## Evaluation

The recorded [data](docs/benchmark.json) covers 18 scripted trajectories on pinned Click, Jinja and HTTPX checkouts. Raven-1 matched 70 of 72 binary labels. Both misses were withheld tool results. The benchmark tests narrow examples and intentionally inserted errors. It does not establish general accuracy, root cause accuracy or causality. No autonomous worker is included. Use matrix to aggregate your own agent and documentation cohorts and summarize for overall counts.

## Development

```sh
python -m pip install -e . ruff mypy build twine playwright
ruff check .
ruff format --check .
mypy --check-untyped-defs agentux_raven
python -m unittest discover -v
python -m build
twine check dist/*
python -m http.server 8721 --bind 127.0.0.1 -d docs
# In a second shell with Chrome installed
python tests/browser.py http://127.0.0.1:8721/
```

CI runs with no model credentials. The browser tests exercise benchmark filters, responsive widths, report switching and invalid file handling.
