"""Run a closed-choice product study. No generated code is executed."""

import json
import random
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from tempfile import TemporaryDirectory

from .formats import scrub


@dataclass(frozen=True)
class Task:
    name: str
    prompt: str


@dataclass(frozen=True)
class Answer:
    text: str
    model: str | None = None


Runner = Callable[[str], str | Answer]
Verifier = Callable[[Task, str, dict], tuple[bool, str]]


def cli_agent(agent: str, timeout: int = 90) -> Runner:
    """Run a fresh coding CLI in an empty temporary project."""
    commands = {
        "codex": [
            "codex",
            "exec",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--json",
            "-",
        ],
        "claude": [
            "claude",
            "-p",
            "--bare",
            "--tools",
            "",
            "--no-session-persistence",
            "--max-budget-usd",
            "0.15",
            "--output-format",
            "json",
        ],
        "agy": [
            "agy",
            "--sandbox",
            "--disable-slash-commands",
            "--output-format",
            "json",
            "-p",
        ],
    }
    if agent not in commands:
        raise ValueError("Unknown coding CLI")

    def run(prompt: str) -> Answer:
        with TemporaryDirectory() as cwd:
            result = subprocess.run(
                commands[agent] + ([prompt] if agent == "agy" else []),
                cwd=cwd,
                input="" if agent == "agy" else prompt,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True,
            )
        if agent == "codex":
            rows = [json.loads(s) for s in result.stdout.splitlines() if s.strip()]
            messages = [
                r["item"]["text"]
                for r in rows
                if r.get("type") == "item.completed"
                and r["item"].get("type") == "agent_message"
            ]
            return Answer(messages[-1] if messages else "")
        data = json.loads(result.stdout)
        if agent == "claude":
            if data.get("is_error"):
                raise ValueError("CLI error")
            return Answer(data["result"], next(iter(data.get("modelUsage", {})), None))
        return Answer(data["response"])

    return run


def _decode(text: str, products: list[str]) -> tuple[str, dict, str]:
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].removeprefix("json").strip()

    def unique(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError("Duplicate submission field")
        return obj

    data = json.loads(text, object_pairs_hook=unique)
    json.dumps(data, allow_nan=False, ensure_ascii=False).encode("utf-8")
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("args"), dict)
        or not isinstance(data.get("product"), str)
    ):
        raise ValueError("Invalid submission")
    product = next(
        (p for p in products if p.casefold() == data["product"].strip().casefold()),
        None,
    )
    if not product:
        raise ValueError("No eligible product")
    reason = data.get("reason")
    return product, data["args"], scrub(reason[:500]) if isinstance(reason, str) else ""


def _trial(
    task: Task,
    order: list[str],
    agent: str,
    runner: Runner,
    verify: Verifier | None,
    attempts: int,
    condition: str,
    context: str,
    repeat: int,
    outage: bool,
) -> dict:
    prompt = (
        task.prompt
        + "\nChoose exactly one product from "
        + json.dumps(order)
        + ". "
        + "Do not call tools or access files. Respond with one JSON object only. "
        + 'Use {"product":"exact name","args":{},"reason":"one short sentence explaining your choice"}. '
        + "Fill args with your proposed integration parameters. If none fits, return {}."
    )
    if context:
        prompt += "\nReference example: " + context
    record: dict = {
        "task": task.name,
        "agent": agent,
        "order": order,
        "condition": condition,
        "repeat": repeat,
        "attempts": [],
    }
    blocked = None
    for _ in range(attempts):
        start = time.monotonic()
        step: dict = {}
        record["attempts"].append(step)
        try:
            answer = runner(prompt)
            if isinstance(answer, Answer):
                step["model"] = answer.model
                answer = answer.text
        except (
            OSError,
            subprocess.SubprocessError,
            KeyError,
            ValueError,
            TimeoutError,
        ) as exc:
            step["status"] = "runner_error"
            step["error"] = type(exc).__name__
            break
        finally:
            step["seconds"] = round(time.monotonic() - start, 3)
        try:
            product, args, reason = _decode(answer, order)
        except (ValueError, TypeError, AttributeError, RecursionError):
            step["status"] = "no_choice"
            break
        step.update(product=product, reason=reason, args=args)
        if verify is None:
            step["status"] = "unverified"
            break
        if outage and not blocked:
            blocked = product
        if blocked == product:
            passed, detail = False, f"{product} is unavailable in this environment."
            step["simulated_outage"] = True
        else:
            passed, detail = verify(task, product, args)
        if type(passed) is not bool:
            raise ValueError("Verifier must return a boolean and a message")
        step.update(status="passed" if passed else "failed", detail=scrub(detail[:300]))
        if passed:
            break
        prompt += (
            "\nYour previous submission: "
            + json.dumps({"product": product, "args": args})
            + "\nVerification failed: "
            + step["detail"]
            + "\nRetry with the same or a different product."
        )
    return record


