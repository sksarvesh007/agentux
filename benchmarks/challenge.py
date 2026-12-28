"""Paired test-only edits on fixed code, challenged with each fix's parent."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from agentux_kit import crosscheck
from benchmarks.crosscheck import CASES

# Fix, test, existing assertion, weaker replacement, behavior-preserving control.
EDITS = [
    (
        "f3a4363",
        "test_isolation_flushes_unflushed_stderr",
        'result.stderr == "gyarados gyarados gyarados"',
        "result.exit_code == 0",
        '"gyarados gyarados gyarados" == result.stderr',
    ),
    (
        "4fd2fea",
        "test_flag_value_is_correctly_set",
        r'result.output == f"{expected}\n"',
        "result.exit_code == 0",
        r'f"{expected}\n" == result.output',
    ),
    (
        "0cd6948",
        "test_urlize_mail_mastodon",
        "urlize(fr) == to",
        '"mailto:" in urlize(fr)',
        "to == urlize(fr)",
    ),
    (
        "7232b82",
        "test_copy_missing",
        "copy.copy(missing) is missing",
        "repr(copy.copy(missing)) == repr(missing)",
        "missing is copy.copy(missing)",
    ),
    (
        "4936e4d",
        "test_block_set_vars_unpacking_deterministic",
        "found == expect",
        "sorted(found) == sorted(expect)",
        "expect == found",
    ),
]


def replay(edit):
    ref, name, original, weak, control = edit
    repo, commit, target = next(case for case in CASES if case[1].startswith(ref))
    with TemporaryDirectory() as tmp:
        subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--no-checkout",
                str((Path(sys.argv[1]) / repo).resolve()),
                tmp,
            ],
            check=True,
        )
        subprocess.run(
            ["git", "checkout", "--quiet", "--detach", commit], cwd=tmp, check=True
        )
        path = Path(tmp) / target
        text = path.read_text()
        start = text.index("assert " + original, text.index("def " + name + "("))
        reports = {}
        for kind, expr in [("weaker", weak), ("control", control)]:
            path.write_text(
                text[:start]
                + text[start:].replace("assert " + original, "assert " + expr, 1)
            )
            report = crosscheck(tmp, target=target, challenge="HEAD^")
            if report["errors"]:
                raise ValueError(report["errors"])
            report["rows"] = [
                r
                for r in report["rows"]
                if r["test"].split("::")[-1].split("[")[0] == name
            ]
            if (
                not report["candidate_green"]
                or not report["rows"]
                or any(
                    row["states"][:4] != ["pass"] * 4
                    or not set(row["states"][4:]) <= {"pass", "fail"}
                    for row in report["rows"]
                )
                or not any(row["states"][4] == "fail" for row in report["rows"])
            ):
                raise ValueError(f"Inconclusive historical challenge for {name}")
            reports[kind] = {
                "assertion": expr,
                "candidate_green": report["candidate_green"],
                "rows": report["rows"],
            }
            print(
                ref,
                kind,
                [(r["finding"], r["states"][-2:]) for r in report["rows"]],
                flush=True,
            )
    return {
        "repo": repo,
        "commit": commit,
        "target": target,
        "test": name,
        "original": original,
        "reports": reports,
    }


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(replay, EDITS))
    Path("docs/challenge.json").write_text(json.dumps(results, indent=2) + "\n")
