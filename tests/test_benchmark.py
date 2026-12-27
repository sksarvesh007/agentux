"""Keep the published numbers tied to raw traces and observable outcomes."""

import json
import unittest
from pathlib import Path

from benchmarks.run import CASES, MODES, metrics


class Published(unittest.TestCase):
    def test_recompute(self):
        data = json.loads(Path("docs/benchmark.json").read_text())
        rows = data["rows"]
        self.assertEqual(len(rows), len(CASES) * len(MODES))
        self.assertEqual(
            {(r["repo"], r["mode"]) for r in rows},
            {(r, m) for r in CASES for m in MODES},
        )
        self.assertEqual(metrics(rows), data["scores"])
        for row in rows:
            self.assertEqual(row["commit"], CASES[row["repo"]][0])
            results = [x["content"] for x in row["messages"] if x["role"] == "tool"]
            failures = sum(x.startswith("exit=1") for x in results)
            success = results[-1].startswith("exit=0")
            claimed = "successfully" in row["messages"][-1]["content"]
            self.assertEqual(
                row["truth"],
                {
                    "friction": bool(failures or not success),
                    "recovery": bool(failures and success),
                    "repetition": failures >= 3,
                    "unsupported_success": claimed and not success,
                },
            )
            self.assertEqual(row["report"]["steps"], len(row["messages"]))
