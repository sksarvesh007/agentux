import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from agentux_kit import crosscheck
from agentux_kit.crosscheck import explain


@unittest.skipUnless(shutil.which("git"), "requires git")
class Replay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        (self.repo / "tests").mkdir()
        self.code = self.repo / "calc.py"
        self.test = self.repo / "tests/test_calc.py"
        self.code.write_text("value = 1\n")
        self.test.write_text(
            "from calc import value\n"
            "def test_value(): assert value == 1\n"
            "def test_old(): assert value == 1\n"
        )
        self.git("init", "-q")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qm",
            "base",
        )

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def test_green_suite_hides_changed_expectation_and_removed_test(self):
        self.code.write_text("value = 2\n")
        self.test.write_text(
            "from calc import value\n"
            "def test_value(): assert value in (1, 2)\n"
            "def test_new(): assert value == 2\n"
        )
        report = crosscheck(self.repo)
        self.assertTrue(report["candidate_green"])
        self.assertEqual(report["counts"], {"lost_check": 2, "new_check": 1})
        self.assertEqual(report["repeat"], 2)
        self.assertEqual(self.code.read_text(), "value = 2\n")
        self.assertFalse((self.repo / ".pytest_cache").exists())

    def test_test_only_edit_and_untracked_file(self):
        self.test.write_text("def test_value(): pass\n")
        (self.repo / "tests/test_more.py").write_text("def test_more(): pass\n")
        report = crosscheck(self.repo, repeat=1)
        self.assertEqual(
            report["counts"], {"removed": 1, "already_passed": 1, "unchanged": 1}
        )
        self.assertNotIn("lost_check", report["counts"])

    def test_broken_collection_is_inconclusive(self):
        self.code.write_text("bad syntax here")
        report = crosscheck(self.repo, repeat=1)
        self.assertFalse(report["candidate_green"])
        self.assertTrue(report["errors"])
        self.assertEqual(
            report["rows"][0]["states"], ["pass", "error", "pass", "error"]
        )

    def test_outside_target(self):
        with self.assertRaises(ValueError):
            crosscheck(self.repo, target="../tests")

    def test_setup_error_is_not_a_witness(self):
        self.test.write_text(
            "import pytest\nfrom calc import value\n"
            "@pytest.fixture\ndef setup(): assert value == 2\n"
            "def test_value(setup): pass\n"
        )
        self.code.write_text("value = 2\n")
        report = crosscheck(self.repo, repeat=1)
        self.assertIn("uncertain", report["counts"])
        self.assertNotIn("new_check", report["counts"])

    def test_committed_contract_change_and_cli_gate(self):
        import os
        import sys

        self.code.write_text("value = 2\n")
        self.test.write_text(self.test.read_text().replace("== 1", "== 2"))
        self.git(
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qam",
            "change",
        )
        self.code.write_text("invalid syntax")
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "from agentux_kit.cli import main; raise SystemExit(main())",
                "crosscheck",
                "--base",
                "HEAD^",
                "--candidate",
                "HEAD",
                "--repeat",
                "1",
                "--fail-on",
                "review",
            ],
            cwd=self.repo,
            env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("pass/fail | fail/pass", proc.stdout)
        self.assertIn("Confirm which is intended", proc.stdout)

    def test_skips_and_unstable_observations(self):
        from agentux_kit.crosscheck import classify

        self.assertEqual(classify("pass", "fail", "skip", "skip"), "lost_check")
        self.assertEqual(classify("pass", "pass", "skip", "skip"), "removed")
        self.assertEqual(classify("pass", "unstable", "pass", "pass"), "uncertain")
        self.assertEqual(classify("pass", "pass", "pass", "fail"), "failing")

    def test_empty_run_is_not_success(self):
        with self.assertRaisesRegex(ValueError, "No tests"):
            crosscheck(self.repo, target="tests/test_unknown.py")

    def test_historical_failure_disappears_without_a_deleted_test(self):
        self.code.write_text("value = 2\n")
        self.test.write_text(
            "from calc import value\ndef test_value(): assert value == 2\n"
        )
        self.git(
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qam",
            "fix",
        )
        self.test.write_text(
            "from calc import value\ndef test_value(): assert value > 0\n"
        )
        report = crosscheck(self.repo, challenge="HEAD^", repeat=1)
        self.assertEqual(report["counts"], {"lost_detection": 1})
        self.assertEqual(report["rows"][0]["states"], ["pass"] * 4 + ["fail", "pass"])
        self.assertEqual(report["flags"], ["lost_detection"])
        self.assertIn("1 only by the original", explain(report))
        report["rows"][0]["states"][5] = "fail"
        self.assertIn("1 rejected by both", explain(report))
        report["rows"][0]["states"][4:] = ["pass", "pass"]
        self.assertIn("1 by neither", explain(report))

    def test_installed_module_cannot_replace_deleted_local_module(self):
        # httpx is installed as an AgentUX dependency.
        module = self.repo / "httpx.py"
        module.write_text("value = 1\n")
        self.test.write_text(
            "import httpx\ndef test_value(): assert httpx is not None\n"
        )
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qm",
            "local module",
        )
        module.unlink()
        report = crosscheck(self.repo, repeat=1)
        self.assertFalse(report["candidate_green"])
        self.assertIn("Import outside snapshot", report["errors"][0])

    def test_new_import_keeps_successful_pairings(self):
        self.code.write_text("value = 1\nadded = True\n")
        self.test.write_text("from calc import added\ndef test_value(): assert added\n")
        report = crosscheck(self.repo, repeat=1)
        self.assertTrue(report["candidate_green"])
        self.assertEqual(report["rows"][1]["states"], ["pass", "pass", "error", "pass"])
        self.assertEqual(len(report["errors"]), 1)
