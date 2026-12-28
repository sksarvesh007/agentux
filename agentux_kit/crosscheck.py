"""Cross old and new pytest suites with two snapshots of a trusted Git project."""

import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from .formats import scrub

PROBE = Path(__file__).with_name("_pytest_probe.py")
LABELS = {
    "gained_detection": "Only the edited test rejected the historical version. Verify why the assertion failed.",
    "lost_detection": "Both tests pass on current code. Only the original test rejected the historical version. Verify that the old bug is still covered.",
    "lost_check": "The original assertion fails on the change. This test ID no longer reports that failure. Check for a replacement.",
    "changed_contract": "Old and new tests require different behavior. Confirm which is intended.",
    "new_check": "The updated test fails on the base and passes on the change.",
    "removed": "A passing test was removed, renamed or skipped.",
    "already_passed": "The added test also passes on the base.",
    "failing": "The updated test fails on the change.",
    "uncertain": "A result was unstable or the test could not run normally.",
    "unchanged": "No transition detected.",
}


def _git(repo: Path, *args: str) -> bytes:
    run = subprocess.run(["git", *args], cwd=repo, capture_output=True)
    if run.returncode:
        raise ValueError("Git could not read the repository or requested revision")
    return run.stdout


def _snapshot(repo: Path, ref: str | None, dest: Path) -> str:
    if ref is None:
        paths = _git(
            repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard"
        )
        for name in paths.split(b"\0"):
            if not name:
                continue
            path = Path(os.fsdecode(name))
            src = repo / path
            if src.is_symlink() or not src.resolve().is_relative_to(repo):
                raise ValueError("Symlink in working tree. Use plain files only.")
            if not src.exists():
                continue
            if not src.is_file():
                raise ValueError("Unsupported submodule or special file")
            (dest / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dest / path)
        return "working tree"
    commit = (
        _git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        .decode()
        .strip()
    )
    entries = _git(repo, "ls-tree", "-rz", commit).split(b"\0")
    with subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=repo,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as pipe:
        assert pipe.stdin and pipe.stdout
        try:
            for entry in entries:
                if not entry:
                    continue
                meta, name = entry.split(b"\t", 1)
                mode, kind, oid = meta.split()
                if kind != b"blob" or mode not in (b"100644", b"100755"):
                    raise ValueError("Unsupported symlink or submodule in revision")
                path = dest / os.fsdecode(name)
                if not path.resolve().is_relative_to(dest.resolve()):
                    raise ValueError("Invalid tree path")
                pipe.stdin.write(oid + b"\n")
                pipe.stdin.flush()
                _, _, size = pipe.stdout.readline().split()
                data = pipe.stdout.read(int(size))
                if len(data) != int(size) or pipe.stdout.read(1) != b"\n":
                    raise ValueError("Incomplete Git object")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                if mode == b"100755":
                    path.chmod(0o755)
        finally:
            pipe.stdin.close()
    return commit


def _modules(snapshot: Path) -> set[str]:
    names = set()
    for folder in (snapshot, snapshot / "src"):
        if folder.is_dir():
            for path in folder.iterdir():
                if (
                    path.is_file()
                    and path.suffix == ".py"
                    and path.stem not in {"setup", "conftest", "__init__"}
                ):
                    names.add(path.stem)
                if (path / "__init__.py").is_file() and path.name != "tests":
                    names.add(path.name)
    return names


def _probe(
    code: Path, suite: Path, target: Path, timeout: float, modules: set[str]
) -> dict[str, str]:
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(
            code,
            root,
            ignore=lambda path, names: ["tests"] if Path(path) == code else [],
        )
        if not (suite / target).exists():
            return {}
        shutil.copytree(suite / "tests", root / "tests")
        output = Path(tmp) / "result"
        env = {
            **os.environ,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTEST_ADDOPTS": "",
            "PYTEST_PLUGINS": "",
        }
        manifest = Path(tmp) / "modules"
        manifest.write_text(json.dumps(sorted(modules)), encoding="utf8")
        log = Path(tmp) / "pytest.log"
        try:
            with log.open("wb") as output_log:
                run = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        str(PROBE),
                        str(target),
                        str(output),
                        str(manifest),
                    ],
                    cwd=root,
                    env=env,
                    stdout=output_log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    timeout=timeout,
                )
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"pytest timed out after {timeout}s") from exc
        if run.returncode not in (0, 1, 5) or not output.exists():
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 2000))
                lines = stream.read().decode(errors="replace").splitlines()
            detail = next(
                (
                    line
                    for line in lines
                    if line.startswith(
                        ("E ", "Import outside snapshot", "ModuleNotFoundError")
                    )
                ),
                lines[-1] if lines else "No pytest results",
            )
            raise ValueError(f"pytest exit {run.returncode}: {scrub(detail[:240])}")
        rows = json.loads(output.read_text(encoding="utf8"))
        failures = any(v in ("fail", "error") for v in rows.values())
        if run.returncode != (5 if not rows else 1 if failures else 0):
            raise ValueError("pytest exit does not match observed results")
        return rows


