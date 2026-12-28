# AgentUX Kit

[![Checks](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml/badge.svg)](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml)

AgentUX Kit reviews Codex and Claude Code sessions. If the agent says a command worked, check the recorded result and see whether it recovered from an earlier failure.

[Copy a prompt for your coding agent](https://sksarvesh007.github.io/agentux/#prompt) · [Agent instructions](https://sksarvesh007.github.io/agentux/llms.txt) · [Try three examples](https://sksarvesh007.github.io/agentux/#demo)

Run an offline audit to count failures and consecutive repeated calls. For a review of the agent’s final answer, use the interactive Raven-1 report with OpenRouter. Neither mode runs your tests.

[Explore a recorded run](https://sksarvesh007.github.io/agentux/#report) · [Benchmark](https://sksarvesh007.github.io/agentux/#results) · [Reproduce the results](benchmarks/) · [Decisions](DECISIONS.md)

## Install

Python 3.10 or newer. [Install from PyPI](https://pypi.org/project/agentux-kit/).

```sh
python -m pip install agentux-kit
cd your-project
agentux-kit
```

AgentUX Kit replaces the earlier model-specific package. Install agentux-kit separately and update imports to agentux_kit. Existing reports remain compatible. The separate PyPI distribution named agentux is unrelated.

## Check a session without a key

```sh
agentux-kit audit
agentux-kit audit session.jsonl --fail-on tool_error,repeated_call
```

Audit reads the newest matching session or an explicit file locally. It counts tool calls, links explicit numeric exits to call steps, and identifies adjacent identical calls within a user turn. It prints tool names and counts without arguments or message text. Missing exit codes remain unknown. Repeated calls can be intentional and tool output can be misleading. Use Raven-1 for contextual review.

## Compare actual outcomes

```python
from agentux_kit import paired

old = {"task-1": {"resolved": True, "cost": 0.17, "api_calls": 3}}
new = {"task-1": {"resolved": False, "cost": 0.12, "api_calls": 2}}
print(paired(old, new)["lost"])
```

Use matching task IDs and costs in the same currency. The offline command `agentux-kit paired old.json new.json --fail-on regression` exits 1 if even one previously solved task is lost. Mismatched task sets are rejected. [Explore 500 published outcome pairs](https://sksarvesh007.github.io/agentux/#paired). AgentUX uses recorded outcomes here. It does not infer task success from text.

## No export needed

Run **agentux-kit** from the directory where you started Codex or Claude Code. Pick a session (Enter chooses the newest), type **p** for the full preview, then **send** to evaluate. Enter at the preview cancels. The picker writes a standalone HTML report and JSON to a private temporary folder and opens the HTML in your browser. Reports contain excerpts. Move them if you need to keep them and delete them when finished. Use --no-open on remote machines.

Discovery reads local JSONL headers under ~/.codex/sessions and ~/.claude/projects, respecting CODEX_HOME and CLAUDE_CONFIG_DIR. It matches the recorded initial working directory exactly. Use agentux-kit sessions --project /path/to/project for local listing. Sessions without metadata in the first 32 lines, archives, subagent folders and database-only histories can be missed. Use explicit exports for OpenCode and other formats. Set OPENROUTER_API_KEY before sending.

## Python

```python
from agentux_kit import analyze, discover, matrix

sessions = discover()
if not sessions:
    raise SystemExit("No matching local sessions")
messages = sessions[0].read()  # local only
print(messages)  # inspect for sensitive content before continuing
```

Only use sessions you can share. Set OPENROUTER_API_KEY in your environment. Analysis sends the normalized transcript and questions to OpenRouter and the model provider. Secret masking is best effort. Code, private data, tool arguments and quotes may survive. Review reports before sharing them too.

```python
report = analyze(
    messages, questions={"stale_example": "Did an outdated example mislead the agent?"}
)
print(report["findings"]["friction"])
print(report["flags"])
print(matrix([("Codex", "OAuth", report)]))
```

The only model used by this package is [Raven-1 through OpenRouter Decisions](https://openrouter.ai/langchain/raven-1:free/). Check availability, provider retention and pricing before running. Six initial yes/no questions cover friction, repetition, unsupported claims, abandonment, recovery and verification. Add up to four custom questions phrased as risks. If friction, repetition, abandonment or unsupported success reaches the threshold (default 0.70), a second pass checks documentation, API use, environment, installation, authentication and runtime issues.

Reports include model IDs, usage, probabilities, flags and evidence linked to one-based normalized message numbers. Evidence can be missing or span multiple steps. Treat inferred causes as hypotheses. Use real tests for release decisions. Very long or incomplete traces can yield missed signals.

## CLI

From the repository root, preview the sample, evaluate it and inspect a report in the [local browser viewer](https://sksarvesh007.github.io/agentux/#report). The viewer reads report files in the tab. It never needs your API key.

```sh
agentux-kit preview examples/oauth.json
agentux-kit analyze examples/oauth.json --threshold 0.7 > run.json
agentux-kit summary docs/oauth.report.json run.json
agentux-kit compare docs/oauth.report.json run.json --fail-on friction,api
```

Preview, summary and compare work offline. Compare runs of the same task using identical questions and thresholds. Exit 1 means a selected risk was flagged (newly flagged for compare), 2 means command failure. A skipped follow-up is reported under not_retested. A newly observed flag may come from a newly asked question.

Supported inputs include OpenAI messages arrays, Codex response_item JSONL, Claude Code message records and OpenCode messages with info and parts. Exports vary. Metadata, reasoning and unsupported records are omitted. Check previews for lost context. Long sessions are not automatically split.

## Evaluation

The recorded [data](docs/benchmark.json) covers 18 scripted trajectories on pinned Click, Jinja and HTTPX checkouts. Raven-1 matched 70 of 72 binary labels. Both misses were withheld tool results. The benchmark tests narrow examples and intentionally inserted errors. It does not establish general accuracy, root cause accuracy or causality. No autonomous worker is included. Use matrix to aggregate your own agent and documentation cohorts and summarize for overall counts.

[Compare four review policies](https://sksarvesh007.github.io/agentux/#impact) on those same 18 runs. AgentUX caught six unsupported claims with no extra holds, tying a rule built for the exact log format. A [separate, incomplete SQL pilot](https://sksarvesh007.github.io/agentux/#pilot) saw no accuracy gain on the six completed second attempts.

## Development

```sh
python -m pip install -e . ruff mypy build twine playwright
ruff check .
ruff format --check .
mypy --check-untyped-defs agentux_kit
python -m unittest discover -v
python -m build
twine check dist/*
python -m http.server 8721 --bind 127.0.0.1 -d docs
# In a second shell with Chrome installed
python tests/browser.py http://127.0.0.1:8721/
```

CI runs with no model credentials. The browser tests exercise benchmark filters, responsive widths, report switching and invalid file handling.
