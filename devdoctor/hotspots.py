"""hotspots – find code hotspots via git history."""

from __future__ import annotations

import html
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Optional

from devdoctor.common import SKIP_TEST_DIRS, Finding, Level, Result, pl

COMMENT_TODO_RE = re.compile(
    r"(?:#|//|/\*|--|<!--)\s*(?:TODO|FIXME)(?=[\s:(])",
    re.IGNORECASE,
)

SKIP_DOC_EXTS = {".md", ".txt", ".rst"}


def _git(args: list[str], cwd: Path) -> tuple[bool, str]:
    """Run a git command and return (success, stdout)."""
    try:
        r = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=30,
        )
        return r.returncode == 0, r.stdout
    except (FileNotFoundError, OSError):
        return False, ""


def _is_git_repo(path: Path) -> bool:
    ok, _ = _git(["rev-parse", "--git-dir"], path)
    return ok


def _most_changed(path: Path, top: int = 10) -> list[tuple[str, int]]:
    ok, out = _git(["log", "--format=format:", "--name-only"], path)
    if not ok:
        return []
    counts: Counter[str] = Counter()
    for line in out.splitlines():
        line = line.strip()
        if line:
            counts[line] += 1
    return counts.most_common(top)


def _most_authors(path: Path, top: int = 10) -> list[tuple[str, int]]:
    ok, out = _git(["log", "--format=%aN\t%s", "--name-only"], path)
    if not ok:
        return []
    file_authors: dict[str, set[str]] = {}
    current_author = ""
    for line in out.splitlines():
        if "\t" in line:
            current_author = line.split("\t")[0]
        elif line.strip():
            file_authors.setdefault(line.strip(), set()).add(current_author)
    ranked = sorted(file_authors.items(), key=lambda x: len(x[1]), reverse=True)
    return [(f, len(authors)) for f, authors in ranked[:top]]


def _oldest_todos(
    path: Path,
    max_todos: int = 50,
    include_tests: bool = False,
    include_docs: bool = False,
) -> tuple[list[tuple[str, int, str, str]], bool]:
    """Find oldest TODO/FIXME. Returns ([(file, line, date, text)], truncated)."""
    import datetime

    ok, out = _git(["ls-files"], path)
    if not ok:
        return [], False

    files = [f.strip() for f in out.splitlines() if f.strip()]
    if not include_tests:
        files = [
            f for f in files
            if not any(f.startswith(d + "/") or f.startswith(d + "\\") for d in SKIP_TEST_DIRS)
        ]
    if not include_docs:
        files = [f for f in files if Path(f).suffix.lower() not in SKIP_DOC_EXTS]
    truncated = False

    # Collect all TODO locations first, grouped by file
    file_todos: dict[str, list[tuple[int, str]]] = {}
    found_count = 0
    for fname in files:
        fpath = path / fname
        if not fpath.is_file():
            continue
        try:
            lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if COMMENT_TODO_RE.search(line):
                file_todos.setdefault(fname, []).append((i, line.strip()[:80]))
                found_count += 1
                if found_count >= max_todos:
                    truncated = True
                    break
        if truncated:
            break

    # Batch blame per file — one call with multiple -L ranges
    todos: list[tuple[str, int, str, str]] = []
    for fname, locations in file_todos.items():
        # Build blame args for all lines in this file at once
        blame_args = ["blame", "--porcelain"]
        for lineno, _text in locations:
            blame_args.extend(["-L", f"{lineno},{lineno}"])
        blame_args.append(fname)
        ok2, blame_out = _git(blame_args, path)

        # Parse all author-time entries from batched output
        dates: list[str] = []
        if ok2:
            for bl in blame_out.splitlines():
                if bl.startswith("author-time "):
                    try:
                        ts = int(bl.split()[1])
                        dates.append(
                            datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
                        )
                    except (ValueError, OSError):
                        dates.append("unknown")
        # Pad dates if blame parsing didn't match all
        while len(dates) < len(locations):
            dates.append("unknown")

        for (lineno, text), date in zip(locations, dates):
            todos.append((fname, lineno, date, text))

    todos.sort(key=lambda x: x[2])
    return todos, truncated


