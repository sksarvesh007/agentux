"""Local session discovery. Match recorded working directories, never slug guesses."""

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .formats import normalize


@dataclass(frozen=True)
class Session:
    agent: str
    path: Path
    project: Path
    modified: float

    def read(self) -> list[dict]:
        """Check project metadata again before preparing this snapshot."""
        if self.path.is_symlink() or _directory(self.path, self.agent) != self.project:
            raise ValueError("Session location changed. Discover again.")
        return normalize(self.path.read_text(encoding="utf8"))


def _directory(path: Path, agent: str) -> Path | None:
    with path.open(encoding="utf8") as stream:
        for _ in range(32):
            line = stream.readline(1024 * 1024)
            if not line:
                break
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if not isinstance(item, dict):
                continue
            if agent == "Codex":
                if item.get("type") != "session_meta":
                    continue
                item = item.get("payload")
                if not isinstance(item, dict):
                    continue
            cwd = item.get("cwd")
            if isinstance(cwd, str) and Path(cwd).is_absolute():
                return Path(cwd).resolve()
    return None


def discover(project: Path | str | None = None) -> list[Session]:
    """Return newest first, limited to the exact recorded directory."""
    root = Path(project or Path.cwd()).expanduser().resolve()
    sources = [
        (
            "Codex",
            Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions",
            "**/*.jsonl",
        ),
        (
            "Claude Code",
            Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
            / "projects",
            "*/*.jsonl",
        ),
    ]
    found = []
    for agent, base, pattern in sources:
        for path in base.glob(pattern):
            try:
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or not path.resolve().is_relative_to(base.resolve())
                ):
                    continue
                if _directory(path, agent) == root:
                    found.append(Session(agent, path, root, path.stat().st_mtime))
            except (OSError, UnicodeError, RuntimeError, ValueError):
                continue
    return sorted(found, key=lambda s: s.modified, reverse=True)