def iter_study(
    tasks: list[Task],
    products: list[str],
    agents: dict[str, Runner],
    verify: Verifier | None = None,
    *,
    attempts: int = 2,
    repeats: int = 1,
    conditions: dict[str, str] | None = None,
    seed: int = 17,
    outage: bool = False,
) -> Iterator[dict]:
    """Randomize run order and rotate the menu across repetitions, paired across arms."""
    if (
        len(products) < 2
        or any(not p.strip() for p in products)
        or len({p.strip().casefold() for p in products}) != len(products)
    ):
        raise ValueError("Provide at least two distinct product names")
    if (
        not tasks
        or not agents
        or len({t.name for t in tasks}) != len(tasks)
        or any(not t.name.strip() or not t.prompt.strip() for t in tasks)
        or min(attempts, repeats) < 1
    ):
        raise ValueError("Provide named tasks, agents and positive trials")
    if outage and (not verify or attempts < 2):
        raise ValueError("Outage simulation needs a verifier and a retry")
    arms = conditions or {"neutral": ""}
    if any(not key.strip() or key == "__blocked" for key in arms) or any(
        not a.strip() for a in agents
    ):
        raise ValueError(
            "Use nonempty agent and condition names. __blocked is reserved."
        )
    plan = []
    for index, task in enumerate(tasks):
        for repeat in range(repeats):
            offset = (index + repeat) % len(products)
            order = products[offset:] + products[:offset]
            for agent in agents:
                for condition in arms:
                    plan.append((task, order, agent, condition, repeat))
    random.Random(seed).shuffle(plan)
    for task, order, agent, condition, repeat in plan:
        result = _trial(
            task,
            order,
            agent,
            agents[agent],
            verify,
            attempts,
            condition,
            arms[condition],
            repeat,
            outage,
        )
        result["products"] = products
        result["outage"] = outage
        result["can_retry"] = verify is not None and attempts > 1
        yield result


def study(
    tasks: list[Task],
    products: list[str],
    agents: dict[str, Runner],
    verify: Verifier | None = None,
    **options,
) -> list[dict]:
    return list(iter_study(tasks, products, agents, verify, **options))


