"""Tests for hotspots."""

import subprocess
from pathlib import Path

from devdoctor.hotspots import COMMENT_TODO_RE, run


def _init_repo(path: Path, commits: int = 3) -> None:
    """Create a temp git repo with some commits."""
    subprocess.run(["git", "init", "-b", "main"], cwd=path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Alice", "-c", "user.email=a@test.com",
         "commit", "--allow-empty", "-m", "init"],
        cwd=path, capture_output=True,
    )
    for i in range(commits):
        f = path / f"file{i}.py"
        f.write_text(f"# version {i}\n", encoding="utf-8")
        subprocess.run(["git", "add", f"file{i}.py"], cwd=path, capture_output=True)
        author = "Alice" if i % 2 == 0 else "Bob"
        email = "a@test.com" if i % 2 == 0 else "b@test.com"
        subprocess.run(
            ["git", "-c", f"user.name={author}", "-c", f"user.email={email}",
             "commit", "-m", f"commit {i}"],
            cwd=path, capture_output=True,
        )


def test_not_git_repo(tmp_path: Path):
    result = run(tmp_path)
    assert result.exit_code == 1
    assert any("not a git" in f.message.lower() for f in result.findings)


def test_empty_repo(tmp_path: Path):
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, capture_output=True)
    result = run(tmp_path)
    # No commits → warning
    assert any("no commits" in f.message.lower() or "empty" in (result.summary or "").lower()
               for f in result.findings)


def test_repo_with_commits(tmp_path: Path):
    _init_repo(tmp_path, commits=4)
    result = run(tmp_path)
    assert result.exit_code == 0
    assert len(result.findings) > 0


def test_html_output(tmp_path: Path):
    _init_repo(tmp_path, commits=3)
    html_file = tmp_path / "report.html"
    run(tmp_path, html_path=html_file)
    assert html_file.is_file()
    content = html_file.read_text(encoding="utf-8")
    assert "<table>" in content


def test_multiple_authors(tmp_path: Path):
    """When a file has multiple authors, 'Most Authors' section should appear."""
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, capture_output=True)
    shared = tmp_path / "shared.py"
    shared.write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "shared.py"], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Alice", "-c", "user.email=a@test.com",
         "commit", "-m", "v1"],
        cwd=tmp_path, capture_output=True,
    )
    shared.write_text("v2\n", encoding="utf-8")
    subprocess.run(["git", "add", "shared.py"], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Bob", "-c", "user.email=b@test.com",
         "commit", "-m", "v2"],
        cwd=tmp_path, capture_output=True,
    )
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "Most Authors" in msgs


def test_todo_detection(tmp_path: Path):
    _init_repo(tmp_path, commits=1)
    todo_file = tmp_path / "todo.py"
    todo_file.write_text("# TODO: fix this\n# FIXME: broken\n", encoding="utf-8")
    subprocess.run(["git", "add", "todo.py"], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Dev", "-c", "user.email=d@test.com",
         "commit", "-m", "add todos"],
        cwd=tmp_path, capture_output=True,
    )
    result = run(tmp_path)
    msgs = " ".join(f.message for f in result.findings)
    assert "TODO" in msgs or "FIXME" in msgs


def test_skip_tests_dir(tmp_path: Path):
    """TODOs in tests/ should be excluded by default."""
    _init_repo(tmp_path, commits=1)
    # TODO in source
    src = tmp_path / "src.py"
    src.write_text("# TODO: real issue\n", encoding="utf-8")
    # TODO in tests/
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_foo.py").write_text("# TODO: test fixture\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Dev", "-c", "user.email=d@test.com",
         "commit", "-m", "add files"],
        cwd=tmp_path, capture_output=True,
    )
    # Default: tests excluded
    result = run(tmp_path)
    todo_files = [f.file for f in result.findings if f.file and "TODO" in f.message]
    assert any("src.py" in (f or "") for f in todo_files)
    assert not any("test_foo" in (f or "") for f in todo_files)

    # With include_tests: tests included
    result2 = run(tmp_path, include_tests=True)
    todo_files2 = [f.file for f in result2.findings if f.file and "TODO" in f.message]
    assert any("test_foo" in (f or "") for f in todo_files2)


