"""Shared data structures and rendering for devdoctor tools."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table

SKIP_DIRS: frozenset[str] = frozenset({
    ".git", ".venv", "venv", "env", ".env", ".testvenv",
    "node_modules", "site-packages",
    "__pycache__", ".tox", ".nox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build",
    ".idea", ".vscode",
})

SKIP_TEST_DIRS: frozenset[str] = frozenset({
    "tests", "test", "spec", "__tests__", "fixtures", "sandbox",
})


def should_skip_dir(name: str, full_path: Path | None = None) -> bool:
    """Check if a directory should be skipped during file scanning."""
    if name in SKIP_DIRS:
        return True
    if "venv" in name.lower():
        return True
    if name.endswith(".egg-info"):
        return True
    if full_path is not None and (full_path / "pyvenv.cfg").is_file():
        return True
    return False


def git_ls_files(root: Path) -> list[str] | None:
    """Get tracked + untracked-but-not-ignored files from git.

    Returns None if not a git repo.
    """
    try:
        r1 = subprocess.run(
            ["git", "ls-files"],
            capture_output=True, text=True, cwd=root, timeout=30,
        )
        if r1.returncode != 0:
            return None
        r2 = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            capture_output=True, text=True, cwd=root, timeout=30,
        )
        files = r1.stdout.splitlines()
        if r2.returncode == 0:
            files += r2.stdout.splitlines()
        return [f.strip() for f in files if f.strip()]
    except (FileNotFoundError, OSError):
        return None


class Level(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class Finding:
    level: Level
    message: str
    file: Optional[str] = None
    line: Optional[int] = None


@dataclass
class Result:
    title: str
    findings: list[Finding] = field(default_factory=list)
    summary: str = ""
    exit_code: int = 0


LEVEL_STYLE = {
    Level.INFO: "cyan",
    Level.WARNING: "yellow",
    Level.ERROR: "red",
}


def render(result: Result, console: Console | None = None) -> None:
    """Print a Result as a rich table."""
    console = console or Console()
    if not result.findings:
        console.print(f"[green]OK {result.title}: {result.summary or 'no issues found'}[/green]")
        return

    table = Table(title=result.title, show_lines=False)
    table.add_column("Level", width=8)
    table.add_column("Message")
    table.add_column("File", max_width=40)
    table.add_column("Line", justify="right", width=6)

    for f in result.findings:
        style = LEVEL_STYLE.get(f.level, "white")
        table.add_row(
            f"[{style}]{f.level.value}[/{style}]",
            f.message,
            f.file or "",
            str(f.line) if f.line else "",
        )

    console.print(table)
    if result.summary:
        console.print(f"\n{result.summary}")


def pl(n: int, word: str) -> str:
    """Return '1 change' or '3 changes' — simple English plural."""
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def resolve_path(path: str | None) -> Path:
    """Resolve a user-supplied path or default to cwd."""
    return Path(path).resolve() if path else Path.cwd()
