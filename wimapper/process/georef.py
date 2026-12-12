"""Georeferencing: tie the local metre frame to lat/lon using the pre-entry GPS track.

GPS log format (written by capture): JSON lines, one fix per line::

    {"t": 1765500000.0, "lat": 51.5, "lon": -0.12, "speed": 1.3, "track": 12.0, "fix": true}

A line with ``"fix": false`` (other keys optional) records a lost fix.

Local frame convention (matches the PDR trajectory): origin (0, 0); +x = initial
forward (the direction of travel at the door); +y = 90 degrees counter-clockwise of
that, i.e. to the left. ``heading_deg`` is the compass bearing of +x (0 = north,
90 = east, clockwise).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from wimapper.model import GeoAnchor, GpsFix

_M_PER_DEG_LAT = 111_320.0  # metres per degree of latitude (spherical approximation)
_MIN_BASELINE_M = 3.0  # fixes closer than this to the anchor are too noisy for a bearing


def load_gps(path: str | Path) -> list[GpsFix]:
    """Parse a JSON-lines GPS log into time-ordered fixes; no-fix lines are kept with fix=False."""
    fixes: list[GpsFix] = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
            t = float(d["t"])
            ok = bool(d.get("fix")) and d.get("lat") is not None and d.get("lon") is not None
            speed, track = d.get("speed"), d.get("track")
            fix = GpsFix(
                t=t,
                lat=float(d["lat"]) if ok else float("nan"),
                lon=float(d["lon"]) if ok else float("nan"),
                speed=None if speed is None else float(speed),
                track=None if track is None else float(track),
                fix=ok,
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            continue  # unreadable/corrupt line: skip rather than abort the load
        fixes.append(fix)
    fixes.sort(key=lambda f: f.t)
    return fixes


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial great-circle bearing from point 1 to point 2, degrees clockwise from north."""
    p1, p2, dl = map(math.radians, (lat1, lat2, lon2 - lon1))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360.0


def _dist_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Approximate distance in metres (equirectangular)."""
    dn = (lat2 - lat1) * _M_PER_DEG_LAT
    de = (lon2 - lon1) * _M_PER_DEG_LAT * math.cos(math.radians(lat1))
    return math.hypot(dn, de)


def compute_anchor(fixes: list[GpsFix]) -> GeoAnchor:
    """Anchor at the last valid fix, heading = bearing of the approach into it.

    The bearing runs from the most recent earlier valid fix at least a few metres
    back (so GPS jitter does not dominate). The magnetometer is never used. Returns
    ``valid=False`` (never raises) when there is no fix, or no earlier fix to give a direction.
    """
    good = sorted((f for f in fixes if f.fix), key=lambda f: f.t)
    if not good:
        return GeoAnchor(lat=0.0, lon=0.0, heading_deg=0.0, valid=False)
    last = good[-1]
    for prev in reversed(good[:-1]):
        if _dist_m(prev.lat, prev.lon, last.lat, last.lon) >= _MIN_BASELINE_M:
            heading = _bearing_deg(prev.lat, prev.lon, last.lat, last.lon)
            return GeoAnchor(lat=last.lat, lon=last.lon, heading_deg=heading, valid=True)
    return GeoAnchor(lat=last.lat, lon=last.lon, heading_deg=0.0, valid=False)


def local_to_latlon(x: float, y: float, anchor: GeoAnchor) -> tuple[float, float]:
    """Map PDR-frame metres (+x forward, +y left) to (lat, lon).

    +x points along the compass bearing ``anchor.heading_deg``; +y is 90 degrees
    counter-clockwise of it.
    """
    h = math.radians(anchor.heading_deg)
    east = x * math.sin(h) - y * math.cos(h)
    north = x * math.cos(h) + y * math.sin(h)
    lat = anchor.lat + north / _M_PER_DEG_LAT
    lon = anchor.lon + east / (_M_PER_DEG_LAT * math.cos(math.radians(anchor.lat)))
    return lat, lon