def classify(a: str, b: str, c: str, d: str) -> str:
    """Old tests on base/change, then new tests on base/change."""
    if "unstable" in (a, b, c, d) or "error" in (a, b, c, d):
        return "uncertain"
    if d == "fail":
        return "failing"
    if a == "pass" and b == "fail":
        if c == "fail" and d == "pass":
            return "changed_contract"
        return "lost_check"
    if c == "fail" and d == "pass":
        return "new_check"
    if a == "pass" and d in ("missing", "skip"):
        return "removed"
    if a == "missing" and c == d == "pass":
        return "already_passed"
    if (a, b, c, d) in (
        ("pass", "pass", "pass", "pass"),
        ("skip", "skip", "skip", "skip"),
    ):
        return "unchanged"
    return "uncertain"


def crosscheck(
    repo: Path | str = ".",
    *,
    base: str = "HEAD",
    candidate: str | None = None,
    target: str = "tests",
    challenge: str | None = None,
    repeat: int = 2,
    timeout: float = 120,
) -> dict:
    """Execute trusted pytest code in fresh copies. Copies are not security sandboxes."""
    root = Path(repo).resolve()
    path = Path(target)
    if not path.parts or path.parts[0] != "tests" or ".." in path.parts:
        raise ValueError("Select tests or a path inside tests/")
    if repeat < 1 or not 0 < timeout < float("inf"):
        raise ValueError("Expected positive repeat and timeout")
    if _git(root, "rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the Git repository root")
    with TemporaryDirectory() as tmp:
        old, new = Path(tmp) / "old", Path(tmp) / "new"
        left = _snapshot(root, base, old)
        right = _snapshot(root, candidate, new)
        pairs = [(old, old), (old, new), (new, old), (new, new)]
        historical = None
        modules = _modules(old) | _modules(new)
        if challenge is not None:
            past = Path(tmp) / "challenge"
            historical = _snapshot(root, challenge, past)
            pairs.extend([(old, past), (new, past)])
            modules.update(_modules(past))
        runs = []
        errors: dict[int, str] = {}
        for i, (suite, code) in enumerate(pairs):
            try:
                runs.append(
                    [_probe(code, suite, path, timeout, modules) for _ in range(repeat)]
                )
            except ValueError as exc:
                errors[i] = f"{suite.name} tests / {code.name} code: {exc}"
                runs.append([])
    ids = sorted({key for cell in runs for trial in cell for key in trial})
    if not ids and errors:
        raise ValueError(next(iter(errors.values())))
    if not ids:
        raise ValueError("No tests collected in either revision")
    rows: list[dict] = []
    for key in ids:
        states = []
        for cell in runs:
            if not cell:
                states.append("error")
                continue
            values = {trial.get(key, "missing") for trial in cell}
            states.append(values.pop() if len(values) == 1 else "unstable")
        finding = classify(*states[:4])
        if challenge and finding == "unchanged" and states[:4] == ["pass"] * 4:
            if states[4:] == ["fail", "pass"]:
                finding = "lost_detection"
            elif states[4:] == ["pass", "fail"]:
                finding = "gained_detection"
            elif any(v not in ("pass", "fail") for v in states[4:]):
                finding = "uncertain"
        rows.append({"test": key, "states": states, "finding": finding})
    counts = dict(Counter(row["finding"] for row in rows))
    flags = sorted(
        set(counts)
        & {
            "lost_detection",
            "lost_check",
            "changed_contract",
            "removed",
            "failing",
            "uncertain",
        }
    )
    green = (
        bool(runs[3])
        and all(trial == runs[3][0] for trial in runs[3])
        and all(
            "pass" in trial.values() and set(trial.values()) <= {"pass", "skip"}
            for trial in runs[3]
        )
    )
    if not green and not flags:
        flags.append("uncertain")
    return {
        "base": left,
        "candidate": right,
        "target": str(path),
        "challenge": historical,
        "errors": list(errors.values()),
        "repeat": repeat,
        "candidate_green": green,
        "counts": counts,
        "flags": flags,
        "rows": rows,
    }


def explain(report: dict) -> str:
    lines = [
        f"Updated suite: {'passed' if report['candidate_green'] else 'no confirmed pass'} | {len(report['rows'])} test IDs | {report['repeat']} run(s) per pairing",
        "Original tests on base/change  |  Updated tests on base/change",
    ]
    if report["challenge"]:
        lines[1] += " | Historical code with original/updated tests"
        outcomes = Counter(
            tuple(row["states"][4:])
            for row in report["rows"]
            if row["states"][:4] == ["pass"] * 4
        )
        lines.append(
            f"Historical assertions for tests passing all four current runs: {outcomes['fail', 'fail']} rejected by both, {outcomes['pass', 'pass']} by neither, {outcomes['fail', 'pass']} only by the original, {outcomes['pass', 'fail']} only by the edit."
        )
    lines.extend(report["errors"])
    for row in report["rows"]:
        if row["finding"] == "unchanged":
            continue
        a, b, c, d, *extra = row["states"]
        suffix = " | " + "/".join(extra) if extra else ""
        lines.extend(
            [f"{row['test']}  {a}/{b} | {c}/{d}{suffix}", LABELS[row["finding"]]]
        )
    if len(lines) == 2:
        lines.append("No test transitions detected. Coverage is unknown.")
    return "\n".join(lines)
