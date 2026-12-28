"""Create a portable, offline dashboard and run studies from the command line."""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

from .choice import Task, cli_agent, iter_study, metrics, review_reason
from .formats import _clean
from .http_study import EXAMPLES, PRODUCTS, TASKS, verify


def _asset(name: str) -> str:
    base = Path(__file__).parent
    path = base / name
    if not path.exists():
        path = base.parent / "docs" / name
    return path.read_text(encoding="utf8")


def dashboard(data: dict) -> str:
    """Embed results, never execute agent-generated HTML or script."""
    encoded = json.dumps(_clean(data), ensure_ascii=True, allow_nan=False).replace(
        "<", "\\u003c"
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>AgentUX · Product choices</title><style>body{{max-width:1120px;margin:auto;padding:4%;color:#141823;font:16px/1.5 system-ui}}
{_asset("study.css")}</style></head><body><h1>AgentUX · Product choices</h1>
<div id="choices"></div><script id="studyData" type="application/json">{encoded}</script>
<script>{_asset("study.js")}</script></body></html>"""


def write_report(folder: Path, data: dict) -> None:
    for name, text in [
        ("results.json", json.dumps(_clean(data), indent=2, allow_nan=False)),
        ("index.html", dashboard(data)),
    ]:
        path = folder / name
        temp = path.with_suffix(".tmp")
        temp.write_text(text, encoding="utf8")
        temp.replace(path)


def run_cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="agentux-kit study",
        description="Measure product choices with your signed-in coding CLIs. Runs may use paid credits. Use only trusted prompts.",
    )
    parser.add_argument(
        "--agent",
        choices=["codex", "claude", "agy"],
        action="append",
        help="Repeat for multiple CLIs. Default: codex",
    )
    parser.add_argument(
        "--product", action="append", help="Repeat to define a custom shortlist"
    )
    parser.add_argument(
        "--task", action="append", help="Repeat for custom prompts. Use with --product."
    )
    parser.add_argument(
        "--example", action="append", help="Custom comparison in the form LABEL=TEXT"
    )
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--out", type=Path, default=Path("agentux-study"))
    parser.add_argument(
        "--outage",
        action="store_true",
        help="Block first choice in a separate HTTP experiment",
    )
    parser.add_argument(
        "--examples",
        action="store_true",
        help="Add both SDK example conditions to the HTTP study",
    )
    parser.add_argument(
        "--raven",
        action="store_true",
        help="Send scrubbed stated reasons to OpenRouter for Raven-1 labels",
    )
    parser.add_argument(
        "--plan", action="store_true", help="Print trial count without calling agents"
    )
    args = parser.parse_args(argv)
    agents = {a: cli_agent(a) for a in args.agent or ["codex"]}
    if min(args.repeats, args.attempts) < 1:
        parser.error("Use positive repeat and attempt counts")
    if args.outage and (args.examples or args.attempts < 2):
        parser.error("Use --outage alone and allow retries")
    conditions = {"neutral": ""}
    if args.task or args.product or args.example:
        if (
            not args.task
            or not args.product
            or len({p.strip().casefold() for p in args.product}) < 2
            or args.examples
            or args.outage
        ):
            parser.error(
                "Supply --task and at least two distinct --product options. Custom prompts use --example LABEL=TEXT."
            )
        products = args.product
        tasks = [Task(f"Task {i}", t) for i, t in enumerate(args.task, 1)]
        for example in args.example or []:
            key, sep, value = example.partition("=")
            if (
                not key.strip()
                or not sep
                or not value.strip()
                or key in conditions
                or key == "__blocked"
            ):
                parser.error("Use a unique LABEL=TEXT")
            conditions[key] = value
        validator = None
    else:
        tasks = TASKS
        products = PRODUCTS
        validator = verify
        if args.examples:
            conditions = EXAMPLES
    if (
        any(not t.prompt.strip() for t in tasks)
        or any(not p.strip() for p in products)
        or len({p.strip().casefold() for p in products}) != len(products)
    ):
        parser.error("Please supply unique products and nonempty tasks")
    n = len(tasks) * len(agents) * args.repeats * len(conditions)
    budget = n * (args.attempts if validator else 1)
    print(
        f"{n} trials, up to {budget} coding agent calls and {budget if args.raven else 0} Raven-1 calls."
    )
    if args.plan:
        return 0
    if args.raven and not os.environ.get("OPENROUTER_API_KEY"):
        parser.error("Set OPENROUTER_API_KEY or omit --raven")
    try:
        args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    except OSError as exc:
        parser.error(f"Use a new output folder: {exc}")
    rows: list[dict] = []
    data = {
        "schema": 1,
        "products": products,
        "conditions": conditions,
        "tasks": {t.name: t.prompt for t in tasks},
        "runs": rows,
        "planned": n,
        "seed": args.seed,
        "verification": "Local HTTP request" if validator else "Unverified submissions",
    }
    for row in iter_study(
        tasks,
        products,
        agents,
        validator,
        conditions=conditions,
        attempts=args.attempts,
        repeats=args.repeats,
        seed=args.seed,
        outage=args.outage,
    ):
        rows.append(row)
        if args.raven:
            for step in row["attempts"]:
                if step.get("reason"):
                    try:
                        step["review"] = review_reason(step["reason"])
                    except (httpx.HTTPError, ValueError):
                        step["review_error"] = True
                        print(
                            "Reason review unavailable. Keeping observed choices.",
                            file=sys.stderr,
                        )
        write_report(args.out, data)
        print(
            f"{len(rows)}/{n} {row['agent']} {row['task']} {row['condition']} {row['attempts'][-1]['status']}",
            flush=True,
        )
    for name in conditions:
        cohort = metrics([r for r in rows if r["condition"] == name])
        print(
            name,
            "first choices:",
            ", ".join(
                f"{p} {v['first']}/{cohort['trials']}"
                for p, v in cohort["products"].items()
            ),
        )
    print("Report:", (args.out / "index.html").resolve())
    return int(
        any(r["attempts"][-1]["status"] in ("runner_error", "no_choice") for r in rows)
    )
