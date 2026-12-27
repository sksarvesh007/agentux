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
