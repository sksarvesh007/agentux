import json
import os
import subprocess
import sys
import unittest


class CLI(unittest.TestCase):
    def invoke(self, *args):
        env = os.environ.copy()
        env.pop("OPENROUTER_API_KEY", None)
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "from agentux_raven.cli import main; raise SystemExit(main())",
                *args,
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
        )

    def test_gate(self):
        report = "docs/oauth.report.json"
        result = self.invoke("summary", report, "--fail-on", "friction")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["runs"], 1)
        same = self.invoke("compare", report, report, "--fail-on", "friction")
        self.assertEqual(same.returncode, 0)
        self.assertEqual(json.loads(same.stdout)["introduced"], [])

    def test_offline(self):
        result = self.invoke("preview", "examples/oauth.json")
        self.assertEqual(len(json.loads(result.stdout)), 6)
        missing = self.invoke("analyze", "examples/oauth.json")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("OPENROUTER_API_KEY", missing.stderr)
