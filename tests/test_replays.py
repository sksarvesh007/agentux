"""Verify public claims against the recorded test states, without rerunning third-party code."""

import json
import unittest
from collections import Counter
from pathlib import Path

from agentux_kit.crosscheck import classify
from benchmarks.challenge import EDITS
from benchmarks.crosscheck import CASES


class RecordedReplays(unittest.TestCase):
    def test_rollbacks(self):
        items = json.loads(Path("docs/crosscheck.json").read_text())
        self.assertEqual([(r["repo"], r["commit"], r["target"]) for r in items], CASES)
        for mode, expected in {
            "forward": (12, 1, 0, 1, 4),
            "rollback": (12, 9, 8, 1, 12),
            "control": (11, 0, 0, 0, 12),
        }.items():
            reports = [r["reports"][mode] for r in items]
            for r in reports:
                self.assertEqual(r["repeat"], 2)
                self.assertFalse(r["errors"])
                self.assertEqual(
                    Counter(classify(*x["states"]) for x in r["rows"]), r["counts"]
                )
            observations = (
                sum(r["candidate_green"] for r in reports),
                sum(
                    any(row["states"][:2] == ["pass", "fail"] for row in r["rows"])
                    for r in reports
                ),
                sum("lost_check" in r["counts"] for r in reports),
                sum("changed_contract" in r["counts"] for r in reports),
                sum(bool(r["flags"]) for r in reports),
            )
            self.assertEqual(observations, expected)

    def test_historical_challenges(self):
        items = json.loads(Path("docs/challenge.json").read_text())
        self.assertEqual(len(items), len(EDITS))
        losses = Counter()
        for item, (commit, name, original, weak, control) in zip(
            items, EDITS, strict=True
        ):
            self.assertTrue(item["commit"].startswith(commit))
            self.assertEqual((item["test"], item["original"]), (name, original))
            for kind, expr in [("weaker", weak), ("control", control)]:
                report = item["reports"][kind]
                self.assertTrue(report["candidate_green"])
                self.assertEqual(report["assertion"], expr)
                rows = report["rows"]
                self.assertTrue(any(r["states"][4] == "fail" for r in rows))
                for row in rows:
                    self.assertEqual(row["states"][:4], ["pass"] * 4)
                    self.assertTrue(set(row["states"][4:]) <= {"pass", "fail"})
                    self.assertEqual(
                        row["finding"] == "lost_detection",
                        row["states"][4:] == ["fail", "pass"],
                    )
                losses[kind] += any(r["finding"] == "lost_detection" for r in rows)
        self.assertEqual((losses["weaker"], losses["control"]), (4, 0))
