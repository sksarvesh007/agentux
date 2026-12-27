"""Compare exact, matched outcomes without inferring task success from a transcript."""

import math
from typing import TypedDict


class Outcome(TypedDict):
    resolved: bool
    cost: float
    api_calls: int


def _totals(items: dict[str, Outcome]) -> dict:
    if not isinstance(items, dict) or not items:
        raise ValueError("Expected a nonempty mapping of task IDs to outcomes")
    for key, row in items.items():
        if not isinstance(key, str) or not key.strip() or not isinstance(row, dict):
            raise ValueError("Expected named task outcomes")
        if type(row.get("resolved")) is not bool:
            raise ValueError(f"{key}: expected a boolean resolved value")
        calls = row.get("api_calls")
        cost = row.get("cost")
        if type(calls) is not int or calls < 0:
            raise ValueError(f"{key}: expected nonnegative integer api_calls")
        if type(cost) not in (float, int) or not math.isfinite(cost) or cost < 0:
            raise ValueError(f"{key}: expected finite nonnegative cost")
    solved = sum(r["resolved"] for r in items.values())
    total = math.fsum(r["cost"] for r in items.values())
    return {
        "resolved": solved,
        "rate": solved / len(items),
        "cost": total,
        "cost_per_solve": total / solved if solved else None,
        "api_calls": sum(r["api_calls"] for r in items.values()),
    }


def paired(before: dict[str, Outcome], after: dict[str, Outcome]) -> dict:
    """Compare matching task IDs. Do not silently exclude missing runs."""
    left, right = _totals(before), _totals(after)
    if before.keys() != after.keys():
        raise ValueError(
            f"Task sets differ: {len(before.keys() - after.keys())} missing, {len(after.keys() - before.keys())} new"
        )
    wins: list[str] = []
    losses: list[str] = []
    for key in sorted(before):
        if before[key]["resolved"] != after[key]["resolved"]:
            (wins if after[key]["resolved"] else losses).append(key)
    return {
        "tasks": len(before),
        "before": left,
        "after": right,
        "gained": wins,
        "lost": losses,
        "both_resolved": left["resolved"] - len(losses),
        "neither_resolved": len(before) - left["resolved"] - len(wins),
        "net_resolved": len(wins) - len(losses),
        "cost_delta": right["cost"] - left["cost"],
        "calls_delta": right["api_calls"] - left["api_calls"],
        "flags": ["regression"] if losses else [],
    }
