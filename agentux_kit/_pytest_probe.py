"""Run in the target interpreter. Keep the controller free of project imports."""

import json
import sys
from pathlib import Path

import pytest

results: dict[str, str] = {}
collected: set[str] = set()


def pytest_collection_finish(session):
    for item in session.items:
        if item.nodeid in collected:
            raise ValueError("Duplicate node ID")
        collected.add(item.nodeid)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    key = item.nodeid
    if report.failed:
        assertion = (
            call.when == "call"
            and call.excinfo
            and call.excinfo.errisinstance(AssertionError)
        )
        results[key] = (
            "fail" if assertion and not hasattr(report, "wasxfail") else "error"
        )
    elif report.skipped or hasattr(report, "wasxfail"):
        results[key] = "skip"
    elif call.when == "call" and report.passed:
        results[key] = "pass"


if __name__ == "__main__":
    root = Path.cwd()
    sys.path[:0] = [str(root / "src"), str(root)]
    status = pytest.main(
        [
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            "--rootdir",
            str(root),
            sys.argv[1],
        ],
        plugins=[sys.modules[__name__]],
    )
    local_names = set(json.loads(Path(sys.argv[3]).read_text(encoding="utf8")))
    for name, mod in list(sys.modules.items()):
        if name.partition(".")[0] not in local_names:
            continue
        source = getattr(mod, "__file__", None)
        if source and not Path(source).resolve().is_relative_to(root):
            print("Import outside snapshot:", name)
            sys.exit(4)
    if status in (0, 1, 5) and collected == results.keys():
        Path(sys.argv[2]).write_text(json.dumps(results), encoding="utf8")
    sys.exit(status)
