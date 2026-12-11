# devdoctor

Five small terminal tools for onboarding to an unfamiliar codebase and keeping a project healthy.

## Directory structure
- `devdoctor/` – source code (cli.py entry point, common.py shared types, each tool in its own module)
- `tests/` – pytest tests (test_*.py per module)
- `sandbox/` – real test environment (sandbox/work/ is in .gitignore)

## Rules
- Python 3.10+, type hints required
- Business logic stays out of cli.py; each tool exports `run(path, **options) -> Result`
- No shell=True in subprocess; never print env variable values
- pathlib everywhere, encoding="utf-8" errors="replace"
- Tests: `pytest -q`, Lint: `ruff check .`
- Conventional Commits format

## Commands
```bash
pip install -e ".[dev]"
pytest -q
ruff check .
devdoctor --help
```
