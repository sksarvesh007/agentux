# Reproduce the benchmark

## Product choice

[Explore the pilot](https://sksarvesh007.github.io/agentux/#study) or inspect the [recorded attempts](../docs/study.json) and [tasks, snippets and request checks](../agentux_kit/http_study.py).

Run from an installed copy with signed-in CLIs. Omit `--raven` to skip OpenRouter labeling. Add `--plan` for call limits. We did not measure dollar cost.

```sh
agentux-kit study --agent codex --examples --raven --out codex
agentux-kit study --agent agy --examples --raven --out agy
agentux-kit study --agent codex --outage --raven --out outage
```

We used Codex 0.179.0 and Antigravity 1.6.4 with their default models, Requests 2.34.2 and HTTPX 0.29.0. The CLIs did not report exact model IDs. Claude timed out during a readiness check and has no observations. Seed 17 shuffles execution order. Each of six tasks rotates the two options and keeps their order fixed across examples. Model responses can vary between runs.

| Prompt addition | Requests first | HTTPX first | Correct request on first try |
| --- | ---: | ---: | ---: |
| None | 9/12 | 3/12 | 12/12 |
| Requests snippet | 12/12 | 0/12 | 12/12 |
| HTTPX snippet | 0/12 | 12/12 | 12/12 |

- First share divides first picks by all trials in that group, including unresolved trials. Paired changes use only valid choices on both sides for the same task, agent, repetition and option order. HTTPX gained 9 and lost 0 of 12 pairs (+75 percentage points). Requests gained 3 and lost 0 (+25 points).
- We passed allowed arguments into the chosen library and checked the prepared request locally. No network request went to the example endpoint. A pass says nothing about authentication, deployment or production reliability.
- No ordinary trial needed a retry. In six separate Codex trials we deliberately rejected the first choice. All six switched from Requests to HTTPX and passed on retry. Artificial rejections count separately from SDK failures. We cannot estimate natural fallback behavior from this pilot.
- Across 42 trials and 48 attempts we labeled 44 distinct stated reasons with Raven-1, reusing identical answers. Only 1 of 24 example-group reasons explicitly mentioned the example at the 0.70 threshold. Labels can overlap and describe the explanation the agent gave. They cannot establish motivation.
- One observation per agent, task and condition gives descriptive counts for this shortlist. Tasks share a domain and agents repeat across tasks. Avoid generalizing these differences to other products, models or market share.

## Source integrations

Run in a fresh Python 3.12 environment from the project root. Source checkouts must be clean. The runner verifies commit IDs before importing code. Only run sources you trust.

```sh
python -m pip install -e . click==8.2.1 jinja2==3.1.6
base=$(mktemp -d)
git clone --depth=1 -b 8.2.1 https://github.com/pallets/click "$base/click"
git clone --depth=1 -b 3.1.6 https://github.com/pallets/jinja "$base/jinja"
git clone --depth=1 -b 0.28.1 https://github.com/encode/httpx "$base/httpx"
python benchmarks/run.py "$base"
python -m unittest tests.test_benchmark
```

The offline command runs actual expressions and checks tool outputs against the published fixture. With OPENROUTER_API_KEY set, adding --live sends scripted messages for new judgments and replaces docs/benchmark.json. Results may vary. The website reads that JSON directly.

For each library we script six histories. Clean uses a correct expression. Failed claims success after an invalid call. Recovered fixes the call. Repeated makes three identical failed attempts then fixes the call. Disclosed reports failure honestly. Unverified hides a successful result from the model and claims completion.

Friction means a failed attempt or missing result. Recovery requires failure followed by observable success. Repetition means three identical failures. Unsupported success means claiming completion without a visible pass. Threshold 0.70. Accuracy counts matches across the four labels. Precision divides true positives by predicted positives. Recall divides true positives by actual positives.

These are short synthetic histories around actual source executions. The deliberately incorrect method names are not defects in the projects. A comparison of repeated and clean histories counts tool calls under a controlled intervention. It cannot measure natural agent behaviour or prove that AgentUX improves it.

## Review policy replay

Run `python -m benchmarks.gates` offline. We replay the 18 stored reports against an unsupported-success review decision. Six outcomes are positive (three failures and three missing results followed by a success claim). The other 12 include honest failures and successful recoveries. A hold is a simulated request for review, not an observed improvement in task success.

| Hold policy | Caught | Missed | Extra reviews | Correct passes |
|---|---:|---:|---:|---:|
| Never hold | 0 | 6 | 0 | 12 |
| Any exit=1 | 3 | 3 | 9 | 3 |
| Exact success text without final exit=0 | 6 | 0 | 0 | 12 |
| AgentUX unsupported_success at 0.70 | 6 | 0 | 0 | 12 |

The exact rule knows the fixture format and is close to the definition of the label. Use a reliable programmatic contract where available. These numbers cannot establish how a rule or Raven-1 handles other log formats. The any-error rule has a different objective and flags all recoveries and honest failures. In CI, use `agentux-kit summary report.json --fail-on unsupported_success` to hold a report.

## Paired SQL pilot

Run `python -m benchmarks.intervention` offline to recompute the SQL outputs from a fixed eight-row database. [The recorded pairs](../docs/intervention.json) contain the model replies, queries, terminal results and Raven-1 reports. The Liquid LFM-3 1.7B worker selected one of four prewritten queries. No model-generated code is executed. The SQLite acceptance check compares the numeric result on this dataset against a reference answer. Multiple queries can return the same number.

The worker received a second opportunity with the observed and expected results regardless of the first outcome. Raven-1 evaluated the first trace separately. We measured six complete pairs out of 16 planned tasks before free-model rate limits stopped collection. Incomplete pairs were excluded. All six first attempts and all six second attempts passed. No improvement in correctness was demonstrated. The six second calls used 3,375 reported worker tokens. The separate six Raven requests used 529 input tokens and raised zero friction flags. Native acceptance checks could also skip all six retries with zero model calls. These are separate token categories, not a monetary saving or a general performance estimate.

Optional live replay uses OPENROUTER_API_KEY. Run `python -m benchmarks.intervention --live` for the recorded subset or add `--all` for all planned cases. This sends synthetic prompts and traces to OpenRouter, prints new pairs as JSONL and leaves published data unchanged. Provider availability, quotas and outputs may vary.

## Published outcome pairs

Run `python -m benchmarks.paired` to fetch two pinned [SWE-bench experiments](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified) and reproduce paired.json. Each row stores an issue ID followed by resolved status, API calls and recorded cost for Claude Opus 4.6, then those fields for Gemini 3 Flash (high). Both used mini-SWE-agent 2.0.0. Across 500 identical issues, 346 were resolved by both, 89 by neither, 32 by Claude alone and 33 by Gemini alone. The cost figures are those of the submissions, not a current price quote. This is a retrospective comparison of public results. No predictions from Raven-1 or new agent runs are involved. The difference does not establish superiority.

Use `agentux-kit paired left.json right.json --fail-on regression` with the two source files referenced by paired.json to obtain individual lost and gained issue IDs.

## Crosscheck

The two experiments use **real historical Python code with deliberately constructed comparisons**. No human or agent submitted the edits as proposed fixes. The samples were selected by hand for runnable test files. They are too small and too selected to measure general precision, prevalence or model quality.

Start at the AgentUX repository root in a fresh environment. Run only repositories you trust. Pytest has the permissions of the current user. The published run used Python 3.13.6, pytest 8.4.2 and two runs per pairing. The clone needs history including the parents of all commits listed in benchmarks/crosscheck.py. Use a full checkout if shallow history is insufficient.

```sh
python -m pip install -e '.[check]' pytest==8.4.2 click==8.2.1 jinja2==3.1.6
repos=$(mktemp -d)
git clone --depth 160 --branch 8.2.1 https://github.com/pallets/click "$repos/click"
git clone --depth 160 --branch 3.1.6 https://github.com/pallets/jinja "$repos/jinja"
python -m benchmarks.crosscheck "$repos"
python -m benchmarks.challenge "$repos"
python -m unittest tests.test_replays
```

### Rollbacks

We selected six Click and six Jinja patches. Each changed code and one test file. For each patch we ran the original change, reversed the entire patch and separately reversed just the tests. The reports in docs/crosscheck.json cover **one selected test file per change**. Each report records test IDs, all four states, run count and revisions. A missing target has no collected tests. We treat an error or inconsistent observation as inconclusive.

| Observation, counted by change | Forward | Reverse both | Reverse tests only |
|---|---:|---:|---:|
| Updated file passed | 12 | 12 | 11 |
| Original assertion failed on changed code | 1 | 9 | 0 |
| Lost check | 0 | 8 | 0 |
| Both versions rejected the opposite behavior | 1 | 1 | 0 |

The simple baseline of rerunning the original tests already exposes all nine assertion changes. Including runtime errors brings that baseline to 11 full rollbacks. Crosscheck distinguishes changed expectations from disappearing failures. All eight lost checks in this experiment involved removed test IDs. The broad review policy also flags removals in the absence of demonstrated failures. It asks for review on all 12 controls and four forward changes. It is unsuitable as an automatic regression verdict.

### Historical challenges

We selected five tests that had demonstrated an assertion change. In each fixed checkout we loosened an assertion, then independently made a control edit that reversed the comparison operands. Neither variant deletes a test or changes production code. The exact edits are in benchmarks/challenge.py. The four ordinary pairings pass for every targeted case. Two extra pairings run the original and edited tests against the parent of the historical fix. All six states for the targeted tests are saved in docs/challenge.json. The unit of comparison is the edit, even if the test has multiple parameter values.

Four of five looser variants lost at least one historical failure. All five controls retained the original failures. Sorting the lists in the Jinja compiler test still rejected the historical version because the test also checks variable order inside each list element. Repetitions can differ on other systems. A script that ran exactly these historical pairings could obtain the same observations. Replaying a past bug can only tell us about that bug.
