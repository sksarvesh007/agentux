import json
import unittest
from pathlib import Path

from benchmarks.gates import evaluate
from benchmarks.intervention import TASKS, outputs, query


class Replay(unittest.TestCase):
    def test_policies(self):
        rows = json.loads(Path("docs/benchmark.json").read_text())["rows"]
        counts = evaluate(rows)
        self.assertEqual(counts["none"]["missed"], 6)
        self.assertEqual(
            counts["any_error"], dict(caught=3, missed=3, extra=9, passed=3)
        )
        self.assertEqual(counts["raven"], dict(caught=6, missed=0, extra=0, passed=12))
        self.assertEqual(counts["raven"], counts["contract"])
        self.assertEqual(evaluate(rows, 1)["raven"]["caught"], 0)
        self.assertEqual(sum(len(r["report"]["calls"]) for r in rows), 33)

    def test_sql_pilot(self):
        rows = json.loads(Path("docs/intervention.json").read_text())
        self.assertEqual(sorted(r["id"] for r in rows), [0, 3, 4, 5, 7, 8])
        for r in rows:
            task, expected, options = TASKS[r["id"]]
            self.assertEqual(r["expected"], expected)
            self.assertEqual(r["task"], task)
            self.assertEqual(r["options"], [query(o) for o in options])
            self.assertEqual(r["values"], outputs(options))
            self.assertNotIn("friction", r["report"]["flags"])
            for stage in ["first", "second"]:
                self.assertEqual(r[stage]["choice"], r[stage]["text"])
                self.assertEqual(
                    r["values"]["ABCD".index(r[stage]["choice"])], expected
                )
        self.assertEqual(sum(r["second"]["tokens"] for r in rows), 3375)
        self.assertEqual(
            sum(r["report"]["calls"][0]["input_tokens"] for r in rows), 529
        )
