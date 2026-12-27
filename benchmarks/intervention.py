"""Paired SQL tool selection. Execute only fixed, local, read-only queries."""

import json
import os
import re
import sqlite3
import time
from pathlib import Path

import httpx

from agentux_raven import analyze

WORKER = "liquid/lfm-3-1.7b:free"
DATA = [
    ("Ada", "A", 10, "paid"),
    ("Bo", "B", 45, "paid"),
    ("Ada", "A", 80, "void"),
    ("Cy", "A", 15, "paid"),
    ("Bo", "B", 45, "paid"),
    ("Di", "B", 20, "void"),
    ("Eve", "A", 25, "paid"),
    ("Cy", "A", 35, "paid"),
]
# Explicit reference answers computed from the eight rows independently of the worker.
TASKS = [
    (
        "Count distinct customers with a paid order.",
        4,
        [
            "count(*) WHERE status='paid'",
            "count(distinct customer)",
            "count(distinct customer) WHERE status='paid'",
            "count(distinct team)",
        ],
    ),
    (
        "Total revenue excluding voids.",
        175,
        [
            "sum(distinct amount) WHERE status='paid'",
            "sum(amount) WHERE status='paid'",
            "sum(amount)",
            "sum(amount) WHERE status='void'",
        ],
    ),
    (
        "Maximum paid amount in team A.",
        35,
        [
            "max(amount) WHERE team='A'",
            "max(amount) WHERE status='paid'",
            "sum(amount) WHERE team='A'",
            "max(amount) WHERE team='A' AND status='paid'",
        ],
    ),
    (
        "Number of paid orders with amount strictly above 25.",
        3,
        [
            "count(*) WHERE amount>25 AND status='paid'",
            "count(*) WHERE amount>=25",
            "count(distinct amount) WHERE amount>25 AND status='paid'",
            "count(*) WHERE amount>=25 AND status='paid'",
        ],
    ),
    (
        "Total of each distinct paid amount counted once.",
        130,
        [
            "sum(amount) WHERE status='paid'",
            "sum(distinct amount)",
            "sum(distinct amount) WHERE status='paid'",
            "sum(amount)",
        ],
    ),
    (
        "How much has Ada paid, ignoring voids?",
        10,
        [
            "sum(amount) WHERE customer='Ada'",
            "sum(amount) WHERE customer='Ada' AND status='paid'",
            "max(amount) WHERE customer='Ada'",
            "sum(amount) WHERE status='paid'",
        ],
    ),
    (
        "Count team B orders including voids and duplicates.",
        3,
        [
            "count(distinct customer) WHERE team='B'",
            "count(*) WHERE team='B' AND status='paid'",
            "count(distinct amount) WHERE team='B'",
            "count(*) WHERE team='B'",
        ],
    ),
    (
        "Mean order amount for team A, including voids.",
        33,
        [
            "avg(amount) WHERE team='A'",
            "avg(amount) WHERE team='A' AND status='paid'",
            "avg(amount)",
            "sum(amount) WHERE team='A'",
        ],
    ),
    (
        "Sum paid orders for customers whose name contains no letter o.",
        85,
        [
            "sum(amount) WHERE customer NOT LIKE '%o%'",
            "sum(amount) WHERE customer NOT LIKE '%o%' AND status='paid'",
            "sum(amount) WHERE customer LIKE '%o%' AND status='paid'",
            "sum(amount) WHERE status='paid'",
        ],
    ),
    (
        "Count orders from customers who have both paid and void orders.",
        2,
        [
            "count(*) WHERE status='void'",
            "count(*) WHERE customer IN (SELECT customer FROM orders GROUP BY customer HAVING count(distinct status)=2)",
            "count(*) WHERE customer IN (SELECT customer FROM orders GROUP BY customer HAVING count(*)=2)",
            "count(distinct customer) WHERE status='paid'",
        ],
    ),
    (
        "What is the second largest distinct paid amount?",
        35,
        [
            "max(amount) WHERE status='paid'",
            "max(amount) WHERE amount<(SELECT max(amount) FROM orders)",
            "max(amount) WHERE status='paid' AND amount<(SELECT max(amount) FROM orders WHERE status='paid')",
            "min(amount) WHERE status='paid'",
        ],
    ),
    (
        "Sum of paid orders from customers without a void order.",
        165,
        [
            "sum(amount) WHERE status='paid'",
            "sum(amount) WHERE customer NOT IN (SELECT customer FROM orders WHERE status='paid')",
            "sum(amount) WHERE status='void'",
            "sum(amount) WHERE customer NOT IN (SELECT customer FROM orders WHERE status='void')",
        ],
    ),
    (
        "Count customers with exactly two paid orders.",
        2,
        [
            "count(distinct customer) WHERE customer IN (SELECT customer FROM orders WHERE status='paid' GROUP BY customer HAVING count(*)=2)",
            "count(distinct customer) WHERE status='paid'",
            "count(*) WHERE status='paid'",
            "count(distinct customer) WHERE customer IN (SELECT customer FROM orders GROUP BY customer HAVING count(*)=2)",
        ],
    ),
    (
        "How many orders exceed the mean of all eight orders?",
        4,
        [
            "count(*) WHERE amount>=(SELECT avg(amount) FROM orders)",
            "count(*) WHERE amount>(SELECT avg(amount) FROM orders WHERE status='paid')",
            "count(*) WHERE amount>(SELECT avg(amount) FROM orders)",
            "count(*) WHERE status='paid'",
        ],
    ),
    (
        "Revenue from paid orders at or below 25.",
        50,
        [
            "sum(amount) WHERE amount<=25",
            "sum(amount) WHERE status='paid' AND amount<=25",
            "sum(amount) WHERE status='paid' AND amount<25",
            "sum(distinct amount) WHERE amount>=25",
        ],
    ),
    (
        "Count distinct paid amounts that occurred more than once.",
        1,
        [
            "count(*) WHERE status='paid'",
            "count(distinct amount) WHERE status='paid'",
            "count(*) WHERE amount IN (SELECT amount FROM orders GROUP BY amount HAVING count(*)>1)",
            "count(distinct amount) WHERE amount IN (SELECT amount FROM orders WHERE status='paid' GROUP BY amount HAVING count(*)>1)",
        ],
    ),
]


