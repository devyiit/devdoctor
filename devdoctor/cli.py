"""CLI entry point for devdoctor."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from devdoctor.common import render


def _fix_encoding() -> None:
    """Ensure stdout/stderr use UTF-8 on Windows to avoid charmap errors."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_fix_encoding()

app = typer.Typer(
    name="devdoctor",
    help="Five small terminal tools for project health checks.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def env(
    path: Optional[str] = typer.Argument(None, help="Project root to scan"),
    include_tests: bool = typer.Option(
        False, "--include-tests", help="Include test dirs in scan"
    ),
) -> None:
    """Scan environment variable usage vs .env.example."""
    from devdoctor.envcheck import run

    result = run(Path(path) if path else Path.cwd(), include_tests=include_tests)
    render(result, console)
    raise typer.Exit(result.exit_code)


@app.command()
def readme(file: Optional[str] = typer.Argument(None, help="README file path")) -> None:
    """Test code blocks in a README file."""
    from devdoctor.readmecheck import run

    result = run(Path(file) if file else None)
    render(result, console)
    raise typer.Exit(result.exit_code)


@app.command()
def flaky(
    command: str = typer.Argument(..., help="Command to test for flakiness"),
    n: int = typer.Option(10, "-n", "--runs", help="Number of runs"),
) -> None:
    """Run a command N times and report flakiness."""
    from devdoctor.flaky import run

    result = run(command=command, n=n)
    render(result, console)
    raise typer.Exit(result.exit_code)


@app.command()
def logs(
    file: str = typer.Argument(..., help="Log file to analyze"),
    top: int = typer.Option(20, "--top", help="Number of top patterns to show"),
) -> None:
    """Analyze log file patterns."""
    from devdoctor.logs import run

    result = run(Path(file), top=top)
    render(result, console)
    raise typer.Exit(result.exit_code)


@app.command()
def hotspots(
    path: Optional[str] = typer.Argument(None, help="Git repo path"),
    html: Optional[str] = typer.Option(None, "--html", help="Output HTML report path"),
    max_todos: int = typer.Option(50, "--max-todos", help="Max TODOs to blame"),
    include_tests: bool = typer.Option(
        False, "--include-tests", help="Include test dirs in TODO scan"
    ),
    include_docs: bool = typer.Option(
        False, "--include-docs", help="Include .md/.txt/.rst in TODO scan"
    ),
) -> None:
    """Find code hotspots via git history."""
    from devdoctor.hotspots import run

    result = run(
        Path(path) if path else Path.cwd(),
        html_path=Path(html) if html else None,
        max_todos=max_todos,
        include_tests=include_tests,
        include_docs=include_docs,
    )
    render(result, console)
    raise typer.Exit(result.exit_code)


def app_entry() -> None:
    app()
