"""readmecheck – test code blocks in README files."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from devdoctor.common import Finding, Level, Result

DANGEROUS_PATTERNS = re.compile(
    r"\b(sudo|rm\s+-rf|rm\s+-r|curl\s.*\|\s*sh|curl\s.*\|\s*bash|wget\s.*\|\s*sh"
    r"|dd\s+if=|mkfs|git\s+push|chmod\s+-R|del\s+|format\s+[A-Z]:|powershell\s+-enc"
    r"|wget\s|rmdir\s+/s)\b",
    re.IGNORECASE,
)

SUPPORTED_LANGS = {"python", "bash", "sh"}
# Match ALL fenced code blocks (any language tag or none)
BLOCK_RE = re.compile(r"```(\w*)\s*\n(.*?)```", re.DOTALL)


def _has_bash() -> bool:
    """Check if bash is available on this system."""
    try:
        subprocess.run(
            ["bash", "--version"], capture_output=True, timeout=5
        )
        return True
    except (FileNotFoundError, OSError):
        return False


def _is_dangerous(code: str) -> bool:
    return bool(DANGEROUS_PATTERNS.search(code))


def _run_python(code: str, workdir: Path) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            [sys.executable, "-I", "-c", code],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=workdir,
        )
        if r.returncode != 0:
            err = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "non-zero exit"
            return False, err
        return True, ""
    except subprocess.TimeoutExpired:
        return False, "timeout (10s)"
    except OSError as e:
        return False, str(e)


def _run_bash(code: str, workdir: Path) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            ["bash", "-c", code],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=workdir,
        )
        if r.returncode != 0:
            err = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "non-zero exit"
            return False, err
        return True, ""
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
        return False, str(e)


def run(path: Optional[Path] = None, **_options: object) -> Result:
    """Test code blocks in a README file."""
    if path is None:
        path = Path.cwd()
        candidates = [path / "README.md", path / "README"]
        readme = next((c for c in candidates if c.is_file()), None)
        if readme is None:
            return Result(title="readme", summary="No README found", exit_code=0)
    else:
        readme = path
        if not readme.is_file():
            return Result(
                title="readme",
                findings=[Finding(Level.ERROR, f"File not found: {readme}")],
                exit_code=1,
            )

    try:
        content = readme.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return Result(
            title="readme",
            findings=[Finding(Level.ERROR, f"Cannot read: {e}")],
            exit_code=1,
        )

    blocks = BLOCK_RE.findall(content)
    if not blocks:
        return Result(title="readme", summary="No code blocks found", exit_code=0)

    findings: list[Finding] = []
    passed = 0
    bash_available: bool | None = None  # lazy check

    for i, (lang, code) in enumerate(blocks, 1):
        label = f"Block {i} ({lang or 'unlabeled'})"

        # Skip unlabeled or unsupported languages
        if not lang or lang not in SUPPORTED_LANGS:
            findings.append(
                Finding(Level.INFO, f"{label}: skipped (unsupported language)")
            )
            continue

        if _is_dangerous(code):
            findings.append(
                Finding(Level.WARNING, f"{label}: skipped (dangerous command)")
            )
            continue

        # Check bash availability lazily
        if lang in ("bash", "sh"):
            if bash_available is None:
                bash_available = _has_bash()
            if not bash_available:
                findings.append(
                    Finding(Level.INFO, f"{label}: skipped (bash not found)")
                )
                continue

        with tempfile.TemporaryDirectory() as td:
            workdir = Path(td)
            if lang == "python":
                ok, err = _run_python(code, workdir)
            else:
                ok, err = _run_bash(code, workdir)

        if ok:
            passed += 1
        else:
            findings.append(Finding(Level.ERROR, f"{label}: {err}"))

    exit_code = 1 if any(f.level == Level.ERROR for f in findings) else 0
    from devdoctor.common import pl
    summary = f"{pl(len(blocks), 'block')}: {passed} passed, {pl(len(findings), 'issue')}"
    return Result(title="readme", findings=findings, summary=summary, exit_code=exit_code)
