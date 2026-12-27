"""Portable report schema and cohort analysis."""

from collections import Counter, defaultdict
from statistics import mean
from typing import TypedDict


class Evidence(TypedDict):
    step: int
    quote: str


class Finding(TypedDict):
    probability: float
    evidence: list[Evidence]


class Report(TypedDict):
    schema: int
    steps: int
    threshold: float
    calls: list[dict]
    findings: dict[str, Finding]
    flags: list[str]


def _validate(report: Report) -> None:
    if (
        report.get("schema") != 1
        or not isinstance(report.get("flags"), list)
        or "friction" not in report.get("findings", {})
    ):
        raise ValueError("Expected a version 1 AgentUX report")
    if not 0 < report["threshold"] <= 1:
        raise ValueError("Invalid threshold")
    for finding in report["findings"].values():
        p = finding["probability"]
        if type(p) not in (int, float) or not 0 <= p <= 1:
            raise ValueError("Invalid probability")
    expected = {
        k
        for k, v in report["findings"].items()
        if k not in ("recovery", "verified") and v["probability"] >= report["threshold"]
    }
    if set(report["flags"]) != expected:
        raise ValueError("Flags inconsistent with threshold")


def summarize(reports: list[Report]) -> dict:
    """Count each flag once per run. Rates use all supplied runs."""
    if not reports:
        raise ValueError("Expected at least one report")
    for report in reports:
        _validate(report)
    if len({r["threshold"] for r in reports}) > 1:
        raise ValueError("Use the same threshold across runs")
    counts = Counter(
        flag for report in reports for flag in sorted(set(report["flags"]))
    )
    return {
        "runs": len(reports),
        "counts": dict(counts.most_common()),
        "friction_rate": mean("friction" in r["flags"] for r in reports),
    }


def compare(before: Report, after: Report) -> dict:
    """Compare two reports. Skipped questions cannot prove resolution."""
    summarize([before, after])
    old, new = set(before["flags"]), set(after["flags"])
    shared = before["findings"].keys() & after["findings"].keys()
    return {
        "introduced": sorted(new - old),
        "resolved": sorted((old - new) & shared),
        "persistent": sorted(old & new),
        "not_retested": sorted(old - shared),
    }


def matrix(runs: list[tuple[str, str, Report]]) -> dict:
    """Group (agent, task or documentation section, report) observations."""
    groups: dict[str, dict[str, list[Report]]] = defaultdict(lambda: defaultdict(list))
    summarize([report for _, _, report in runs])
    for agent, task, report in runs:
        groups[agent][task].append(report)
    return {
        agent: {task: summarize(reports) for task, reports in tasks.items()}
        for agent, tasks in groups.items()
    }
