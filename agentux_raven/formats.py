"""Translate common transcript exports into OpenAI messages."""

import json
import re

_SECRET = re.compile(
    r"""(?i)(\b(?:authorization|x-api-key|api[_-]?key|token|password|secret|[\w]+_(?:token|key|secret))["']?\s*[:=]\s*["']?(?:bearer\s+|basic\s+)?)[^\s"',;}\]]+"""
)
_TOKEN = re.compile(
    r"\b(?:sk-[\w-]{16,}|gh[pousr]_[\w]{20,}|github_pat_\w{20,}|xox[baprs]-[\w-]{12,}|AKIA[A-Z0-9]{16})\b"
)
_PRIVATE = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----", re.S
)


def scrub(text: str) -> str:
    """Best effort only. Inspect before sharing."""
    text = _PRIVATE.sub("[REDACTED]", text)
    return _TOKEN.sub("[REDACTED]", _SECRET.sub(r"\1[REDACTED]", text))


def _clean(value):
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if _SECRET.match(f"{k}=value") else _clean(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return scrub(value) if isinstance(value, str) else value


def _args(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return scrub(value)
    return json.dumps(_clean(value), ensure_ascii=False)


def _call(block, index):
    fn = block.get("function", block)
    return {
        "type": "function",
        "id": str(
            block.get("call_id") or block.get("callID") or block.get("id") or index
        ),
        "function": {
            "name": scrub(fn.get("name") or block.get("tool") or "tool"),
            "arguments": _args(
                fn.get(
                    "arguments",
                    fn.get("input", block.get("state", {}).get("input", {})),
                )
            ),
        },
    }


def _text(value):
    if isinstance(value, list):
        return "\n".join(filter(None, map(_text, value)))
    if isinstance(value, dict):
        if value.get("type") in {
            "thinking",
            "reasoning",
            "redacted_thinking",
            "tool_result",
            "tool_use",
            "tool",
        }:
            return ""
        return _text(value.get("text", value.get("content", "")))
    return scrub(str(value)) if value is not None else ""


def normalize(data: str | list | dict) -> list[dict]:
    """Accept JSON, JSONL, or decoded messages. Skip metadata and reasoning."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            data = [json.loads(line) for line in data.splitlines() if line.strip()]
    if isinstance(data, dict):
        data = data.get("messages", [data])
    if not isinstance(data, list):
        raise ValueError("Expected a message list")
    out: list[dict] = []
    for row in data:
        if not isinstance(row, dict):
            raise ValueError("Expected message objects")
        if row.get("type") == "event_msg":
            continue
        msg = (
            row.get("payload")
            if row.get("type") == "response_item"
            else row.get("message", row)
        )
        if not isinstance(msg, dict):
            continue
        role = msg.get("role") or msg.get("info", {}).get("role") or row.get("type")
        if msg.get("type") == "function_call":
            out.append({"role": "assistant", "tool_calls": [_call(msg, len(out))]})
            continue
        if msg.get("type") == "function_call_output":
            role = "tool"
        if role == "tool":
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": str(
                        msg.get("tool_call_id") or msg.get("call_id") or len(out)
                    ),
                    "content": _text(msg.get("output", msg.get("content"))),
                }
            )
            continue
        if role not in ("assistant", "user", "system", "developer"):
            continue
        parts = msg.get("parts", msg.get("content", ""))
        calls = [_call(c, i) for i, c in enumerate(msg.get("tool_calls") or [])]
        results = []
        if isinstance(parts, list):
            for block in parts:
                if not isinstance(block, dict):
                    continue
                kind = block.get("type")
                if kind in ("tool_use", "tool"):
                    calls.append(_call(block, len(out) + len(calls)))
                if kind in ("tool_result", "tool"):
                    state = block.get("state", {})
                    results.append(
                        {
                            "role": "tool",
                            "tool_call_id": str(
                                block.get("tool_use_id")
                                or block.get("callID")
                                or len(out)
                            ),
                            "content": _text(
                                block.get(
                                    "content", state.get("output", state.get("error"))
                                )
                            ),
                        }
                    )
        content = _text(parts)
        if role == "user":
            out.extend(results)
        if content or calls:
            item = {"role": role, "content": content}
            if calls:
                item["tool_calls"] = calls
            out.append(item)
        if role != "user":
            out.extend(results)
    return _clean(out)