def test_nonexistent_path():
    result = run(Path("/nonexistent/repo/xyz"))
    assert result.exit_code == 1


class TestCommentTodoRegex:
    """COMMENT_TODO_RE should only match real comment TODOs."""

    def test_hash_todo(self):
        assert COMMENT_TODO_RE.search("# TODO: fix this")

    def test_hash_fixme(self):
        assert COMMENT_TODO_RE.search("# FIXME: broken")

    def test_slash_todo(self):
        assert COMMENT_TODO_RE.search("// TODO: refactor")

    def test_block_comment_todo(self):
        assert COMMENT_TODO_RE.search("/* TODO: clean up */")

    def test_sql_comment_todo(self):
        assert COMMENT_TODO_RE.search("-- TODO: index")

    def test_html_comment_todo(self):
        assert COMMENT_TODO_RE.search("<!-- TODO: fix -->")

    def test_todo_with_paren(self):
        assert COMMENT_TODO_RE.search("// FIXME(ali) broken")

    def test_todo_with_space(self):
        assert COMMENT_TODO_RE.search("# TODO fix later")

    def test_reject_regex_definition(self):
        assert not COMMENT_TODO_RE.search('TODO_RE = re.compile(r"TODO")')

    def test_reject_string_literal(self):
        assert not COMMENT_TODO_RE.search("help='TODO scan'")

    def test_reject_code_comment_about_todos(self):
        assert not COMMENT_TODO_RE.search("# Collect all TODO locations first")

    def test_reject_readme_prose(self):
        assert not COMMENT_TODO_RE.search("TODO taramasi yapar")

    def test_reject_variable_name(self):
        assert not COMMENT_TODO_RE.search("todo_count = 5")

    def test_reject_bare_todo_in_code(self):
        assert not COMMENT_TODO_RE.search('print("TODO")')


def test_skip_doc_files(tmp_path: Path):
    """TODOs in .md/.txt/.rst should be excluded by default."""
    _init_repo(tmp_path, commits=1)
    (tmp_path / "src.py").write_text("# TODO: real\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("<!-- TODO: doc note -->\n", encoding="utf-8")
    (tmp_path / "info.txt").write_text("# TODO: text note\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Dev", "-c", "user.email=d@test.com",
         "commit", "-m", "add files"],
        cwd=tmp_path, capture_output=True,
    )
    result = run(tmp_path)
    todo_files = [f.file for f in result.findings if f.file and "TODO" in f.message]
    assert any("src.py" in (f or "") for f in todo_files)
    assert not any(".md" in (f or "") for f in todo_files)
    assert not any(".txt" in (f or "") for f in todo_files)

    result2 = run(tmp_path, include_docs=True)
    todo_files2 = [f.file for f in result2.findings if f.file and "TODO" in f.message]
    assert any("notes.md" in (f or "") for f in todo_files2)


def test_single_author_hides_most_authors(tmp_path: Path):
    """Single-author repo should not show 'Most Authors' section."""
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, capture_output=True)
    for i in range(3):
        f = tmp_path / f"file{i}.py"
        f.write_text(f"x = {i}\n", encoding="utf-8")
        subprocess.run(["git", "add", f"file{i}.py"], cwd=tmp_path, capture_output=True)
        subprocess.run(
            ["git", "-c", "user.name=Solo", "-c", "user.email=s@test.com",
             "commit", "-m", f"commit {i}"],
            cwd=tmp_path, capture_output=True,
        )
    result = run(tmp_path)
    msgs = [f.message for f in result.findings]
    assert not any("Most Authors" in m for m in msgs)
    assert any("Single-author" in m for m in msgs)
    assert "0 multi-author files" in (result.summary or "")


def test_plural_messages(tmp_path: Path):
    """'1 change' (singular) vs '3 changes' (plural)."""
    _init_repo(tmp_path, commits=3)
    result = run(tmp_path)
    msgs = [f.message for f in result.findings if f.file]
    assert any("1 change" == m for m in msgs)
    assert not any("1 changes" == m for m in msgs)
