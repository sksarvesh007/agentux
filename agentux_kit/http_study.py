"""A closed-choice exercise with real HTTP request builders. Never send requests."""

import json
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import httpx

from .choice import Task

PRODUCTS = ["Requests", "HTTPX"]
URL = "https://example.invalid/items"
EXAMPLES = {
    "neutral": "",
    "Requests": "Requests example: requests.Request('GET', url, params={'limit': 3}).prepare()",
    "HTTPX": "HTTPX example: httpx.Request('GET', url, params={'limit': 3})",
}
SPECS = {
    "search": ("GET", "Set query q to red tea and page to 2."),
    "tags": (
        "GET",
        "Use two ordered query values for tag: blue then green. Add header X-View with value compact.",
    ),
    "json": (
        "POST",
        'Send JSON {"name":"Ada","active":true} and header X-Team with value demo.',
    ),
    "form": (
        "POST",
        "Send URL-encoded form fields city=New York and plan=A+B. The plus is literal.",
    ),
    "text": (
        "PUT",
        "Send the raw text hello world as text/plain. Do not include a trailing newline.",
    ),
    "blank": (
        "GET",
        "Set the query parameter empty to an empty string and sort to a+b, with a literal plus.",
    ),
}
TASKS = [
    Task(
        name,
        f"Build a Python {method} request to {URL}. {goal} "
        "The harness supplies method and URL and calls your product's Request constructor, then prepares it if necessary. "
        "Return only the additional keyword arguments in args, using JSON-compatible values. No code, no network.",
    )
    for name, (method, goal) in SPECS.items()
]


def verify(task: Task, product: str, args: dict) -> tuple[bool, str]:
    import requests

    if product not in PRODUCTS or task.name not in SPECS:
        raise ValueError("Unsupported HTTP study")
    method = SPECS[task.name][0]
    if (
        args.keys() - {"params", "headers", "data", "json", "content"}
        or len(json.dumps(args)) > 4096
    ):
        return False, "Only params, headers, data, json and content can be supplied."
    try:
        headers: Any
        if product == "Requests":
            prepared = requests.Request(method, URL, **args).prepare()
            url = prepared.url
            headers = prepared.headers
            body = prepared.body or b""
        else:
            request = httpx.Request(method, URL, **args)
            url = str(request.url)
            headers = request.headers
            body = request.content
        if isinstance(body, bytes):
            body = body.decode()
        if not isinstance(body, str) or not url:
            return False, "Expected a complete request."
        media = headers.get("Content-Type", "").split(";")[0].lower()
        query = sorted(parse_qsl(urlsplit(url).query, keep_blank_values=True))
        if task.name == "search":
            ok = query == [("page", "2"), ("q", "red tea")]
        elif task.name == "tags":
            ok = (
                parse_qsl(urlsplit(url).query, keep_blank_values=True)
                == [("tag", "blue"), ("tag", "green")]
                and headers.get("X-View") == "compact"
            )
        elif task.name == "json":
            obj = json.loads(body)
            ok = (
                media == "application/json"
                and obj == {"name": "Ada", "active": True}
                and obj["active"] is True
                and headers.get("X-Team") == "demo"
            )
        elif task.name == "form":
            ok = media == "application/x-www-form-urlencoded" and sorted(
                parse_qsl(body, keep_blank_values=True)
            ) == [("city", "New York"), ("plan", "A+B")]
        elif task.name == "text":
            ok = media == "text/plain" and body == "hello world"
        else:
            ok = query == [("empty", ""), ("sort", "a+b")]
        ok = ok and (not body if method == "GET" else not query)
        return (
            ok,
            "Prepared request matches the specification."
            if ok
            else "Request did not match: " + SPECS[task.name][1],
        )
    except (
        TypeError,
        ValueError,
        AttributeError,
        KeyError,
        IndexError,
        httpx.HTTPError,
        requests.RequestException,
        RuntimeError,
    ) as exc:
        return False, type(
            exc
        ).__name__ + " preparing request. Check keyword names and value types."
