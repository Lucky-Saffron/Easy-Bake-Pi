"""Tests for the gpsd logger using a fake gpsd line stream (no gpsd, no network)."""
import json
import threading

from wimapper.capture.gps_logger import run_gps_logger
from wimapper.process.georef import load_gps


def _fake_source(stop, lines):
    def source():
        yield '{"class":"VERSION","release":"3.25"}'
        yield None  # idle tick (socket timeout)
        for line in lines:
            yield line
        stop.set()
    return source


def test_gps_logger_round_trips_through_load_gps(tmp_path):
    stop = threading.Event()
    lines = [
        json.dumps({"class": "TPV", "mode": 3, "lat": 40.0, "lon": -105.0, "speed": 1.2, "track": 90.0}),
        json.dumps({"class": "TPV", "mode": 1}),
        json.dumps({"class": "TPV", "mode": 2, "lat": 40.1, "lon": -105.1}),
        "not json at all",
    ]
    out = tmp_path / "gps.jsonl"
    run_gps_logger(out, stop, source_factory=_fake_source(stop, lines))
    fixes = load_gps(out)
    assert len(fixes) == 3
    assert [f.fix for f in fixes] == [True, False, True]
    assert fixes[0].lat == 40.0 and fixes[0].speed == 1.2 and fixes[0].track == 90.0
    assert fixes[2].speed is None and fixes[2].track is None


def test_gps_logger_survives_source_errors(tmp_path):
    stop = threading.Event()
    calls = []

    def source():
        calls.append(1)
        if len(calls) == 1:
            raise OSError("gpsd not up")
        yield json.dumps({"class": "TPV", "mode": 3, "lat": 1.0, "lon": 2.0})
        stop.set()

    out = tmp_path / "gps.jsonl"
    run_gps_logger(out, stop, source_factory=source, retry_s=0.01)
    assert len(load_gps(out)) == 1
