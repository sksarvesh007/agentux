"""Interactive, opt-in analysis and self-contained reports."""

import json
import sys
import tempfile
import webbrowser
from datetime import datetime
from html import escape
from pathlib import Path

from .discovery import discover
from .evaluation import analyze
from .report import Report


def render(report: Report) -> str:
    """A script-free, offline report safe to open without a web server."""
    sections = []
    for key, finding in report["findings"].items():
        quotes = "".join(
            f"<blockquote>Step {e['step']} · {escape(e['quote'])}</blockquote>"
            for e in finding["evidence"]
        )
        title = escape(key.replace("_", " ").capitalize())
        flag = "Flagged · " if key in report["flags"] else ""
        sections.append(
            f"<details><summary><b>{finding['probability']:.0%}</b>{flag}{title}</summary>{quotes or '<p>No evidence returned.</p>'}</details>"
        )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>AgentUX · Local report</title><style>
body{{background:#f6f8ff;color:#141d38;font:17px/1.6 system-ui;max-width:780px;margin:6vh auto;padding:16px}}
h1{{font-size:clamp(36px,7vw,68px);letter-spacing:-.07em;margin:.3em 0}}
small,b{{color:#2045ed}}details{{margin:10px 0;border:1px solid #dae1fa;border-radius:14px;background:white;padding:18px;overflow-wrap:anywhere}}
summary{{cursor:pointer}}b{{float:right}}blockquote{{margin:14px 0;background:#edf1ff;font:14px/1.6 monospace;padding:16px;white-space:pre-wrap}}
</style><small>AGENTUX / RAVEN-1</small>
<h1>{len(report["flags"])} flags in {report["steps"]} steps</h1>
<p>Expand a prediction to review its evidence. Threshold {report["threshold"]:.0%}. Verify causes independently.</p>
{"".join(sections)}</html>"""


def interactive(
    project: Path | None, threshold: float, *, open_browser: bool = True
) -> int:
    sessions = discover(project)
    if not sessions:
        raise ValueError(
            "No matching Codex or Claude Code sessions. Try --project PATH or preview FILE."
        )
    if not sys.stdin.isatty():
        raise ValueError(
            "Use an interactive terminal or pass an explicit file to analyze"
        )
    for i, s in enumerate(sessions, 1):
        when = datetime.fromtimestamp(s.modified).strftime("%Y-%m-%d %H:%M")
        print(f"{i:3}  {when}  {s.agent}  {ascii(s.path.stem)}", file=sys.stderr)
    choice = input("Session number [1 = latest, q = cancel] ").strip()
    if choice.lower() == "q":
        return 0
    index = int(choice or "1")
    if not 1 <= index <= len(sessions):
        raise ValueError("Unknown session")
    messages = sessions[index - 1].read()
    if not messages:
        raise ValueError("No supported messages")
    preview = json.dumps(messages, indent=2)
    print(f"{len(messages)} messages. Redaction is best effort. Review before sending.")
    print(preview[:1200])
    while True:
        answer = input(
            "[p] full preview, [send] share whole snapshot with OpenRouter + Raven-1, [Enter] cancel: "
        ).strip()
        if answer == "p":
            print(preview)
        elif answer == "send":
            break
        else:
            return 0
    report = analyze(messages, threshold=threshold)
    folder = Path(tempfile.mkdtemp(prefix="agentux-"))
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    path = folder / "report.html"
    path.write_text(render(report), encoding="utf8")
    print(f"Local report: {path}\nJSON: {folder / 'report.json'}")
    if open_browser:
        webbrowser.open(path.as_uri())
    return 0
