"""Tests for logs."""

from pathlib import Path

from devdoctor.common import Level
from devdoctor.logs import _mask, run


def test_nonexistent_file():
    result = run(Path("/nonexistent/app.log"))
    assert result.exit_code == 1


def test_empty_file(tmp_path: Path):
    f = tmp_path / "empty.log"
    f.write_text("", encoding="utf-8")
    result = run(f)
    assert result.exit_code == 0
    assert "0 lines" in result.summary


def test_repeated_patterns(tmp_path: Path):
    f = tmp_path / "app.log"
    lines = ["ERROR: connection failed at 192.168.1.1\n"] * 50
    lines += ["INFO: request ok\n"] * 30
    f.write_text("".join(lines), encoding="utf-8")
    result = run(f)
    assert "80 lines" in result.summary
    assert result.findings[0].message.startswith("[50x]")


def test_uuid_masked(tmp_path: Path):
    f = tmp_path / "app.log"
    f.write_text("user 550e8400-e29b-41d4-a716-446655440000 logged in\n", encoding="utf-8")
    result = run(f)
    assert any("<UUID>" in fi.message for fi in result.findings)


def test_timestamp_masked(tmp_path: Path):
    f = tmp_path / "app.log"
    f.write_text("2024-01-15T10:30:00Z something happened\n", encoding="utf-8")
    result = run(f)
    assert any("<TS>" in fi.message for fi in result.findings)


def test_top_parameter(tmp_path: Path):
    f = tmp_path / "app.log"
    # Use text prefixes so lines don't all collapse into one pattern
    lines = []
    for i in range(50):
        prefix = chr(ord("a") + (i % 26))
        lines.append(f"{prefix}_pattern: data\n")
    f.write_text("".join(lines), encoding="utf-8")
    result = run(f, top=5)
    assert len(result.findings) == 5


def test_ip_masked(tmp_path: Path):
    f = tmp_path / "app.log"
    f.write_text("connection from 10.0.0.1 refused\n", encoding="utf-8")
    result = run(f)
    assert any("<IP>" in fi.message for fi in result.findings)


def test_number_with_unit_masked():
    """5329ms and 3992ms should produce the same masked pattern."""
    a = _mask("timed out after 5329ms")
    b = _mask("timed out after 3992ms")
    assert a == b
    assert "<NUM>ms" in a


def test_number_grouping(tmp_path: Path):
    """Lines differing only by numbers should group into one pattern."""
    f = tmp_path / "app.log"
    lines = [
        "ERROR Connection to 10.0.0.1 timed out after 5329ms\n",
        "ERROR Connection to 10.0.0.2 timed out after 3992ms\n",
        "ERROR Connection to 10.0.0.3 timed out after 1234ms\n",
    ]
    f.write_text("".join(lines), encoding="utf-8")
    result = run(f, top=5)
    assert len(result.findings) == 1
    assert "[3x]" in result.findings[0].message


def test_error_level_detection(tmp_path: Path):
    f = tmp_path / "app.log"
    f.write_text("ERROR something broke\nWARN disk full\nINFO ok\n", encoding="utf-8")
    result = run(f)
    levels = {fi.level for fi in result.findings}
    assert Level.ERROR in levels
    assert Level.WARNING in levels
    assert Level.INFO in levels


def test_syslog_timestamp_masked():
    masked = _mask("Dec 11 14:03:22 myhost sshd[1234]: accepted")
    assert "<TS>" in masked


def test_epoch_masked():
    masked = _mask("timestamp=1702300000 event=login")
    assert "<EPOCH>" in masked


def test_email_masked():
    masked = _mask("user alice@example.com logged in")
    assert "<EMAIL>" in masked


def test_decimal_number_masked():
    masked = _mask("latency 12.5s response")
    assert "<NUM>s" in masked
