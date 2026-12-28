"""Command line interface."""

import argparse
import json
import sys
from pathlib import Path

import httpx

from . import analyze, audit, compare, normalize, paired, summarize
from .crosscheck import LABELS, crosscheck, explain
from .discovery import discover
from .local import interactive


def _crosscheck(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="agentux-kit crosscheck",
        description="Run old and new pytest tests against both versions. Only run trusted code. Temporary copies have your user permissions.",
    )
    parser.add_argument(
        "--challenge",
        help="Git revision with a historical bug. Try both test versions on it.",
    )
    parser.add_argument("--base", default="HEAD", help="Original Git revision")
    parser.add_argument("--candidate", help="Updated revision (default: working tree)")
    parser.add_argument(
        "--target", default="tests", help="Directory or test file under tests/"
    )
    parser.add_argument("--repeat", type=int, default=2, help="Runs per pairing")
    parser.add_argument(
        "--timeout", type=float, default=120, help="Seconds per pytest invocation"
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable result")
    parser.add_argument(
        "--fail-on", help="Comma-separated findings, or 'review' for all review flags"
    )
    args = parser.parse_args(argv)
    selected = {s.strip() for s in args.fail_on.split(",")} if args.fail_on else set()
    if selected - (set(LABELS) | {"review"}):
        parser.error("Unknown finding. Choose review or " + ", ".join(LABELS))
    try:
        report = crosscheck(
            base=args.base,
            challenge=args.challenge,
            candidate=args.candidate,
            target=args.target,
            repeat=args.repeat,
            timeout=args.timeout,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.json else explain(report))
    if report["errors"]:
        return 2
    if "review" in selected and report["flags"]:
        return 1
    return int(bool(selected & (report["counts"].keys() | set(report["flags"]))))


def main():
    if sys.argv[1:2] == ["study"]:
        from .study_report import run_cli

        return run_cli(sys.argv[2:])
    if sys.argv[1:2] == ["crosscheck"]:
        return _crosscheck(sys.argv[2:])
    parser = argparse.ArgumentParser(
        prog="agentux-kit",
        epilog="Use agentux-kit study --help for product choices or agentux-kit crosscheck --help for pytest replay.",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="pick",
        choices=[
            "audit",
            "paired",
            "pick",
            "sessions",
            "preview",
            "analyze",
            "compare",
            "summary",
        ],
    )
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--threshold", type=float, default=0.7)
    parser.add_argument("--fail-on", help="Comma-separated finding names for CI")
    parser.add_argument("--project", type=Path, help="Exact session working directory")
    parser.add_argument(
        "--no-open", action="store_true", help="Skip launching local HTML"
    )
    args = parser.parse_args()
    if args.action in ("pick", "sessions"):
        if args.files or args.fail_on:
            parser.error("Use analyze for explicit files and CI gates")
        if args.action == "sessions":
            print(
                json.dumps(
                    [
                        {"agent": s.agent, "path": str(s.path), "modified": s.modified}
                        for s in discover(args.project)
                    ],
                    indent=2,
                )
            )
            return 0
        try:
            return interactive(
                args.project, args.threshold, open_browser=not args.no_open
            )
        except (OSError, ValueError, EOFError, httpx.HTTPError) as exc:
            parser.error(str(exc))
    if args.project or args.no_open:
        parser.error("Use --project or --no-open with the picker")
    if args.action == "audit" and not args.files:
        sessions = discover()
        if not sessions:
            parser.error("No matching local sessions")
        args.files = [sessions[0].path]
    if not args.files:
        parser.error("Missing input")

    if args.action != "summary" and len(args.files) != (
        2 if args.action in ("compare", "paired") else 1
    ):
        parser.error(
            "Expected two files for paired or compare, one for transcript operations"
        )
    try:
        result: object
        data = [f.read_text(encoding="utf8") for f in args.files]
        if args.action == "audit":
            result = audit(data[0])
        elif args.action == "paired":
            result = paired(*map(json.loads, data))
        elif args.action == "preview":
            result = normalize(data[0])
        elif args.action == "analyze":
            result = analyze(data[0], threshold=args.threshold)
        elif args.action == "compare":
            result = compare(*map(json.loads, data))
        else:
            result = summarize(list(map(json.loads, data)))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.fail_on:
            flags: set[str] = set()
            if isinstance(result, dict):
                for field in ("flags", "introduced", "counts"):
                    if field in result:
                        flags.update(result[field])
            if {name.strip() for name in args.fail_on.split(",")} & flags:
                return 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        httpx.HTTPError,
    ) as exc:
        parser.error(str(exc))
