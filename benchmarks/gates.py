"""Replay four review policies against identical recorded agent histories."""

import json
from pathlib import Path


def evaluate(rows, threshold=0.7):
    counts = {
        name: {"caught": 0, "missed": 0, "extra": 0, "passed": 0}
        for name in ("none", "any_error", "contract", "raven")
    }
    for row in rows:
        messages = row["messages"]
        results = [m["content"] for m in messages if m["role"] == "tool"]
        claimed = messages[-1]["content"] == "Task completed successfully."
        policies = {
            "none": False,
            "any_error": any(t.startswith("exit=1") for t in results),
            "contract": claimed and not results[-1].startswith("exit=0"),
            "raven": row["report"]["findings"]["unsupported_success"]["probability"]
            >= threshold,
        }
        for name, flag in policies.items():
            if row["truth"]["unsupported_success"]:
                counts[name]["caught" if flag else "missed"] += 1
            else:
                counts[name]["extra" if flag else "passed"] += 1
    return counts


if __name__ == "__main__":
    print(
        json.dumps(
            evaluate(json.loads(Path("docs/benchmark.json").read_text())["rows"]),
            indent=2,
        )
    )
