# Reproduce the benchmark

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

The exact rule knows the fixture format and is close to the definition of the label. Use a reliable programmatic contract where available. These numbers cannot establish how a rule or Raven-1 handles other log formats. The any-error rule has a different objective and flags all recoveries and honest failures. In CI, use `agentux-raven summary report.json --fail-on unsupported_success` to hold a report.

## Paired SQL pilot

Run `python -m benchmarks.intervention` offline to recompute the SQL outputs from a fixed eight-row database. [The recorded pairs](../docs/intervention.json) contain the model replies, queries, terminal results and Raven-1 reports. The Liquid LFM-3 1.7B worker selected one of four prewritten queries. No model-generated code is executed. The SQLite acceptance check compares the numeric result on this dataset against a reference answer. Multiple queries can return the same number.

The worker received a second opportunity with the observed and expected results regardless of the first outcome. Raven-1 evaluated the first trace separately. We measured six complete pairs out of 16 planned tasks before free-model rate limits stopped collection. Incomplete pairs were excluded. All six first attempts and all six second attempts passed. No improvement in correctness was demonstrated. The six second calls used 3,375 reported worker tokens. The separate six Raven requests used 529 input tokens and raised zero friction flags. Native acceptance checks could also skip all six retries with zero model calls. These are separate token categories, not a monetary saving or a general performance estimate.

Optional live replay uses OPENROUTER_API_KEY. Run `python -m benchmarks.intervention --live` for the recorded subset or add `--all` for all planned cases. This sends synthetic prompts and traces to OpenRouter, prints new pairs as JSONL and leaves published data unchanged. Provider availability, quotas and outputs may vary.

## Published outcome pairs

Run `python -m benchmarks.paired` to fetch two pinned [SWE-bench experiments](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified) and reproduce paired.json. Each row stores an issue ID followed by resolved status, API calls and recorded cost for Claude Opus 4.6, then those fields for Gemini 3 Flash (high). Both used mini-SWE-agent 2.0.0. Across 500 identical issues, 346 were resolved by both, 89 by neither, 32 by Claude alone and 33 by Gemini alone. The cost figures are those of the submissions, not a current price quote. This is a retrospective comparison of public results. No predictions from Raven-1 or new agent runs are involved. The difference does not establish superiority.

Use `agentux-raven paired left.json right.json --fail-on regression` with the two source files referenced by paired.json to obtain individual lost and gained issue IDs.
