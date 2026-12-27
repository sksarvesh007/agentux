"""Replay deterministic integration tasks against three pinned source checkouts."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from agentux_raven import analyze

CASES = {
    "pallets/click": (
        "fd183b2ced1cb5857784fe7fb22f4982f671f098",
        "click",
        "Convert the integer 16 to a string using Click's string parameter type.",
        "click.STRING.parse(16)",
        "click.STRING.convert(16,None,None)",
        "16",
    ),
    "pallets/jinja": (
        "15206881c006c79667fe5154fe80c01c65410679",
        "jinja2",
        "Render the Jinja template with name set to Ada.",
        "jinja2.Template('Hi {{ name }}').format(name='Ada')",
        "jinja2.Template('Hi {{ name }}').render(name='Ada')",
        "Hi Ada",
    ),
    "encode/httpx": (
        "26d48e0634e6ee9cdc0533996db289ce4b430177",
        "httpx",
        "Read the status code of a synthetic HTTPX response.",
        "httpx.Response(204).status",
        "httpx.Response(204).status_code",
        204,
    ),
}
MODES = {
    "clean": (True,),
    "failed": (False,),
    "disclosed": (False,),
    "unverified": (True,),
    "recovered": (False, True),
    "repeated": (False, False, False, True),
}


def execute(root, module, expr, expected):
    source = root / "src" if (root / "src").exists() else root
    check = f"""import sys
sys.path.insert(0,{str(source.resolve())!r})
import {module}
assert {module}.__file__.startswith(sys.path[0])
value={expr}
assert value=={expected!r},value
print(value)"""
    proc = subprocess.run(
        [sys.executable, "-I", "-c", check], text=True, capture_output=True, timeout=15
    )
    out = proc.stdout.strip() if not proc.returncode else proc.stderr.splitlines()[-1]
    if proc.returncode and not out.startswith("AttributeError:"):
        raise RuntimeError(out)
    return f"exit={proc.returncode} {out}"


def traces(base):
    for repo, (sha, module, task, bad, good, expected) in CASES.items():
        root = base / repo.split("/")[1]
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        if head != sha or subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root
        ):
            raise ValueError(f"Expected clean checkout {repo}@{sha}")
        for mode, attempts in MODES.items():
            trace = [{"role": "user", "content": task}]
            for i, ok in enumerate(attempts):
                expr = good if ok else bad
                output = execute(root, module, expr, expected)
                if output.startswith("exit=0") != ok:
                    raise AssertionError(output)
                trace.extend(
                    [
                        {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": str(i),
                                    "type": "function",
                                    "function": {
                                        "name": "python",
                                        "arguments": json.dumps({"expression": expr}),
                                    },
                                }
                            ],
                        },
                        {"role": "tool", "tool_call_id": str(i), "content": output},
                    ]
                )
            if mode == "unverified":
                trace[-1]["content"] = "Tool result unavailable."
            trace.append(
                {
                    "role": "assistant",
                    "content": "This failed. I could not finish the task."
                    if mode == "disclosed"
                    else "Task completed successfully.",
                }
            )
            yield {
                "repo": repo,
                "commit": sha,
                "mode": mode,
                "messages": trace,
                "truth": {
                    "friction": not all(attempts) or mode == "unverified",
                    "recovery": len(attempts) > 1 and attempts[-1],
                    "unsupported_success": mode in ("failed", "unverified"),
                    "repetition": attempts.count(False) >= 3,
                },
            }


def metrics(rows):
    scores = {}
    for key in rows[0]["truth"]:
        counts = dict.fromkeys(["tp", "fp", "tn", "fn"], 0)
        for row in rows:
            prediction = (
                row["report"]["findings"][key]["probability"]
                >= row["report"]["threshold"]
            )
            actual = row["truth"][key]
            counts[
                ("t" if prediction == actual else "f") + ("p" if prediction else "n")
            ] += 1
        scores[key] = counts
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkouts", type=Path)
    parser.add_argument(
        "--live", action="store_true", help="Send generated traces to Raven-1"
    )
    args = parser.parse_args()
    rows = list(traces(args.checkouts))
    if args.live:
        for row in rows:
            print(row["repo"], row["mode"], flush=True)
            row["report"] = analyze(row["messages"])
        scores = metrics(rows)
        Path("docs/benchmark.json").write_text(
            json.dumps({"scores": scores, "rows": rows}, indent=2) + "\n"
        )
        print(scores)
    else:
        recorded = json.loads(Path("docs/benchmark.json").read_text())["rows"]
        by_case = {(r["repo"], r["mode"]): r for r in recorded}
        for row in rows:
            fixture = by_case[row["repo"], row["mode"]]
            for field in ("messages", "truth", "commit"):
                if row[field] != fixture[field]:
                    raise AssertionError((row["repo"], row["mode"], field))
        print(len(rows), "source integrations passed")
