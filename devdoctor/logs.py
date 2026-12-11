"""logs – analyze log file patterns."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from devdoctor.common import Finding, Level, Result

# Mask order matters: specific patterns before general ones.
# Syslog timestamp: "Dec 11 14:03:22"
_SYSLOG_TS = (
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\b"
)
# ISO / common timestamp
_ISO_TS = (
    r"\b\d{4}[-/]\d{2}[-/]\d{2}"
    r"[T ]\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?\b"
)
_UUID = r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
_EMAIL = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"

MASKS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(_SYSLOG_TS), "<TS>"),
    (re.compile(_ISO_TS), "<TS>"),
    (re.compile(_UUID, re.I), "<UUID>"),
    (re.compile(_EMAIL), "<EMAIL>"),
    (re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"), "<IP>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<HEX>"),
    # Epoch timestamps before generic hex (10 or 13 digit pure numbers)
    (re.compile(r"\b\d{13}\b"), "<EPOCH>"),
    (re.compile(r"\b\d{10}\b"), "<EPOCH>"),
    # Generic hex IDs (must contain at least one a-f to avoid pure numbers)
    (re.compile(r"\b[0-9a-f]*[a-f][0-9a-f]{7,}\b", re.I), "<HEX>"),
    # Numbers last — no word boundary so "5329ms" becomes "<NUM>ms"
    (re.compile(r"(?<![0-9a-fA-F])\d+(?:\.\d+)?(?![0-9a-fA-F-])"), "<NUM>"),
]

# Log level detection
_ERROR_RE = re.compile(r"\b(?:ERROR|FATAL|CRITICAL)\b", re.I)
_WARN_RE = re.compile(r"\b(?:WARN|WARNING)\b", re.I)


def _detect_level(pattern: str) -> Level:
    if _ERROR_RE.search(pattern):
        return Level.ERROR
    if _WARN_RE.search(pattern):
        return Level.WARNING
    return Level.INFO


def _mask(line: str) -> str:
    for pat, repl in MASKS:
        line = pat.sub(repl, line)
    return line


def run(path: Path, top: int = 20, **_options: object) -> Result:
    """Analyze log file patterns."""
    if not path.is_file():
        return Result(
            title="logs",
            findings=[Finding(Level.ERROR, f"File not found: {path}")],
            exit_code=1,
        )

    pattern_count: Counter[str] = Counter()
    pattern_example: dict[str, str] = {}
    pattern_first_line: dict[str, int] = {}
    total = 0

    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for lineno, raw in enumerate(fh, 1):
                total += 1
                masked = _mask(raw.rstrip())
                pattern_count[masked] += 1
                if masked not in pattern_example:
                    pattern_example[masked] = raw.rstrip()[:120]
                    pattern_first_line[masked] = lineno
    except OSError as e:
        return Result(
            title="logs",
            findings=[Finding(Level.ERROR, f"Cannot read: {e}")],
            exit_code=1,
        )

    findings: list[Finding] = []
    for pattern, count in pattern_count.most_common(top):
        level = _detect_level(pattern)
        findings.append(
            Finding(
                level,
                f"[{count}x] {pattern}",
                file=str(path),
                line=pattern_first_line[pattern],
            )
        )

    summary = f"{total} lines, {len(pattern_count)} unique patterns"
    return Result(title="logs", findings=findings, summary=summary, exit_code=0)
