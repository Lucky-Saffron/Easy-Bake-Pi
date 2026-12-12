"""Tests for session directory creation and metadata."""
import json

from wimapper.capture.session import create_session, write_metadata


def test_create_session_layout(tmp_path):
    a = create_session(tmp_path)
    b = create_session(tmp_path)
    assert a.is_dir() and b.is_dir() and a != b
    write_metadata(a, operator="test", clock_offset=1.5)
    data = json.loads((a / "metadata.json").read_text())
    assert data["operator"] == "test" and data["clock_offset"] == 1.5
