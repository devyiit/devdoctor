**English** | [Türkçe](README.tr.md)

# devdoctor

Five small terminal tools for onboarding to an unfamiliar codebase and keeping a project healthy.

## What it does

| Tool | Purpose |
|------|---------|
| `env` | Compare env var usage in code against `.env.example` and `.env` |
| `readme` | Execute `python` and `bash` code blocks in a README and report failures |
| `flaky` | Run a command N times and measure flakiness |
| `logs` | Mask variables in a log file and group repeated patterns |
| `hotspots` | Find most-changed files, multi-author files, and oldest TODOs via git history |

## Installation

```bash
pip install git+https://github.com/devyiit/devdoctor
# or
pipx install git+https://github.com/devyiit/devdoctor
```

## Tools

### `devdoctor env [path] [--include-tests]`

**Problem:** You don't know whether env var usage in your code is consistent with `.env.example` and `.env`.

Scans code for `os.getenv`, `os.environ`, and `process.env` calls, compares them against `.env.example`, and flags dynamic key usage (f-strings, variables) as warnings. Virtual environments (`.venv`, `venv`, any dir containing `pyvenv.cfg`), `node_modules`, `site-packages`, build artifacts, and cache dirs are automatically skipped. Uses `git ls-files` when available for precise file listing. Test directories are excluded by default (`--include-tests` to scan them).

```
devdoctor env sandbox/work
```

```
                                        env
┌──────────┬───────────────────────────────────────────────────┬──────────┬────────┐
│ Level    │ Message                                           │ File     │   Line │
├──────────┼───────────────────────────────────────────────────┼──────────┼────────┤
│ warning  │ Used in code but not in .env.example: CACHE_TTL   │ app.py   │        │
│ warning  │ Used in code but not in .env.example: SERVICE_URL │ utils.ts │        │
│ info     │ In .env.example but not found in code: REDIS_URL  │          │        │
│ error    │ In .env.example but missing from .env: API_KEY    │          │        │
│ error    │ In .env.example but missing from .env: DEBUG      │          │        │
│ error    │ In .env.example but missing from .env: PORT       │          │        │
│ error    │ In .env.example but missing from .env: REDIS_URL  │          │        │
└──────────┴───────────────────────────────────────────────────┴──────────┴────────┘

Found 7 env vars in code, 6 in .env.example
```

### `devdoctor readme [file]`

**Problem:** Do the code examples in your README actually work?

Runs ` ```python ` and ` ```bash ` blocks, reports failures. Never executes dangerous commands (rm, sudo, curl|sh, etc.). Skips unsupported languages (js, ruby, etc.) with an info message.

```
devdoctor readme sandbox/work/README.md
```

```
                                   readme
┌──────────┬────────────────────────────────────────────────┬──────┬────────┐
│ Level    │ Message                                        │ File │   Line │
├──────────┼────────────────────────────────────────────────┼──────┼────────┤
│ error    │ Block 2 (python): ValueError: This should fail │      │        │
│ warning  │ Block 3 (bash): skipped (dangerous command)    │      │        │
└──────────┴────────────────────────────────────────────────┴──────┴────────┘

3 blocks: 1 passed, 2 issues
```

### `devdoctor flaky "<command>" -n N`

**Problem:** Your tests sometimes pass, sometimes fail, but you can't tell which ones.

Runs the command N times and reports stability, failure rate, and per-test breakdown (if pytest output is detected).

```
devdoctor flaky "python -c \"print(1)\"" -n 5
```

```
                                     flaky
┌──────────┬───────────────────────────────────────────────────┬──────┬────────┐
│ Level    │ Message                                           │ File │   Line │
├──────────┼───────────────────────────────────────────────────┼──────┼────────┤
│ info     │ stable: 5/5 passed, 0/5 failed (failure rate: 0%) │      │        │
└──────────┴───────────────────────────────────────────────────┴──────┴────────┘

Ran 5 times: stable
```

### `devdoctor logs <file> [--top N]`

**Problem:** You can't see the real patterns in a 10K-line log file.

Masks variable parts (numbers, UUIDs, IPs, timestamps, emails, epochs), groups similar lines, and shows the most frequent patterns. Colors by log level.

```
devdoctor logs sandbox/work/app.log --top 5
```

