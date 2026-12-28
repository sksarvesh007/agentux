"""Replay trusted historical changes and two controlled rollbacks per commit."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from agentux_kit import crosscheck

CASES = [
    ("click", "f3a4363d1e8383df496adb31f2a6ed037f85380c", "tests/test_testing.py"),
    (
        "click",
        "ac6a2acfdb4550c35ce69ce54db502ba96c96324",
        "tests/test_shell_completion.py",
    ),
    ("click", "4fd2fea0db423d242aedcae0a5f664efe0a93484", "tests/test_options.py"),
    ("click", "b5464b7e065bdfd952b1532880941f1be07e4e2b", "tests/test_info_dict.py"),
    ("click", "70c673d37eb91ba42a129be9037caf3ebed62f3e", "tests/test_commands.py"),
    (
        "click",
        "0ef55fda47bb3d0dece21197d81d8d72a4250e73",
        "tests/test_shell_completion.py",
    ),
    ("jinja", "66587ce989e5a478e0bb165371fa2b9d42b7040f", "tests/test_regression.py"),
    ("jinja", "d05bd3858c3f4990e91201dae058147caf317462", "tests/test_regression.py"),
    ("jinja", "0cd6948192591b2c31e3dba294ed9300813d1d44", "tests/test_utils.py"),
    ("jinja", "e45bc745a76b7aa573e68888bf49ecef70001815", "tests/test_api.py"),
    ("jinja", "7232b8246200155226adb672db8b3ef305cf29da", "tests/test_utils.py"),
    ("jinja", "4936e4d48207c449f7713392e1ae83a1407aec1d", "tests/test_compile.py"),
]


def run(case):
    repo, commit, target = case
    root = Path(sys.argv[1]) / repo
    with TemporaryDirectory() as tmp:

        def git(*args):
            subprocess.run(["git", "-C", tmp, *args], check=True)

        git("clone", "-q", "--no-checkout", str(root.resolve()), ".")
        git("checkout", "-q", "--detach", commit)
        git("restore", "--source=HEAD^", "--staged", "--worktree", "tests/")
        reports = {
            "forward": crosscheck(tmp, base="HEAD^", candidate="HEAD", target=target),
            "rollback": crosscheck(tmp, base="HEAD", candidate="HEAD^", target=target),
            "control": crosscheck(tmp, base="HEAD", target=target),
        }
    print(repo, commit[:7], [r["counts"] for r in reports.values()], flush=True)
    return {"repo": repo, "commit": commit, "target": target, "reports": reports}


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        data = list(pool.map(run, CASES))
    Path("docs/crosscheck.json").write_text(json.dumps(data, indent=2) + "\n")
