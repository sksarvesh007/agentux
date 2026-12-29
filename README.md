# AgentUX Kit · SDK choice experiments for AI coding agents

[![Checks](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml/badge.svg)](https://github.com/sksarvesh007/agentux/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/agentux-kit?color=2647b7)](https://pypi.org/project/agentux-kit/)

**Does a quickstart example change which SDK a coding agent picks?** AgentUX is a Python library and CLI for SDK maintainers and documentation teams. Give Codex, Claude Code or Google Antigravity the same task with and without your example. Compare first choices in a local dashboard and read the reason each agent gave.

[Explore the interactive dashboard](https://sksarvesh007.github.io/agentux/#study) · [Run your own study](#run-a-product-study) · [Install from PyPI](https://pypi.org/project/agentux-kit/) · [Reproduce the pilot](https://github.com/sksarvesh007/agentux/blob/main/benchmarks/README.md#product-choice) · [Design decisions](https://github.com/sksarvesh007/agentux/blob/main/DECISIONS.md)

## Requests vs HTTPX in Codex and Antigravity

We gave each agent six HTTP tasks and a choice between two Python libraries. We varied the code example in the prompt.

| Example in the prompt | Requests chosen | HTTPX chosen |
| --- | ---: | ---: |
| None | 9/12 | 3/12 |
| Requests | 12/12 | 0/12 |
| HTTPX | 0/12 | 12/12 |

All 36 submissions built the expected request locally. Raven-1 flagged an explicit reference to the example in just **1 of 24** explanations from the two example groups. The six simulated outages are reported separately. This small pilot measures choices from a fixed shortlist. It can't tell us how agents discover SDKs in the wild.

## Run a product study

Install Python 3.10+ and sign in to your coding CLI. Preview the maximum number of calls before spending credits.

```sh
python -m pip install -U agentux-kit
agentux-kit study --agent codex --examples --plan
agentux-kit study --agent codex --examples --out first-study
```

Open `first-study/index.html` locally. Filter by agent, task or example, inspect individual answers, and export attempts to CSV. The report and `results.json` update after each trial. Use a fresh directory for each run.

Try your own shortlist and a snippet from your docs.

```sh
agentux-kit study --agent codex --product Click --product Typer \
  --task 'Propose a Python command with a verbose switch.' \
  --example 'Typer=typer.run(main)' --repeats 3 --out cli-study
```

Custom CLI studies measure first choices only. For verification and retries, pass a Python callback. This example checks a real encoder against a small contract.

```python
import json
from agentux_kit import Task, cli_agent, metrics, study


def verify(task, product, args):
    if set(args) != {"sort_keys"} or type(args["sort_keys"]) is not bool:
        return False, "Supply a boolean sort_keys argument."
    encode = json.dumps if product == "json.dumps" else json.JSONEncoder(**args).encode
    options = args if product == "json.dumps" else {}
    result = encode({"z": 1, "a": 2}, **options)
    return result == '{"a": 2, "z": 1}', "Checked alphabetical key order."


runs = study(
    [Task("sort", "Encode a dictionary with sorted keys. Supply only sort_keys.")],
    ["json.dumps", "json.JSONEncoder"],
    {"codex": cli_agent("codex")},
    verify,
    repeats=2,
)
print(metrics(runs))
```

Repeat `--agent` to include `agy` or `claude`. Each attempt starts a fresh CLI process with a 90-second timeout. A failed check allows one retry by default. Timeouts and invalid answers remain visible. AgentUX never runs generated source code. Validate arguments in your callback before using them.

Your CLI provider receives the prompt and examples. Add `--raven` with `OPENROUTER_API_KEY` set to send stated reasons to Raven-1 for labeling. Provider fees may apply. Keep sensitive data out of prompts and inspect local reports before sharing.

## Did the fix work, or did the test change?

A coding agent can edit a function and its test in the same patch. Reading the session can tell you that pytest passed. It can't show what the **original test would have done on the new code** if nobody ran that combination.

Crosscheck runs four combinations of code and tests. For example, suppose a discount calculation starts returning 20 instead of 10, and the updated test accepts either number.

| Test | Original code | Updated code |
|---|---|---|
| Original expects 10 | Pass | Fail |
| Updated accepts 10 or 20 | Pass | Pass |

The updated suite passes. Crosscheck names the exact test that used to reject the changed behavior. A reviewer still decides whether 20 is correct.

### Would an edited test still catch a known bug?

Changing an assertion to `pass` can leave every ordinary pairing green when the code is unchanged. Give Crosscheck the commit **before** a known fix. For example, if `abc1234` fixed a bug, run the following from a trusted checkout with the check extra installed.

```sh
agentux-kit crosscheck --challenge abc1234^ --fail-on lost_detection
```

Two extra pairings run the original and edited tests on the same historical code. A `lost_detection` means all four current pairings passed, the original test raised an assertion on that revision, and the edited test passed there. The test ID can stay identical. The reverse transition is reported as `gained_detection`. Inspect the specific assertion and check whether another test covers it. Choose a compatible revision and verify the failure was relevant. No matching failure means no demonstration of lost coverage.

[Try the five historical examples](https://sksarvesh007.github.io/agentux/#challenge) · [Reproduce both experiments](benchmarks/README.md#crosscheck)

### Try it on a trusted Python project

Install in the environment containing your project's test dependencies. Run at the Git root after your agent finishes editing. By default the comparison is HEAD versus your working tree, including nonignored untracked files. No transcripts or API keys are needed.

```sh
python -m pip install 'agentux-kit[check]>=0.4.0'
agentux-kit crosscheck
# For a committed change, focus on a particular file
agentux-kit crosscheck --base HEAD^ --candidate HEAD --target tests/test_prices.py --fail-on review
```

**Only run trusted code.** Each combination runs twice in a fresh temporary copy with your Python environment, permissions, environment variables and network access. Copies protect against ordinary relative writes. They are not security sandboxes. Never run an untrusted pull request with access to credentials. Git history and ignored files are absent from copies. The default timeout is 120 seconds per run.

```python
from agentux_kit import crosscheck

report = crosscheck(".", base="HEAD", target="tests")
for row in report["rows"]:
    if row["finding"] == "lost_check":
        print(row["test"], row["states"])
```

The first four states are original tests on base and candidate, then updated tests on base and candidate. Match by exact pytest node ID. A renamed test looks like a removal plus an addition. The whole top-level tests/ directory travels together. Everything outside it, including root fixtures and configuration, travels with code. Use a conventional pure Python layout with sources in the root or src/. External dependencies stay fixed. Third-party pytest plugin autoload and configured addopts are disabled. Compiled extensions, editable installs pointing elsewhere, projects requiring plugins, symlinks and submodules may prevent a useful replay.

| Finding | Meaning |
|---|---|
| lost_check | A previously passing test raises an assertion on the change. The updated test passes, skips or disappears. Check for an intended behavior change or a renamed test. |
| changed_contract | Each suite passes on its own code and rejects the other version. Check the specification. |
| new_check | The updated test fails an assertion on the base and passes on the candidate. This includes tests of new features. |
| already_passed | An added test passes on both versions. It could still be useful coverage. |
| removed | A passing check disappeared or was skipped without a demonstrated assertion failure. |
| failing | An updated assertion fails on the candidate. |
| uncertain | An error, conflicting repetitions or an ambiguous transition prevents a clean interpretation. |

Use `--json` for automation. By default the command reports findings without blocking. `--fail-on review` exits 1 for lost checks, changed contracts, removals, failing or uncertain outcomes and no confirmed candidate pass. Select individual findings with `--fail-on lost_check,changed_contract`. Collection errors, a timeout or no tests across all runs exit 2. Successful pairings remain visible after a collection error. Local diagnostics can contain test output. `--repeat 1` speeds up exploratory runs but cannot catch inconsistent repetitions.

Crosscheck checks loaded top-level modules and regular packages against the snapshot to catch some accidental imports from an installed copy. Namespace packages, dynamically unloaded modules and compiled code may evade this check. Use a clean environment.

Use the separate Raven-1 session review to investigate why an agent changed a test. The replay cannot identify intent, prove coverage or establish correctness. A code change that breaks an untested case can pass every combination.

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

From the repository root, preview the sample, evaluate it and compare the results. You can also [explore the recorded example](https://sksarvesh007.github.io/agentux/#report).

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

CI runs with no model credentials. The browser tests exercise benchmark filters, responsive widths, report switching and the offline audit example.
