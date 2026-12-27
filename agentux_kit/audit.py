"""Count observable tool events locally. No transcript text is returned."""

import json
import re

from .formats import normalize

_EXIT = re.compile(
    r"(?im)^\s*(?:exit(?:ed with code| code)?|process exited with code|returncode)\s*[=:]?\s*(-?\d+)\b"
)


def audit(data: str | list | dict) -> dict:
    """Link tool calls to explicit exit statuses and exact consecutive retries."""
    messages = normalize(data)
    if not messages:
        raise ValueError("No supported messages")
    tools: dict[str, dict[str, int]] = {}
    pending: dict[str, tuple[str, int]] = {}
    failures = []
    retries = []
    previous = None
    unmatched = 0
    for step, msg in enumerate(messages, 1):
        if msg["role"] == "user":
            previous = None
        for call in msg.get("tool_calls", []):
            name = call["function"]["name"]
            args = call["function"]["arguments"]
            try:
                args = json.dumps(json.loads(args), sort_keys=True)
            except ValueError:
                pass
            counts = tools.setdefault(
                name, dict(calls=0, passed=0, failed=0, unknown=0)
            )
            counts["calls"] += 1
            counts["unknown"] += 1
            if previous == (name, args):
                retries.append(step)
            previous = (name, args)
            pending[call["id"]] = (name, step)
        if msg["role"] == "tool":
            event = pending.pop(msg["tool_call_id"], None)
            if not event:
                unmatched += 1
                continue
            name, source = event
            status = _EXIT.search(msg["content"])
            if status:
                code = int(status[1])
                tools[name]["unknown"] -= 1
                tools[name]["failed" if code else "passed"] += 1
                if code:
                    failures.append(
                        {
                            "tool": name,
                            "call_step": source,
                            "result_step": step,
                            "exit": code,
                        }
                    )
    flags = []
    if retries:
        flags.append("repeated_call")
    if failures:
        flags.append("tool_error")
    return {
        "steps": len(messages),
        "tools": tools,
        "failures": failures,
        "repeat_steps": retries,
        "unmatched_results": unmatched,
        "flags": flags,
    }
