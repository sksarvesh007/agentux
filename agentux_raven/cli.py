"""Command line interface."""

import argparse
import json
from pathlib import Path

import httpx

from . import analyze, compare, normalize, summarize


def main():
    parser = argparse.ArgumentParser(prog="agentux-raven")
    parser.add_argument("action", choices=["preview", "analyze", "compare", "summary"])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--threshold", type=float, default=0.7)
    parser.add_argument("--fail-on", help="Comma-separated finding names for CI")
    args = parser.parse_args()
    if args.action != "summary" and len(args.files) != (
        2 if args.action == "compare" else 1
    ):
        parser.error(
            "Expected two reports for compare or one transcript for preview/analyze"
        )
    try:
        data = [f.read_text(encoding="utf8") for f in args.files]
        if args.action == "preview":
            result = normalize(data[0])
        elif args.action == "analyze":
            result = analyze(data[0], threshold=args.threshold)
        elif args.action == "compare":
            result = compare(*map(json.loads, data))
        else:
            result = summarize(list(map(json.loads, data)))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.fail_on:
            flags = (
                result.get("flags", result.get("introduced", result.get("counts", [])))
                if isinstance(result, dict)
                else []
            )
            if set(args.fail_on.split(",")) & set(flags):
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
