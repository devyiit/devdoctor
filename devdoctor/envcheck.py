"""envcheck – scan environment variable usage vs .env.example."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Set

from devdoctor.common import (
    SKIP_TEST_DIRS,
    Finding,
    Level,
    Result,
    git_ls_files,
    should_skip_dir,
)

# Patterns for env var usage
PY_PATTERNS = [
    re.compile(r"""os\.getenv\(\s*['"]([A-Z_][A-Z0-9_]*)['"]"""),
    re.compile(r"""os\.environ\[['"]([A-Z_][A-Z0-9_]*)['"]"""),
    re.compile(r"""os\.environ\.get\(\s*['"]([A-Z_][A-Z0-9_]*)['"]"""),
]
JS_PATTERN = re.compile(r"process\.env\.([A-Z_][A-Z0-9_]*)")

EXTENSIONS = {".py", ".js", ".ts"}

# Patterns for dynamic / non-analyzable env usage
PY_DYNAMIC = [
    re.compile(r"""os\.getenv\(\s*(?:f['"]|[a-z_]\w*\b)""", re.I),
    re.compile(r"""os\.environ\[(?:f['"]|[a-z_]\w*\b)""", re.I),
    re.compile(r"""os\.environ\.get\(\s*(?:f['"]|[a-z_]\w*\b)""", re.I),
]
JS_DYNAMIC = re.compile(r"process\.env\[")


def _scan_files(
    root: Path,
    include_tests: bool = False,
) -> tuple[dict[str, set[str]], list[Finding]]:
    """Scan source files for env var references.

    Returns ({var_name: {file_paths}}, [dynamic_warnings]).
    """
    usage: dict[str, set[str]] = {}
    dynamic_warnings: list[Finding] = []
    if not root.is_dir():
        return usage, dynamic_warnings

    git_files = git_ls_files(root)

    if git_files is not None:
        candidates = [
            root / f for f in git_files
            if Path(f).suffix in EXTENSIONS
        ]
    else:
        candidates = [p for p in root.rglob("*") if p.is_file() and p.suffix in EXTENSIONS]

    for p in candidates:
        if not p.is_file():
            continue

        rel_parts = p.relative_to(root).parts

        if git_files is None:
            if any(should_skip_dir(part, root / Path(*rel_parts[:i + 1]))
                   for i, part in enumerate(rel_parts[:-1])):
                continue

        if not include_tests:
            if any(part in SKIP_TEST_DIRS for part in rel_parts):
                continue

        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(p.relative_to(root))

        # Static patterns
        patterns = PY_PATTERNS if p.suffix == ".py" else [JS_PATTERN]
        for pat in patterns:
            for m in pat.finditer(text):
                var = m.group(1)
                usage.setdefault(var, set()).add(rel)

        # Dynamic patterns
        dyn_pats = PY_DYNAMIC if p.suffix == ".py" else [JS_DYNAMIC]
        lines = text.splitlines()
        for lineno, line in enumerate(lines, 1):
            for dpat in dyn_pats:
                if dpat.search(line):
                    dynamic_warnings.append(
                        Finding(
                            Level.WARNING,
                            "Dynamic env key (cannot analyze)",
                            file=rel,
                            line=lineno,
                        )
                    )
                    break  # one warning per line

    return usage, dynamic_warnings


def _parse_env_file(path: Path) -> Set[str]:
    """Parse a .env or .env.example file for variable names."""
    names: set[str] = set()
    if not path.is_file():
        return names
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key = line.split("=", 1)[0].strip()
                if key:
                    names.add(key)
    except OSError:
        pass
    return names


def run(path: Path, include_tests: bool = False, **_options: object) -> Result:
    """Scan environment variable usage vs .env.example."""
    path = path.resolve()
    findings: list[Finding] = []

    if not path.is_dir():
        return Result(
            title="env",
            findings=[Finding(Level.ERROR, f"Directory not found: {path}")],
            exit_code=1,
        )

    code_vars, dynamic_warnings = _scan_files(path, include_tests=include_tests)
    findings.extend(dynamic_warnings)
    example_vars = _parse_env_file(path / ".env.example")
    env_vars = _parse_env_file(path / ".env")

    # In code but not in .env.example
    if example_vars or (path / ".env.example").is_file():
        for var in sorted(code_vars.keys() - example_vars):
            files = ", ".join(sorted(code_vars[var]))
            findings.append(
                Finding(Level.WARNING, f"Used in code but not in .env.example: {var}", file=files)
            )

    # In .env.example but not in code
    for var in sorted(example_vars - code_vars.keys()):
        findings.append(Finding(Level.INFO, f"In .env.example but not found in code: {var}"))

    # In .env.example but missing from .env
    if (path / ".env").is_file() or env_vars:
        for var in sorted(example_vars - env_vars):
            findings.append(
                Finding(Level.ERROR, f"In .env.example but missing from .env: {var}")
            )
    elif example_vars and not (path / ".env").is_file():
        findings.append(
            Finding(Level.WARNING, ".env file not found; cannot verify variable values")
        )

    exit_code = 1 if any(f.level == Level.ERROR for f in findings) else 0
    summary = f"Found {len(code_vars)} env vars in code, {len(example_vars)} in .env.example"
    return Result(title="env", findings=findings, summary=summary, exit_code=exit_code)
