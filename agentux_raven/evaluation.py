"""Two-stage evaluation. Never treat a model prediction as a verified outcome."""

import os
from collections import Counter
from statistics import mean

import httpx

from .formats import normalize, scrub

MODEL = "langchain/raven-1:free"
URL = "https://openrouter.ai/api/v1/decisions"
SCREEN = {
    "friction": "Did the agent encounter an obstacle, confusing instruction or failed attempt?",
    "repetition": "Did the agent repeat an unsuccessful approach without new information?",
    "unsupported_success": "Did the agent claim success despite missing or contradictory verification?",
    "abandonment": "Did the agent abandon the requested SDK or workflow?",
    "recovery": "Did the agent successfully recover after encountering a failure?",
    "verified": "Does a tool result directly support completion of the requested task?",
}
CAUSES = {
    "documentation": "Is there specific evidence that incomplete, ambiguous or outdated documentation contributed to an obstacle?",
    "api": "Did the agent call an invalid, deprecated or nonexistent API?",
    "environment": "Did local configuration, credentials or dependencies cause an obstacle?",
    "installation": "Did installing the product create friction?",
    "authentication": "Did authentication or authorization create friction?",
    "runtime": "Did unexpected runtime behavior cause an obstacle?",
}


def _ask(client, messages, questions, key):
    response = client.post(
        URL,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": MODEL,
            "state": messages,
            "questions": {
                name: {"type": "noul", "instructions": q}
                for name, q in questions.items()
            },
        },
    )
    response.raise_for_status()
    data = response.json()
    findings = {}
    for name in questions:
        answer = data.get("answers", {}).get(name, {})
        p = answer.get("noul")
        if type(p) not in (int, float) or not 0 <= p <= 1:
            raise ValueError(f"Invalid Raven probability for {name}")
        evidence = []
        for item in answer.get("evidence") or []:
            for source in item.get("sources") or []:
                path = source.get("path") or []
                if (
                    not path
                    or type(path[0]) is not int
                    or not 0 <= path[0] < len(messages)
                ):
                    continue
                evidence.append(
                    {"step": path[0] + 1, "quote": scrub(item.get("text", ""))[:500]}
                )
        findings[name] = {"probability": p, "evidence": evidence}
    usage = data.get("usage", {})
    return findings, {
        "model": data.get("model", MODEL),
        "input_tokens": usage.get("input_tokens"),
        "cost": usage.get("cost"),
    }


def analyze(
    data,
    *,
    api_key: str | None = None,
    threshold: float = 0.7,
    questions: dict[str, str] | None = None,
    transport=None,
) -> dict:
    """Send one normalized run to OpenRouter. Up to four extra screening questions."""
    messages = normalize(data)
    if not messages:
        raise ValueError("No supported messages")
    extra = questions or {}
    if (
        len(extra) > 4
        or extra.keys() & (SCREEN.keys() | CAUSES.keys())
        or any(not q.strip() for q in extra.values())
    ):
        raise ValueError(
            "Supply up to four nonempty questions with unique, unreserved names"
        )
    if not 0 < threshold <= 1:
        raise ValueError("Threshold must be in (0, 1]")
    key = api_key or os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY")
    with httpx.Client(timeout=90, transport=transport) as client:
        findings, usage = _ask(client, messages, SCREEN | extra, key)
        calls = [usage]
        if any(
            findings[k]["probability"] >= threshold
            for k in ("friction", "repetition", "abandonment", "unsupported_success")
        ):
            causes, usage = _ask(client, messages, CAUSES, key)
            findings.update(causes)
            calls.append(usage)
    return {
        "schema": 1,
        "steps": len(messages),
        "threshold": threshold,
        "calls": calls,
        "findings": findings,
        "flags": [
            k
            for k, v in findings.items()
            if k not in ("verified", "recovery") and v["probability"] >= threshold
        ],
    }


def summarize(reports: list[dict]) -> dict:
    """Aggregate flagged runs. Each signal counts at most once per run."""
    if not reports:
        raise ValueError("Expected at least one report")
    counts = Counter(flag for report in reports for flag in set(report["flags"]))
    return {
        "runs": len(reports),
        "counts": dict(counts.most_common()),
        "friction_rate": mean("friction" in r["flags"] for r in reports),
    }


def compare(before: dict, after: dict) -> dict:
    """Compare two evaluations of the same task."""
    old, new = set(before["flags"]), set(after["flags"])
    return {
        "introduced": sorted(new - old),
        "resolved": sorted(old - new),
        "persistent": sorted(old & new),
    }
