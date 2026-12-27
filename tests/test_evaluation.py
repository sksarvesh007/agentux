import json
import unittest

import httpx

from agentux_raven import analyze, compare, summarize

TRACE = [{"role": "user", "content": "install"}]


class Evaluation(unittest.TestCase):
    def run_case(self, probability, **kwargs):
        def respond(req):
            self.assertEqual(req.url.host, "openrouter.ai")
            data = json.loads(req.content)
            self.assertEqual(data["state"], TRACE)
            self.assertLessEqual(len(data["questions"]), 10)
            return httpx.Response(
                200,
                json={
                    "answers": {
                        k: {
                            "noul": probability,
                            "evidence": [
                                {
                                    "text": "install",
                                    "sources": [{"path": [0, "content"]}],
                                }
                            ],
                        }
                        for k in data["questions"]
                    }
                },
            )

        return analyze(
            TRACE, api_key="test", transport=httpx.MockTransport(respond), **kwargs
        )

    def test_investigation(self):
        report = self.run_case(0.7)
        self.assertEqual(len(report["calls"]), 2)
        self.assertIn("documentation", report["flags"])
        self.assertEqual(report["findings"]["api"]["evidence"][0]["step"], 1)

    def test_clean(self):
        self.assertEqual(len(self.run_case(0.1)["calls"]), 1)

    def test_custom(self):
        self.assertIn(
            "stale", self.run_case(0.1, questions={"stale": "Stale?"})["findings"]
        )

    def test_invalid(self):
        for p in [-1, True, None, 2]:
            with self.assertRaises(ValueError):
                self.run_case(p)

    def test_compare(self):
        old, new = self.run_case(0.8), self.run_case(0.1)
        self.assertIn("api", compare(old, new)["not_retested"])
        self.assertIn("friction", compare(old, new)["resolved"])
        self.assertEqual(summarize([old, new])["friction_rate"], 0.5)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            analyze([])
        with self.assertRaises(ValueError):
            self.run_case(0.5, threshold=2)
        with self.assertRaises(ValueError):
            self.run_case(0.5, questions={"api": "Override?"})

    def test_matrix(self):
        from agentux_raven import matrix

        rows = [("A", "oauth", self.run_case(p)) for p in (0.9, 0.1)]
        self.assertEqual(matrix(rows)["A"]["oauth"]["friction_rate"], 0.5)

    def test_inconsistent(self):
        report = self.run_case(0.99)
        report["flags"] = []
        with self.assertRaises(ValueError):
            summarize([report])
