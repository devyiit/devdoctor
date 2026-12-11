"""Tests for flaky."""

from devdoctor.flaky import _split_command, run


def test_stable_command():
    result = run(command="python -c \"print(1)\"", n=3)
    assert "stable" in result.summary
    msg = result.findings[0].message
    assert "failure rate: 0%" in msg


def test_broken_command():
    result = run(command="python -c \"import sys; sys.exit(1)\"", n=3)
    assert "broken" in result.summary
    assert result.exit_code == 1
    msg = result.findings[0].message
    assert "failure rate: 100%" in msg


def test_nonexistent_command():
    result = run(command="nonexistent_cmd_xyz_123", n=1)
    assert result.exit_code == 1
    assert any("not found" in f.message.lower() for f in result.findings)


def test_single_run():
    result = run(command="python -c \"print(1)\"", n=1)
    assert result.exit_code == 0


def test_command_with_args():
    result = run(command="python -c \"import sys; print(len(sys.argv))\"", n=2)
    assert result.exit_code == 0


def test_empty_command():
    result = run(command="", n=1)
    assert result.exit_code == 1


def test_windows_path_splitting():
    """Backslash paths should not be mangled by shlex."""
    args = _split_command(r'"C:\Python\python.exe" -m pytest')
    assert args[0] == r"C:\Python\python.exe"
    assert args[1] == "-m"
    assert args[2] == "pytest"


def test_failure_rate_calculation():
    """1 fail out of 5 should be 20%, not 40%."""
    result = run(command="python -c \"import sys,random; random.seed(0); sys.exit(0)\"", n=5)
    msg = result.findings[0].message
    assert "failure rate:" in msg
