"""flaky – run a command N times and report flakiness."""

from __future__ import annotations

import os
import re
import shlex
import subprocess

from devdoctor.common import Finding, Level, Result

PYTEST_TEST_RE = re.compile(r"^(PASSED|FAILED|ERROR)\s+(.+)", re.MULTILINE)


def _split_command(command: str) -> list[str]:
    """Split a command string into args, handling Windows paths."""
    # On Windows, posix=False keeps backslashes but preserves quotes differently.
    # We use posix=False on Windows, then strip surrounding quotes from tokens.
    if os.name == "nt":
        tokens = shlex.split(command, posix=False)
        # Remove surrounding quotes left by posix=False parsing
        return [t.strip('"').strip("'") for t in tokens]
    return shlex.split(command, posix=True)


def _parse_pytest_results(output: str) -> dict[str, list[str]]:
    """Try to parse pytest-style output for per-test results."""
    tests: dict[str, list[str]] = {}
    for line in output.splitlines():
        m = re.match(r"^(.+::.+)\s+(PASSED|FAILED|ERROR)\s*$", line.strip())
        if m:
            name, status = m.group(1), m.group(2)
            tests.setdefault(name, []).append(status)
    return tests


def run(command: str, n: int = 10, **_options: object) -> Result:
    """Run a command N times and report flakiness."""
    try:
        args = _split_command(command)
    except ValueError as e:
        return Result(
            title="flaky",
            findings=[Finding(Level.ERROR, f"Invalid command: {e}")],
            exit_code=1,
        )

    if not args:
        return Result(
            title="flaky",
            findings=[Finding(Level.ERROR, "Empty command")],
            exit_code=1,
        )

    passes = 0
    fails = 0
    all_output = ""

    for _i in range(n):
        try:
            r = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if r.returncode == 0:
                passes += 1
            else:
                fails += 1
            all_output += r.stdout + r.stderr
        except FileNotFoundError:
            return Result(
                title="flaky",
                findings=[Finding(Level.ERROR, f"Command not found: {args[0]}")],
                exit_code=1,
            )
        except subprocess.TimeoutExpired:
            fails += 1
        except OSError as e:
            return Result(
                title="flaky",
                findings=[Finding(Level.ERROR, f"Cannot run: {e}")],
                exit_code=1,
            )

    findings: list[Finding] = []
    total = passes + fails
    failure_rate = (fails / total * 100) if total > 0 else 0

    if fails == 0:
        verdict = "stable"
        level = Level.INFO
    elif passes == 0:
        verdict = "broken"
        level = Level.ERROR
    else:
        verdict = "flaky"
        level = Level.WARNING

    findings.append(
        Finding(
            level,
            f"{verdict}: {passes}/{total} passed, "
            f"{fails}/{total} failed (failure rate: {failure_rate:.0f}%)",
        )
    )

    # Try per-test breakdown for pytest output
    test_results = _parse_pytest_results(all_output)
    if test_results:
        for name, statuses in sorted(test_results.items()):
            p = statuses.count("PASSED")
            f = len(statuses) - p
            if f > 0 and p > 0:
                findings.append(Finding(Level.WARNING, f"  {name}: {p}P/{f}F"))
            elif f > 0:
                findings.append(Finding(Level.ERROR, f"  {name}: always fails"))

    exit_code = 0 if verdict == "stable" else 1
    summary = f"Ran {total} times: {verdict}"
    return Result(title="flaky", findings=findings, summary=summary, exit_code=exit_code)
