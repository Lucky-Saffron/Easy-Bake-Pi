"""Tests for the detector's testable, non-radio pieces: logging and
channel-list selection. The sniff loop and airmon-ng calls are thin I/O glue
exercised manually against hardware."""
import csv
import json

from wifi_defense.detection import DeauthEvent
from wifi_defense.detector import EventLogger, choose_logger_format, channels_for_band


def _event():
    return DeauthEvent(
        frame_type="deauth",
        transmitter="11:22:33:44:55:66",
        target="aa:bb:cc:dd:ee:ff",
        bssid="11:22:33:44:55:66",
        reason_code=7,
        rssi=-42,
        channel=6,
        timestamp=1000.0,
    )


def test_choose_logger_format_from_extension():
    assert choose_logger_format("out.csv") == "csv"
    assert choose_logger_format("out.json") == "json"
    assert choose_logger_format("out.jsonl") == "jsonl"
    assert choose_logger_format("out.log") == "csv"  # default


def test_csv_logger_writes_header_and_row(tmp_path):
    path = tmp_path / "events.csv"
    logger = EventLogger(str(path), fmt="csv")
    logger.write(_event())
    logger.close()

    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["frame_type"] == "deauth"
    assert rows[0]["transmitter"] == "11:22:33:44:55:66"
    assert rows[0]["target"] == "aa:bb:cc:dd:ee:ff"
    assert rows[0]["rssi"] == "-42"
    assert rows[0]["channel"] == "6"


def test_jsonl_logger_writes_one_object_per_line(tmp_path):
    path = tmp_path / "events.jsonl"
    logger = EventLogger(str(path), fmt="jsonl")
    logger.write(_event())
    logger.write(_event())
    logger.close()

    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    assert len(lines) == 2
    obj = json.loads(lines[0])
    assert obj["frame_type"] == "deauth"
    assert obj["reason_code"] == 7
    assert obj["reason_text"]  # human text included


def test_json_logger_writes_valid_array(tmp_path):
    path = tmp_path / "events.json"
    logger = EventLogger(str(path), fmt="json")
    logger.write(_event())
    logger.write(_event())
    logger.close()

    data = json.loads(path.read_text())
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["transmitter"] == "11:22:33:44:55:66"


def test_channels_for_band_24ghz():
    chans = channels_for_band("2.4")
    assert 1 in chans and 6 in chans and 11 in chans
    assert all(1 <= c <= 14 for c in chans)


def test_channels_for_band_both_includes_5ghz():
    chans = channels_for_band("both")
    assert 36 in chans
    assert 6 in chans
