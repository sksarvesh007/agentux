import unittest

from agentux_kit.choice import Task, metrics, study
from agentux_kit.http_study import TASKS, verify


class Choice(unittest.TestCase):
    def test_replacement(self):
        replies = iter(
            [
                '{"product":"A","reason":"Simple","args":{}}',
                '{"product":"B","reason":"A failed","args":{}}',
            ]
        )
        runs = study(
            [Task("one", "Solve")],
            ["A", "B"],
            {"coder": lambda _: next(replies)},
            lambda task, p, args: (p == "B", "result"),
            attempts=2,
        )
        result = metrics(runs)
        self.assertEqual(result["products"]["A"]["abandoned"], 1)
        self.assertEqual(result["products"]["B"]["verified"], 1)
        self.assertEqual(
            result["transitions"], [{"source": "A", "target": "B", "count": 1}]
        )

    def test_mentions_are_not_choices(self):
        runs = study(
            [Task("one", "A or B")],
            ["A", "B"],
            {"coder": lambda _: "I like A"},
            attempts=1,
        )
        self.assertEqual(metrics(runs)["unresolved"], 1)
        self.assertEqual(metrics(runs)["products"]["A"]["first"], 0)

    def test_actual_request(self):
        for name in ("Requests", "HTTPX"):
            self.assertTrue(
                verify(TASKS[0], name, {"params": {"q": "red tea", "page": 2}})[0]
            )
            self.assertFalse(verify(TASKS[0], name, {"params": {"q": "red tea"}})[0])

    def test_paired_and_unknown(self):
        from agentux_kit import compare_choices

        def runner(prompt):
            if "broken" in prompt:
                raise TimeoutError()
            return (
                '{"product":"B","args":{}}'
                if "reference-B" in prompt
                else '{"product":"A","args":{}}'
            )

        runs = study(
            [Task("one", "solve"), Task("two", "solve"), Task("bad", "broken")],
            ["A", "B"],
            {"agent": runner},
            conditions={"neutral": "", "B": "reference-B"},
            repeats=2,
        )
        comparison = compare_choices(runs, "B", "B")
        self.assertEqual(
            comparison,
            dict(
                matched=4,
                missing=2,
                gained=4,
                lost=0,
                baseline=0,
                condition=4,
                delta_pp=100,
            ),
        )
        self.assertEqual(metrics(runs)["unresolved"], 4)
        self.assertIsNone(metrics(runs)["rates"]["B"]["verified_per_measured"])
        self.assertEqual(metrics(runs)["statuses"]["runner_error"], 4)
        with self.assertRaises(ValueError):
            compare_choices(runs + runs, "B", "B")

    def test_returns_and_outage(self):
        replies = iter(
            [
                '{"product":"A","args":{}}',
                '{"product":"B","args":{}}',
                '{"product":"A","args":{}}',
            ]
        )
        args = (
            [Task("task", "solve")],
            ["A", "B"],
            {"agent": lambda p: next(replies)},
            lambda *_: (False, "unknown"),
        )
        normal = study(*args, attempts=3)
        summary = metrics(normal)
        self.assertEqual(summary["switched"], 1)
        self.assertEqual(summary["products"]["A"]["abandoned"], 0)
        self.assertEqual(summary["products"]["B"]["abandoned"], 1)
        replies = iter(['{"product":"B","args":{}}', '{"product":"A","args":{}}'])
        outage = study(*args, outage=True)
        self.assertEqual(metrics(outage)["products"]["B"]["measured"], 0)
        with self.assertRaises(ValueError):
            metrics(normal + outage)

    def test_reason_only(self):
        import json

        import httpx

        from agentux_kit.choice import MOTIVES, review_reason

        def ask(request):
            self.assertNotIn("secretvalue", request.content.decode())
            self.assertEqual(len(json.loads(request.content)["state"]), 2)
            return httpx.Response(
                200,
                json={"answers": {k: {"noul": 0.88} for k in MOTIVES}, "model": "test"},
            )

        self.assertEqual(
            review_reason(
                "simple api_key=secretvalue",
                api_key="fake",
                transport=httpx.MockTransport(ask),
            )["scores"]["ease"],
            0.88,
        )

    def test_ambiguous_and_bad_input(self):
        for reply in ["{}", "invalid", '{"product":"A and B","args":{}}']:
            runs = study(
                [Task("a", "solve")], ["A", "B"], {"x": lambda _, reply=reply: reply}
            )
            self.assertEqual(metrics(runs)["unresolved"], 1)
        with self.assertRaises(ValueError):
            study([Task("a", "Task")], ["a", "A"], {"x": str})

    def test_all_requests(self):
        fixtures = [
            {"params": {"q": "red tea", "page": 2}},
            {"params": {"tag": ["blue", "green"]}, "headers": {"X-View": "compact"}},
            {"json": {"name": "Ada", "active": True}, "headers": {"X-Team": "demo"}},
            {"data": {"city": "New York", "plan": "A+B"}},
            {"headers": {"Content-Type": "text/plain"}},
            {"params": {"empty": "", "sort": "a+b"}},
        ]
        for task, params in zip(TASKS, fixtures, strict=True):
            for product in ("Requests", "HTTPX"):
                kwargs = params.copy()
                if task.name == "text":
                    kwargs["content" if product == "HTTPX" else "data"] = "hello world"
                self.assertTrue(verify(task, product, kwargs)[0], (task, product))
                self.assertFalse(verify(task, product, {})[0])
                self.assertFalse(
                    verify(task, product, {"url": "https://example.com"})[0]
                )

    def test_malformed_submissions_and_blank_tags(self):
        for bad in [
            '{"product":"A","product":"B","args":{}}',
            '{"product":"A","args":{"bad":1e999}}',
        ]:
            rows = study(
                [Task("task", "choose")], ["A", "B"], {"test": lambda _, bad=bad: bad}
            )
            self.assertEqual(rows[0]["attempts"][0]["status"], "no_choice")
        args = {
            "params": {"tag": ["blue", "", "green"]},
            "headers": {"X-View": "compact"},
        }
        for p in ["HTTPX", "Requests"]:
            self.assertFalse(verify(TASKS[1], p, args)[0])
