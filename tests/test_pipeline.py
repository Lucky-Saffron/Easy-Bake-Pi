"""End-to-end test: a synthetic capture session produces a readable KML/KMZ map."""
import json
import math
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

from fixtures.make_session import AP_MAC, CLIENT_MAC, build_session

from wimapper.process.run_process import main, process_session

NS = {"k": "http://www.opengis.net/kml/2.2"}


def _parse(path):
    with zipfile.ZipFile(path) as z:
        return ET.fromstring(z.read("doc.kml"))


def _coords(text):
    """Parse a KML coordinates string into a list of (lon, lat) float pairs."""
    return [tuple(map(float, c.split(",")[:2])) for c in text.split()]


def test_pipeline_produces_readable_kml(tmp_path):
    session_dir = build_session(tmp_path)
    out = tmp_path / "map.kmz"

    process_session(session_dir, out)

    root = _parse(out)

    # The walked path is present with many points (one per detected step).
    line = root.find(".//k:LineString/k:coordinates", NS)
    assert line is not None
    path_pts = _coords(line.text)
    assert len(path_pts) > 10

    # The floor-plan polygon is roughly square: its bounding box is near 1:1.
    poly_coords = root.find(".//k:Polygon//k:coordinates", NS)
    assert poly_coords is not None
    poly_pts = _coords(poly_coords.text)
    lons = [p[0] for p in poly_pts]
    lats = [p[1] for p in poly_pts]
    min_lon, max_lon, min_lat, max_lat = min(lons), max(lons), min(lats), max(lats)
    # Compare physical metres, not raw degrees: a degree of longitude is
    # narrower than a degree of latitude away from the equator.
    mean_lat_rad = math.radians((min_lat + max_lat) / 2.0)
    width_m = (max_lon - min_lon) * 111_320.0 * math.cos(mean_lat_rad)
    height_m = (max_lat - min_lat) * 111_320.0
    assert width_m > 0 and height_m > 0
    assert abs(width_m - height_m) / max(width_m, height_m) < 0.35

    # Both devices are placed, with their MACs in the balloon, inside the
    # polygon's bounding box.
    placemarks = root.findall(".//k:Placemark", NS)
    found_macs = set()
    for pm in placemarks:
        desc = pm.findtext("k:description", default="", namespaces=NS)
        point = pm.find("k:Point/k:coordinates", NS)
        matched = [mac for mac in (AP_MAC, CLIENT_MAC) if mac in desc]
        if not matched or point is None:
            continue
        lon, lat = map(float, point.text.split(",")[:2])
        assert min_lon - 1e-6 <= lon <= max_lon + 1e-6
        assert min_lat - 1e-6 <= lat <= max_lat + 1e-6
        found_macs.update(matched)

    assert found_macs == {AP_MAC, CLIENT_MAC}


def test_pipeline_without_kismetdb_has_path_and_no_devices(tmp_path):
    """No discoverable kismetdb: the map still has the path and floor plan, just no devices."""
    session_dir = build_session(tmp_path)
    # Point metadata at a folder with no .kismet file so nothing is auto-discovered.
    empty = tmp_path / "empty-kismet"
    empty.mkdir()
    meta_path = session_dir / "metadata.json"
    meta = json.loads(meta_path.read_text())
    meta["kismet_log_dir"] = str(empty)
    meta_path.write_text(json.dumps(meta))
    out = tmp_path / "map.kmz"

    process_session(session_dir, out, kismetdb=None)

    root = _parse(out)
    assert root.find(".//k:LineString/k:coordinates", NS) is not None
    assert root.find(".//k:Polygon//k:coordinates", NS) is not None
    for pm in root.findall(".//k:Placemark", NS):
        desc = pm.findtext("k:description", default="", namespaces=NS)
        assert AP_MAC not in desc and CLIENT_MAC not in desc


def test_cli_missing_session_file_is_friendly(tmp_path, monkeypatch, capsys):
    """A missing imu.csv gives a short message and non-zero exit, not a traceback."""
    session_dir = build_session(tmp_path)
    (session_dir / "imu.csv").unlink()
    monkeypatch.setattr(sys, "argv", ["wimapper-map", str(session_dir), str(tmp_path / "map.kmz")])

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code != 0
    err = capsys.readouterr().err
    assert "imu.csv" in err and "Traceback" not in err


def test_cli_bad_kismetdb_is_friendly(tmp_path, monkeypatch, capsys):
    """A bad --kismetdb path gives a short message and non-zero exit, not a traceback."""
    session_dir = build_session(tmp_path)
    bad = tmp_path / "nope" / "x.kismet"
    monkeypatch.setattr(
        sys, "argv", ["wimapper-map", str(session_dir), str(tmp_path / "map.kmz"), "--kismetdb", str(bad)]
    )

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code != 0
    err = capsys.readouterr().err
    assert "Kismet" in err and "Traceback" not in err
