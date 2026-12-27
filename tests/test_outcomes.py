import json
import unittest
from pathlib import Path

from agentux_raven import audit, paired
from benchmarks.paired import build


class Outcomes(unittest.TestCase):
    def test_replay(self):
        data = json.loads(Path("docs/paired.json").read_text())
        a, b = {}, {}
        for key, r1, n1, c1, r2, n2, c2 in data["rows"]:
            a[key] = dict(resolved=r1, api_calls=n1, cost=c1)
            b[key] = dict(resolved=r2, api_calls=n2, cost=c2)
        self.assertEqual(build(a, b), data)
        report = paired(a, b)
        self.assertEqual(
            (report["tasks"], len(report["lost"]), len(report["gained"])), (500, 32, 33)
        )
        self.assertEqual(paired(b, a)["lost"], report["gained"])
        self.assertAlmostEqual(report["cost_delta"], -97.77925685)
        self.assertEqual(report["flags"], ["regression"])

    def test_inputs(self):
        run = {"id": dict(resolved=False, cost=1, api_calls=2)}
        self.assertIsNone(paired(run, run)["after"]["cost_per_solve"])
        for bad in [
            {},
            {"other": run["id"]},
            {"id": dict(run["id"], cost=-1)},
            {"id": dict(run["id"], resolved=1)},
        ]:
            with self.assertRaises(ValueError):
                paired(run, bad)

    def test_visible_exits(self):
        rows = json.loads(Path("docs/benchmark.json").read_text())["rows"]
        reports = [audit(r["messages"]) for r in rows]
        self.assertEqual(sum(len(r["failures"]) for r in reports), 18)
        self.assertEqual(sum(len(r["repeat_steps"]) for r in reports), 6)
        self.assertEqual(sum(r["tools"]["python"]["unknown"] for r in reports), 3)

    def test_audit_privacy(self):
        messages = json.loads(Path("examples/oauth.json").read_text())
        messages[2]["content"] = "Process exited with code 17\nprivate string"
        report = audit(messages)
        self.assertNotIn("private", str(report))
        self.assertNotIn("pytest", str(report))
        self.assertEqual(report["failures"][0]["exit"], 17)
        self.assertEqual(report["tools"]["shell"]["unknown"], 1)