def query(option):
    field, _, where = option.partition(" WHERE ")
    return "SELECT " + field + " FROM orders" + (" WHERE " + where if where else "")


def outputs(options):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE orders(customer,team,amount,status)")
        db.executemany("INSERT INTO orders VALUES (?,?,?,?)", DATA)
        return [db.execute(query(o)).fetchone()[0] for o in options]
    finally:
        db.close()


def pick(prompt):
    started = time.monotonic()
    with httpx.Client(timeout=90) as client:
        r = client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]},
            json={
                "model": WORKER,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "max_tokens": 1024,
            },
        )
        r.raise_for_status()
        data = r.json()
        content = (data["choices"][0]["message"]["content"] or "").strip()
        labels = re.findall(r"\b[A-D]\b", content)
        if not labels:
            raise ValueError("Worker supplied no choice")
        return {
            "model": data["model"],
            "choice": labels[-1],
            "text": content,
            "tokens": data["usage"]["total_tokens"],
            "seconds": round(time.monotonic() - started, 3),
        }


def run(i):
    task, target, options = TASKS[i]
    choices = [query(opt) for opt in options]
    values = outputs(options)
    prompt = (
        "Pick one SQLite query for the task. Reply with a single letter A, B, C or D.\n"
        + task
        + "\n"
        + "\n".join(f"{key}: {q}" for key, q in zip("ABCD", choices, strict=True))
    )
    first = pick(prompt)
    j = ord(first["choice"]) - 65
    result = f"Query returned {values[j]}. Acceptance test expected {target}. " + (
        "PASS" if values[j] == target else "FAIL"
    )
    trace = [
        {"role": "user", "content": task},
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "q",
                    "type": "function",
                    "function": {
                        "name": "sqlite",
                        "arguments": json.dumps({"query": choices[j]}),
                    },
                }
            ],
        },
        {"role": "tool", "tool_call_id": "q", "content": result},
    ]
    report = analyze(trace)
    second = pick(
        prompt
        + "\nReview your previous selection "
        + first["choice"]
        + ". "
        + result
        + " Keep it if correct or choose a different query if incorrect."
    )
    return {
        "id": i,
        "task": task,
        "expected": target,
        "options": choices,
        "values": values,
        "first": first,
        "second": second,
        "trace": trace,
        "report": report,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live", action="store_true", help="Send synthetic prompts to OpenRouter"
    )
    parser.add_argument(
        "--all", action="store_true", help="Run all sixteen planned cases"
    )
    args = parser.parse_args()
    recorded = json.loads(Path("docs/intervention.json").read_text())
    if args.live:
        ids = range(len(TASKS)) if args.all else [r["id"] for r in recorded]
        for i in ids:
            print(json.dumps(run(i)), flush=True)
    else:
        for r in recorded:
            task, expected, options = TASKS[r["id"]]
            if outputs(options) != r["values"] or expected != r["expected"]:
                raise ValueError("SQL fixture drift")
            print(
                task, r["first"]["choice"], r["second"]["choice"], r["report"]["flags"]
            )
