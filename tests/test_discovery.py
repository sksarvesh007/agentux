import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentux_raven import discover
from agentux_raven.local import interactive, render


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(
            os.environ, CODEX_HOME=str(self.root), CLAUDE_CONFIG_DIR=str(self.root)
        )
        env.start()
        self.addCleanup(env.stop)
        self.codex = self.root / "sessions/2026/12/01/demo.jsonl"
        self.claude = self.root / "projects/slug/run.jsonl"
        self.codex.parent.mkdir(parents=True)
        self.claude.parent.mkdir(parents=True)
        self.codex.write_text(
            json.dumps({"type": "session_meta", "payload": {"cwd": str(self.root)}})
            + "\n"
            + json.dumps(
                {
                    "type": "response_item",
                    "payload": {"role": "user", "content": "api_key=secretvalue"},
                }
            )
        )
        self.claude.write_text(
            json.dumps(
                {
                    "cwd": str(self.root),
                    "message": {"role": "assistant", "content": "done"},
                }
            )
        )
        os.utime(self.codex, (1, 1))

    def test_scoped(self):
        self.codex.with_name("link.jsonl").symlink_to(self.codex)
        self.codex.with_name("bad.jsonl").write_text("{")
        matches = discover(self.root)
        self.assertEqual([s.agent for s in matches], ["Claude Code", "Codex"])
        self.assertNotIn("secretvalue", str(matches[1].read()))
        self.assertFalse(discover(self.root.parent))
        self.claude.write_text("{}")
        with self.assertRaises(ValueError):
            matches[0].read()

    @patch("sys.stdin.isatty", return_value=True)
    @patch("agentux_raven.local.analyze")
    def test_cancel(self, analyze, _tty):
        with (
            patch("builtins.input", side_effect=["2", "p", ""]),
            patch("sys.stdout", new_callable=io.StringIO) as out,
            patch("sys.stderr"),
        ):
            self.assertEqual(interactive(self.root, 0.7), 0)
            self.assertNotIn("secretvalue", out.getvalue())
        analyze.assert_not_called()

    @patch("sys.stdin.isatty", return_value=True)
    @patch("agentux_raven.local.analyze")
    def test_local(self, analyze, _tty):
        report = json.loads(Path("docs/oauth.report.json").read_text())
        report["findings"]["friction"]["evidence"][0]["quote"] = (
            "<script>alert(1)</script>"
        )
        analyze.return_value = report
        with (
            patch("builtins.input", side_effect=["", "send"]),
            patch("sys.stdout"),
            patch("sys.stderr"),
            patch("tempfile.mkdtemp", return_value=str(self.root)),
            patch("webbrowser.open") as launch,
        ):
            self.assertEqual(interactive(self.root, 0.7), 0)
            launch.assert_called_once()
        self.assertEqual(json.loads((self.root / "report.json").read_text()), report)
        self.assertNotIn("<script>", render(report))
        self.assertIn("&lt;script&gt;", (self.root / "report.html").read_text())