<!-- output shortened for readability: file path column shows full path at runtime -->

```
                                           logs
┌──────────┬─────────────────────────────────────────────┬──────────────────────┬────────┐
│ Level    │ Message                                     │ File                 │   Line │
├──────────┼─────────────────────────────────────────────┼──────────────────────┼────────┤
│ error    │ [2021x] <TS> ERROR  Connection to <IP>      │ sandbox/work/app.log │      2 │
│          │ timed out after <NUM>ms                     │                      │        │
│ info     │ [2016x] <TS> DEBUG  Cache hit ratio: <NUM>% │ sandbox/work/app.log │      6 │
│ info     │ [2012x] <TS> INFO   Request from <IP>       │ sandbox/work/app.log │      1 │
│          │ processed in <NUM>ms                        │                      │        │
│ info     │ [1987x] <TS> INFO   Cron job <NUM>          │ sandbox/work/app.log │      8 │
│          │ completed in <NUM>ms                        │                      │        │
│ warning  │ [1964x] <TS> WARN   Slow query took <NUM>ms │ sandbox/work/app.log │      4 │
│          │ for user <UUID>                             │                      │        │
└──────────┴─────────────────────────────────────────────┴──────────────────────┴────────┘

10000 lines, 5 unique patterns
```

![devdoctor logs output](docs/logs.png)

### `devdoctor hotspots [path] [--html report.html] [--max-todos N] [--include-tests] [--include-docs]`

**Problem:** You can't see the risky spots in a project (frequently changed files, files touched by many people, stale TODOs).

Finds the most-changed files, multi-author files, and oldest TODO/FIXME comments from git history. Generates a standalone HTML report with `--html`. Only matches real comment TODOs (`# TODO: ...`, `// FIXME(x) ...`); regex definitions, strings, and prose are ignored. Test directories (tests/, test/, etc.) and doc files (.md, .txt, .rst) are excluded by default. The "Most Authors" section is hidden in single-author repos.

```
devdoctor hotspots sandbox/work --html report.html
```

```
                                  hotspots
┌──────────┬────────────────────────────────────────┬──────────────┬────────┐
│ Level    │ Message                                │ File         │   Line │
├──────────┼────────────────────────────────────────┼──────────────┼────────┤
│ info     │ -- Most Changed Files --               │              │        │
│ info     │ 3 changes                              │ utils.py     │        │
│ info     │ 3 changes                              │ main.py      │        │
│ info     │ 1 change                               │ test_main.py │        │
│ info     │ 1 change                               │ config.py    │        │
│ info     │ -- Most Authors --                     │              │        │
│ info     │ 3 authors                              │ utils.py     │        │
│ info     │ 2 authors                              │ main.py      │        │
│ info     │ -- Oldest TODOs/FIXMEs --              │              │        │
│ info     │ [2026-12-12] # FIXME: hardcoded values │ config.py    │      1 │
│ info     │ [2026-12-12] # TODO: add logging       │ main.py      │      2 │
└──────────┴────────────────────────────────────────┴──────────────┴────────┘

4 hotspots, 2 multi-author files, 2 TODOs
```

![devdoctor hotspots output](docs/hotspots.png)

## Limitations

- **env:** Dynamic key construction (f-strings, variables) cannot be analyzed; reported as warnings. Only recognizes `os.getenv`/`os.environ`/`process.env` patterns. Test directories (`--include-tests`) are excluded by default.
- **readme:** Only runs `python` and `bash/sh` blocks; other languages are skipped as "unsupported". No state is shared between blocks.
- **logs:** Unusual date formats or custom ID patterns may not be masked. Memory usage can be high on very large files (100M+) since the pattern dictionary grows.
- **hotspots:** TODO scan defaults to 50 items (`--max-todos`). Test dirs (`--include-tests`) and doc files (`--include-docs`) are excluded by default. Blame calls can be slow on large repos.
- **flaky:** On Windows, backslash paths must be quoted.

## Development

```bash
git clone https://github.com/devyiit/devdoctor
cd devdoctor
pip install -e ".[dev]"
pytest -q
ruff check .
```

Test with the sandbox environment:

```bash
python sandbox/setup.py
devdoctor env sandbox/work
devdoctor hotspots sandbox/work
```

## License

MIT
