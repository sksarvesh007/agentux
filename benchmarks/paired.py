"""Recreate the compact public comparison from pinned per-instance results."""

import json
from pathlib import Path

import httpx

from agentux_raven import paired

BASE = "https://raw.githubusercontent.com/SWE-bench/experiments/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/"
FOLDERS = [
    "20260217_mini-v2.0.0_claude-4-6-opus",
    "20260217_mini-v2.0.0_gemini-3-flash-high",
]


def build(left, right):
    result = paired(left, right)
    rows = [
        [
            key,
            *[
                v
                for d in (left, right)
                for v in (d[key]["resolved"], d[key]["api_calls"], d[key]["cost"])
            ],
        ]
        for key in sorted(left)
    ]
    return {
        "sources": [BASE + name + "/per_instance_details.json" for name in FOLDERS],
        "rows": rows,
        "summary": {k: v for k, v in result.items() if k not in ("lost", "gained")},
    }


if __name__ == "__main__":
    data = []
    for folder in FOLDERS:
        response = httpx.get(BASE + folder + "/per_instance_details.json", timeout=60)
        response.raise_for_status()
        data.append(response.json())
    Path("docs/paired.json").write_text(
        json.dumps(build(*data), separators=(",", ":")) + "\n"
    )