def _generate_html(
    changed: list[tuple[str, int]],
    authors: list[tuple[str, int]],
    todos: list[tuple[str, int, str, str]],
) -> str:
    h = html.escape

    rows_changed = "".join(
        f"<tr><td>{h(f)}</td><td>{c}</td></tr>" for f, c in changed
    )
    rows_authors = "".join(
        f"<tr><td>{h(f)}</td><td>{a}</td></tr>" for f, a in authors
    )
    rows_todos = "".join(
        f"<tr><td>{h(f)}</td><td>{ln}</td><td>{h(d)}</td><td>{h(t)}</td></tr>"
        for f, ln, d, t in todos
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>devdoctor hotspots</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 2em auto; padding: 0 1em; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
th, td {{ border: 1px solid #ccc; padding: 6px 10px; text-align: left; }}
th {{ background: #f5f5f5; }}
h2 {{ color: #333; border-bottom: 2px solid #4a90d9; padding-bottom: 4px; }}
</style></head>
<body>
<h1>devdoctor hotspots report</h1>
<h2>Most Changed Files</h2>
<table><tr><th>File</th><th>Changes</th></tr>{rows_changed}</table>
<h2>Most Authors</h2>
<table><tr><th>File</th><th>Authors</th></tr>{rows_authors}</table>
<h2>Oldest TODOs/FIXMEs</h2>
<table><tr><th>File</th><th>Line</th><th>Date</th><th>Text</th></tr>{rows_todos}</table>
</body></html>"""


def run(
    path: Path,
    html_path: Optional[Path] = None,
    max_todos: int = 50,
    include_tests: bool = False,
    include_docs: bool = False,
    **_options: object,
) -> Result:
    """Find code hotspots via git history."""
    path = path.resolve()

    if not path.is_dir():
        return Result(
            title="hotspots",
            findings=[Finding(Level.ERROR, f"Directory not found: {path}")],
            exit_code=1,
        )

    if not _is_git_repo(path):
        return Result(
            title="hotspots",
            findings=[Finding(Level.ERROR, "Not a git repository (or git not found)")],
            exit_code=1,
        )

    # Check if there are any commits
    ok, _ = _git(["log", "--oneline", "-1"], path)
    if not ok:
        return Result(
            title="hotspots",
            findings=[Finding(Level.WARNING, "No commits found in repository")],
            summary="Empty repository",
            exit_code=0,
        )

    changed = _most_changed(path)
    authors = _most_authors(path)
    todos, todos_truncated = _oldest_todos(
        path, max_todos=max_todos, include_tests=include_tests, include_docs=include_docs
    )

    findings: list[Finding] = []

    if changed:
        findings.append(Finding(Level.INFO, "-- Most Changed Files --"))
        for f, c in changed:
            findings.append(Finding(Level.INFO, pl(c, "change"), file=f))

    multi_author = [(f, a) for f, a in authors if a > 1]
    if multi_author:
        findings.append(Finding(Level.INFO, "-- Most Authors --"))
        for f, a in multi_author:
            findings.append(Finding(Level.INFO, pl(a, "author"), file=f))
    elif authors:
        findings.append(
            Finding(Level.INFO, "Single-author repo: no multi-author files")
        )

    if todos:
        findings.append(Finding(Level.INFO, "-- Oldest TODOs/FIXMEs --"))
        for f, ln, date, text in todos:
            findings.append(Finding(Level.INFO, f"[{date}] {text}", file=f, line=ln))
        if todos_truncated:
            findings.append(
                Finding(
                    Level.WARNING,
                    f"TODO scan limited to {max_todos} items (use --max-todos to increase)",
                )
            )

    if html_path:
        try:
            html_path.write_text(
                _generate_html(changed, authors, todos), encoding="utf-8"
            )
            findings.append(Finding(Level.INFO, f"HTML report written to {html_path}"))
        except OSError as e:
            findings.append(Finding(Level.ERROR, f"Cannot write HTML: {e}"))

    summary = (
        f"{pl(len(changed), 'hotspot')}, "
        f"{pl(len(multi_author), 'multi-author file')}, "
        f"{pl(len(todos), 'TODO')}"
    )
    return Result(title="hotspots", findings=findings, summary=summary, exit_code=0)
