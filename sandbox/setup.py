"""Setup sandbox test environment. Re-runnable, Windows compatible."""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

SANDBOX = Path(__file__).parent
WORK = SANDBOX / "work"
OUTPUTS = SANDBOX / "outputs"


def _rm_readonly(func, path, _exc_info):  # type: ignore[no-untyped-def]
    """Handle read-only files (git objects on Windows)."""
    import stat
    os.chmod(path, stat.S_IWRITE)
    func(path)


def clean() -> None:
    if WORK.exists():
        shutil.rmtree(WORK, onexc=_rm_readonly)
    WORK.mkdir(parents=True)
    OUTPUTS.mkdir(exist_ok=True)


def create_project_files() -> None:
    """Create a fake project with env var usage."""
    (WORK / "app.py").write_text(
        'import os\n'
        'db = os.getenv("DATABASE_URL")\n'
        'secret = os.environ["SECRET_KEY"]\n'
        'debug = os.environ.get("DEBUG")\n'
        'cache = os.getenv("CACHE_TTL")\n',
        encoding="utf-8",
    )
    (WORK / "config.js").write_text(
        'const api = process.env.API_KEY;\n'
        'const port = process.env.PORT;\n',
        encoding="utf-8",
    )
    (WORK / "utils.ts").write_text(
        'const url = process.env.SERVICE_URL;\n',
        encoding="utf-8",
    )

    # .env.example with intentional mismatches
    (WORK / ".env.example").write_text(
        "DATABASE_URL=postgres://localhost/db\n"
        "SECRET_KEY=change-me\n"
        "DEBUG=true\n"
        "REDIS_URL=redis://localhost\n"  # in example but not in code
        "API_KEY=xxx\n"
        "PORT=3000\n",
        encoding="utf-8",
    )

    # .env missing some vars
    (WORK / ".env").write_text(
        "DATABASE_URL=postgres://localhost/db\n"
        "SECRET_KEY=s3cret\n",
        encoding="utf-8",
    )

    # node_modules (should be skipped)
    nm = WORK / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("process.env.INTERNAL_THING\n", encoding="utf-8")


def create_readme() -> None:
    """Create README with code blocks."""
    (WORK / "README.md").write_text(
        '# My Project\n\n'
        '## Working example\n'
        '```python\n'
        'print("Hello from sandbox!")\n'
        '```\n\n'
        '## Failing example\n'
        '```python\n'
        'raise ValueError("This should fail")\n'
        '```\n\n'
        '## Dangerous command\n'
        '```bash\n'
        'sudo rm -rf /\n'
        '```\n',
        encoding="utf-8",
    )


def create_git_repo() -> None:
    """Create a git repo with multiple commits and authors."""
    subprocess.run(["git", "init", "-b", "main"], cwd=WORK, capture_output=True)

    files_and_authors = [
        ("main.py", "Alice", "a@test.com", "# Main entry\n# TODO: add logging\n"),
        ("utils.py", "Bob", "b@test.com", "# Utilities\ndef helper():\n    pass\n"),
        ("main.py", "Charlie", "c@test.com", "# Main entry\n# TODO: add logging\nimport sys\n"),
        ("utils.py", "Alice", "a@test.com", "# Utilities\ndef helper():\n    return 1\n"),
        ("config.py", "Bob", "b@test.com", "# FIXME: hardcoded values\nDEBUG = True\n"),
        ("main.py", "Alice", "a@test.com", "# Main v3\n# TODO: add logging\nimport sys, os\n"),
        ("test_main.py", "Charlie", "c@test.com", "# Tests\ndef test_one():\n    assert True\n"),
        ("utils.py", "Charlie", "c@test.com", "# Utils v3\ndef helper():\n    return 42\n"),
    ]

    for fname, author, email, content in files_and_authors:
        (WORK / fname).write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", fname], cwd=WORK, capture_output=True)
        subprocess.run(
            ["git", "-c", f"user.name={author}", "-c", f"user.email={email}",
             "commit", "-m", f"Update {fname}"],
            cwd=WORK, capture_output=True,
        )


def create_log_file() -> None:
    """Create a 10k line log file with repeating patterns."""
    lines = []
    patterns = [
        "2024-01-{day:02d}T{hour:02d}:{minute:02d}:00Z INFO  [worker-{wid}] Request from {ip} processed in {ms}ms",
        "2024-01-{day:02d}T{hour:02d}:{minute:02d}:00Z ERROR [worker-{wid}] Connection to {ip} timed out after {ms}ms",
        "2024-01-{day:02d}T{hour:02d}:{minute:02d}:00Z WARN  [worker-{wid}] Slow query took {ms}ms for user {uuid}",
        "2024-01-{day:02d}T{hour:02d}:{minute:02d}:00Z DEBUG [worker-{wid}] Cache hit ratio: {ms}%",
        "2024-01-{day:02d}T{hour:02d}:{minute:02d}:00Z INFO  [scheduler] Cron job {wid} completed in {ms}ms",
    ]
    rng = random.Random(42)
    for i in range(10000):
        pat = rng.choice(patterns)
        line = pat.format(
            day=rng.randint(1, 28),
            hour=rng.randint(0, 23),
            minute=rng.randint(0, 59),
            wid=rng.randint(1, 8),
            ip=f"{rng.randint(10,200)}.{rng.randint(0,255)}.{rng.randint(0,255)}.{rng.randint(1,254)}",
            ms=rng.randint(1, 9999),
            uuid=f"{rng.randbytes(4).hex()}-{rng.randbytes(2).hex()}-{rng.randbytes(2).hex()}-{rng.randbytes(2).hex()}-{rng.randbytes(6).hex()}",
        )
        lines.append(line)
    (WORK / "app.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_flaky_test() -> None:
    """Create a test file that randomly fails."""
    (WORK / "test_flaky_example.py").write_text(
        'import random\n'
        'def test_unstable():\n'
        '    assert random.random() > 0.3\n',
        encoding="utf-8",
    )


def main() -> None:
    print("Setting up sandbox...")
    clean()
    create_project_files()
    create_readme()
    create_git_repo()
    create_log_file()
    create_flaky_test()
    print(f"Sandbox ready at {WORK}")


if __name__ == "__main__":
    main()