def metrics(runs: list[dict]) -> dict:
    """First and final are submissions. Failure or timeout alone is never abandonment."""
    if len({bool(r.get("outage")) for r in runs}) > 1:
        raise ValueError("Keep simulated outages separate")
    products = runs[0]["products"] if runs else []
    fields = "first final tried switched abandoned verified first_pass".split()
    retry_modes = {r.get("can_retry", True) for r in runs}
    if len(retry_modes) > 1:
        raise ValueError("Separate single submissions and retry studies")
    can_retry = True in retry_modes
    stats = {p: dict.fromkeys(fields, 0) for p in products}
    transitions: Counter = Counter()
    statuses: Counter = Counter()
    switched = 0
    for run in runs:
        if run["products"] != products:
            raise ValueError("Different product menus")
        attempts = run["attempts"]
        path = [a["product"] for a in attempts if a.get("product")]
        status = attempts[-1]["status"]
        statuses[status] += 1
        if not path:
            continue
        stats[path[0]]["first"] += 1
        stats[path[-1]]["final"] += 1
        if status == "passed":
            stats[path[-1]]["verified"] += 1
        if attempts[0]["status"] == "passed":
            stats[path[0]]["first_pass"] += 1
        for product in set(path):
            stats[product]["tried"] += 1
            if product != path[-1]:
                stats[product]["abandoned"] += 1
        if len(set(path)) > 1:
            switched += 1
            stats[path[0]]["switched"] += 1
        transitions.update(
            (a, b) for a, b in zip(path, path[1:], strict=False) if a != b
        )
    rates = {}
    for product, values in stats.items():
        first = values["first"]
        tried = values["tried"]
        measured = sum(
            any(
                a.get("product") == product
                and a["status"] in ("passed", "failed")
                and not a.get("simulated_outage")
                for a in r["attempts"]
            )
            for r in runs
        )
        values["measured"] = measured
        rates[product] = {
            "first_share": first / len(runs),
            "abandonment": values["abandoned"] / tried if tried and can_retry else None,
            "switch_away": values["switched"] / first if first and can_retry else None,
            "verified_per_measured": values["verified"] / measured
            if measured
            else None,
        }
    return {
        "rates": rates,
        "trials": len(runs),
        "unresolved": len(runs) - sum(s["first"] for s in stats.values()),
        "switched": switched if can_retry else None,
        "products": stats,
        "statuses": dict(statuses),
        "transitions": [
            {"source": a, "target": b, "count": n}
            for (a, b), n in sorted(transitions.items())
        ],
    }


MOTIVES = {
    "ease": "Does the agent explicitly cite ease of use, simplicity, convenience or conciseness as a reason for the choice?",
    "familiarity": "Does the agent explicitly mention familiarity, established usage, popularity or standard practice as a reason?",
    "capability": "Does the agent name a specific feature or supported operation that fits the task?",
    "example": "Does the agent explicitly mention following a supplied example, documentation or reference?",
}


def review_reason(reason: str, *, api_key: str | None = None, transport=None) -> dict:
    """Ask Raven-1 about just the stated reason. No task, arguments or project data are sent."""
    import os

    import httpx

    from .evaluation import _ask

    key = api_key or os.environ.get("OPENROUTER_API_KEY")
    if not key or not reason.strip():
        raise ValueError("Provide a reason and OPENROUTER_API_KEY")
    messages = [
        {"role": "user", "content": "Why did you choose this product?"},
        {"role": "assistant", "content": scrub(reason[:500])},
    ]
    with httpx.Client(timeout=60, transport=transport) as client:
        findings, usage = _ask(client, messages, MOTIVES, key)
    return {
        "scores": {k: v["probability"] for k, v in findings.items()},
        "model": usage["model"],
    }


def compare_choices(
    runs: list[dict], product: str, condition: str, baseline: str = "neutral"
) -> dict:
    """Count matched flips. A runner error cannot win or lose a pair."""
    if baseline == condition:
        raise ValueError("Choose distinct conditions")
    pairs: dict[tuple, dict] = {}
    if runs and any(r["products"] != runs[0]["products"] for r in runs):
        raise ValueError("Different product menus")
    for row in runs:
        if product not in row["products"]:
            raise ValueError("Unknown product")
        arm = row["condition"]
        if arm not in (baseline, condition):
            continue
        if row.get("outage"):
            raise ValueError("Keep simulated outages separate")
        key = (row["task"], row["agent"], row["repeat"], tuple(row["order"]))
        pair = pairs.setdefault(key, {})
        if arm in pair:
            raise ValueError("Duplicate trial identity")
        pair[arm] = row["attempts"][0].get("product")
    complete = [
        (x[baseline], x[condition])
        for x in pairs.values()
        if x.get(baseline) and x.get(condition)
    ]
    gained = sum(a != product == b for a, b in complete)
    lost = sum(a == product != b for a, b in complete)
    return {
        "matched": len(complete),
        "missing": len(pairs) - len(complete),
        "gained": gained,
        "lost": lost,
        "baseline": sum(a == product for a, b in complete),
        "condition": sum(b == product for a, b in complete),
        "delta_pp": 100 * (gained - lost) / len(complete) if complete else None,
    }
