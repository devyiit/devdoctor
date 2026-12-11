"""Tests for common module."""

from io import StringIO
from pathlib import Path

from rich.console import Console

from devdoctor.common import Finding, Level, Result, pl, render, resolve_path, should_skip_dir


def test_finding_creation():
    f = Finding(level=Level.ERROR, message="test", file="a.py", line=10)
    assert f.level == Level.ERROR
    assert f.file == "a.py"


def test_result_defaults():
    r = Result(title="test")
    assert r.exit_code == 0
    assert r.findings == []


def test_render_no_findings():
    r = Result(title="test", summary="all good")
    buf = StringIO()
    c = Console(file=buf, force_terminal=True, width=80)
    render(r, c)
    assert "all good" in buf.getvalue()


def test_render_with_findings():
    r = Result(title="t", findings=[Finding(Level.WARNING, "oops")])
    buf = StringIO()
    c = Console(file=buf, force_terminal=True, width=80)
    render(r, c)
    assert "oops" in buf.getvalue()


def test_resolve_path_none():
    assert resolve_path(None) == Path.cwd()


def test_resolve_path_given():
    p = resolve_path(".")
    assert p.is_absolute()


def test_pl_singular():
    assert pl(1, "change") == "1 change"
    assert pl(1, "author") == "1 author"


def test_pl_plural():
    assert pl(0, "change") == "0 changes"
    assert pl(2, "change") == "2 changes"
    assert pl(10, "author") == "10 authors"


def test_should_skip_dir_known_names():
    assert should_skip_dir("node_modules")
    assert should_skip_dir(".venv")
    assert should_skip_dir("__pycache__")
    assert should_skip_dir(".git")
    assert should_skip_dir("site-packages")
    assert not should_skip_dir("src")
    assert not should_skip_dir("lib")


def test_should_skip_dir_venv_pattern():
    assert should_skip_dir("my_venv_py310")
    assert should_skip_dir("project_venv")
    assert not should_skip_dir("adventure")


def test_should_skip_dir_egg_info():
    assert should_skip_dir("devdoctor.egg-info")
    assert should_skip_dir("some_pkg.egg-info")


def test_should_skip_dir_pyvenv_cfg(tmp_path: Path):
    custom = tmp_path / "custom_env"
    custom.mkdir()
    assert not should_skip_dir("custom_env", custom)
    (custom / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
    assert should_skip_dir("custom_env", custom)
