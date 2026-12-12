"""Tests for GPS georeferencing."""
import json

from wimapper.model import GeoAnchor, GpsFix
from wimapper.process.georef import compute_anchor, load_gps, local_to_latlon


def _fix(t, lat, lon, ok=True):
    return GpsFix(t=t, lat=lat, lon=lon, speed=1.4, track=None, fix=ok)


def test_heading_from_approach_track():
    # Walking due north: latitude rises ~1.1e-5 deg per metre-ish step.
    fixes = [_fix(t, 51.0 + t * 1.2e-5, -1.0) for t in range(6)]
    anchor = compute_anchor(fixes)
    assert anchor.valid
    assert (anchor.lat, anchor.lon) == (fixes[-1].lat, fixes[-1].lon)
    assert min(anchor.heading_deg, 360 - anchor.heading_deg) < 5
    lat, lon = local_to_latlon(10.0, 0.0, anchor)  # 10 m ahead (+x forward)
    assert lat > anchor.lat
    assert abs((lat - anchor.lat) * 111_320 - 10) < 0.5
    assert abs(lon - anchor.lon) < 1e-7


def test_heading_east_and_left_axis():
    fixes = [_fix(t, 51.0, -1.0 + t * 1.5e-5) for t in range(6)]
    anchor = compute_anchor(fixes)
    assert abs(anchor.heading_deg - 90) < 5
    lat, lon = local_to_latlon(10.0, 0.0, anchor)  # ahead = east
    assert lon > anchor.lon
    lat, lon = local_to_latlon(0.0, 10.0, anchor)  # left of east = north
    assert lat > anchor.lat


def test_pdr_frame_ahead_is_north_left_is_west():
    # PDR frame: +x = initial forward, +y = left (CCW). North approach.
    fixes = [_fix(t, 51.0 + t * 1.2e-5, -1.0) for t in range(6)]
    anchor = compute_anchor(fixes)
    lat, lon = local_to_latlon(5.0, 0.0, anchor)
    assert lat > anchor.lat and abs(lon - anchor.lon) < 1e-7
    lat, lon = local_to_latlon(0.0, 5.0, anchor)
    assert lon < anchor.lon and abs(lat - anchor.lat) < 1e-7


def test_no_fix_returns_invalid_anchor():
    fixes = [_fix(t, 0.0, 0.0, ok=False) for t in range(3)]
    assert compute_anchor(fixes).valid is False
    assert compute_anchor([]).valid is False
    one = compute_anchor([_fix(0, 51.0, -1.0)])  # single fix: no direction
    assert one.valid is False


def test_load_gps_keeps_nofix_rows(tmp_path):
    p = tmp_path / "gps.jsonl"
    rows = [
        {"t": 2.0, "lat": 51.00002, "lon": -1.0, "speed": 1.2, "track": 0.0, "fix": True},
        {"t": 1.0, "lat": 51.00001, "lon": -1.0, "speed": 1.2, "track": 0.0, "fix": True},
        {"t": 1.5, "fix": False},
        {"t": 1.7, "lat": "abc", "lon": -1.0, "fix": True},
    ]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n\nnot json\n")
    fixes = load_gps(p)
    assert [f.t for f in fixes] == [1.0, 1.5, 2.0]
    assert [f.fix for f in fixes] == [True, False, True]
