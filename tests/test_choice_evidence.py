import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentux_kit import compare_choices, metrics
from agentux_kit.choice import MOTIVES
from agentux_kit.http_study import EXAMPLES, PRODUCTS, TASKS, verify
from agentux_kit.study_report import run_cli


class StudyEvidence(unittest.TestCase):
    def setUp(self):
        data = json.loads(Path("docs/study.json").read_text())
        self.normal = [r for r in data["runs"] if not r["outage"]]
        self.outage = [r for r in data["runs"] if r["outage"]]
        self.assertEqual(data["conditions"], EXAMPLES)
        self.assertEqual(data["tasks"], {t.name: t.prompt for t in TASKS})
        self.assertEqual(data["planned"], len(data["runs"]))

    def test_headlines_and_matching(self):
        self.assertEqual(len(self.normal), 36)
        self.assertEqual(
            {(r["task"], r["agent"], r["condition"]) for r in self.normal},
            {(t.name, a, c) for t in TASKS for a in ["agy", "codex"] for c in EXAMPLES},
        )
        for p, baseline in [("Requests", 9), ("HTTPX", 3)]:
            paired = compare_choices(self.normal, p, p)
            self.assertEqual(
                (paired["matched"], paired["baseline"], paired["condition"]),
                (12, baseline, 12),
            )
        self.assertEqual(metrics(self.normal)["switched"], 0)
        self.assertEqual(metrics(self.normal)["statuses"], {"passed": 36})
        self.assertEqual(len(self.outage), 6)
        self.assertEqual(
            metrics(self.outage)["transitions"],
            [{"source": "Requests", "target": "HTTPX", "count": 6}],
        )
        self.assertEqual(metrics(self.outage)["statuses"], {"passed": 6})

    def test_rebuild_and_labels(self):
        cites = 0
        tasks = {t.name: t for t in TASKS}
        for r in self.normal + self.outage:
            self.assertEqual(r["products"], PRODUCTS)
            self.assertEqual(len(r["attempts"]), 2 if r["outage"] else 1)
            for index, a in enumerate(r["attempts"]):
                self.assertEqual(
                    a.get("simulated_outage", False), r["outage"] and index == 0
                )
                if not a.get("simulated_outage"):
                    self.assertTrue(
                        verify(tasks[r["task"]], a["product"], a["args"])[0]
                    )
                scores = a["review"]["scores"]
                self.assertEqual(scores.keys(), MOTIVES.keys())
                self.assertTrue(all(0 <= v <= 1 for v in scores.values()))
                if r["condition"] != "neutral" and scores["example"] >= 0.7:
                    cites += 1
        self.assertEqual(cites, 1)

    def test_local_report_safety_and_unverified_rates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out"
            with patch(
                "agentux_kit.study_report.cli_agent",
                return_value=lambda _: '{"product":"X","args":{},"reason":"</script>"}',
            ):
                rc = run_cli(
                    [
                        "--task",
                        "hello",
                        "--product",
                        "X",
                        "--product",
                        "Y",
                        "--out",
                        str(path),
                    ]
                )
            self.assertEqual(rc, 0)
            text = (path / "index.html").read_text()
            self.assertIn(r"\u003c/script>", text)
            summary = metrics(json.loads((path / "results.json").read_text())["runs"])
            self.assertIsNone(summary["switched"])
            self.assertIsNone(summary["rates"]["X"]["abandonment"])
            self.assertIsNone(summary["rates"]["X"]["verified_per_measured"])
