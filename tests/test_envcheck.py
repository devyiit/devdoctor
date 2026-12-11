"""Tests for envcheck."""

import subprocess
from pathlib import Path

from devdoctor.envcheck import run


def test_empty_dir(tmp_path: Path):
    result = run(tmp_path)
    assert result.exit_code == 0


def test_py_file_no_example(tmp_path: Path):
    (tmp_path / "app.py").write_text('import os\nval = os.getenv("API_KEY")\n', encoding="utf-8")
    result = run(tmp_path)
    # No .env.example → no comparison possible for code-vs-example
    assert result.exit_code == 0


def test_code_var_not_in_example(tmp_path: Path):
    (tmp_path / "app.py").write_text('import os\nos.getenv("SECRET")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("DB_URL=xxx\n", encoding="utf-8")
    result = run(tmp_path)
    msgs = [f.message for f in result.findings]
    assert any("SECRET" in m and "not in .env.example" in m for m in msgs)


def test_example_var_not_in_code(tmp_path: Path):
    (tmp_path / ".env.example").write_text("UNUSED_VAR=xxx\n", encoding="utf-8")
    result = run(tmp_path)
    msgs = [f.message for f in result.findings]
    assert any("UNUSED_VAR" in m and "not found in code" in m for m in msgs)


def test_node_modules_skipped(tmp_path: Path):
    nm = tmp_path / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("process.env.INTERNAL_VAR\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "INTERNAL_VAR" not in msgs


def test_env_missing_var(tmp_path: Path):
    (tmp_path / ".env.example").write_text("DB_HOST=localhost\n", encoding="utf-8")
    (tmp_path / ".env").write_text("# empty\n", encoding="utf-8")
    (tmp_path / "app.py").write_text('import os\nos.getenv("DB_HOST")\n', encoding="utf-8")
    result = run(tmp_path)
    assert result.exit_code == 1
    msgs = [f.message for f in result.findings]
    assert any("missing from .env" in m for m in msgs)


def test_nonexistent_dir():
    result = run(Path("/nonexistent/path/xyz"))
    assert result.exit_code == 1


def test_js_process_env(tmp_path: Path):
    (tmp_path / "app.js").write_text("const x = process.env.NODE_ENV;\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("OTHER=1\n", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "NODE_ENV" in msgs


def test_dynamic_py_key(tmp_path: Path):
    (tmp_path / "app.py").write_text(
        'import os\nos.getenv(f"PREFIX_{x}")\nos.getenv(var_name)\n',
        encoding="utf-8",
    )
    result = run(tmp_path)
    dynamic = [f for f in result.findings if "cannot analyze" in f.message.lower()]
    assert len(dynamic) >= 2
    assert all(f.file == "app.py" for f in dynamic)
    assert all(f.line is not None for f in dynamic)


def test_dynamic_js_key(tmp_path: Path):
    (tmp_path / "app.js").write_text(
        "const v = process.env[key];\n", encoding="utf-8"
    )
    result = run(tmp_path)
    dynamic = [f for f in result.findings if "cannot analyze" in f.message.lower()]
    assert len(dynamic) == 1


def test_pyvenv_cfg_dir_skipped(tmp_path: Path):
    """A directory containing pyvenv.cfg should be treated as a venv and skipped."""
    custom_venv = tmp_path / "my_custom_env"
    custom_venv.mkdir()
    (custom_venv / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
    lib = custom_venv / "lib"
    lib.mkdir()
    (lib / "helper.py").write_text('import os\nos.getenv("VENV_SECRET")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "VENV_SECRET" not in msgs


def test_site_packages_skipped(tmp_path: Path):
    """Files under site-packages should be skipped."""
    sp = tmp_path / "some_env" / "lib" / "site-packages" / "pkg"
    sp.mkdir(parents=True)
    (sp / "mod.py").write_text('import os\nos.getenv("PKG_VAR")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "PKG_VAR" not in msgs


def test_tests_excluded_by_default(tmp_path: Path):
    """Test dirs should be excluded from env scan by default."""
    (tmp_path / "app.py").write_text('import os\nos.getenv("APP_VAR")\n', encoding="utf-8")
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_app.py").write_text('import os\nos.getenv("TEST_VAR")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "APP_VAR" in msgs
    assert "TEST_VAR" not in msgs


def test_tests_included_with_flag(tmp_path: Path):
    """With include_tests=True, test dirs should be scanned."""
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_app.py").write_text('import os\nos.getenv("TEST_VAR")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path, include_tests=True)
    msgs = " ".join(f.message for f in result.findings)
    assert "TEST_VAR" in msgs


def test_venv_name_pattern_skipped(tmp_path: Path):
    """Directories with 'venv' in name should be skipped."""
    custom = tmp_path / "project_venv_py310"
    custom.mkdir()
    (custom / "script.py").write_text('import os\nos.getenv("INNER_VAR")\n', encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "INNER_VAR" not in msgs


def test_git_tracked_node_modules_skipped(tmp_path: Path):
    """node_modules tracked in git should still be excluded from env scan."""
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Dev", "-c", "user.email=d@test.com",
         "commit", "--allow-empty", "-m", "init"],
        cwd=tmp_path, capture_output=True,
    )
    nm = tmp_path / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("process.env.NM_SECRET\n", encoding="utf-8")
    (tmp_path / "app.js").write_text("process.env.APP_VAR\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Dev", "-c", "user.email=d@test.com",
         "commit", "-m", "add files"],
        cwd=tmp_path, capture_output=True,
    )
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "NM_SECRET" not in msgs
    assert "APP_VAR" in msgs
