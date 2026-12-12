"""Tests for the KML/KMZ exporter (they parse the real XML that is written)."""
import xml.etree.ElementTree as ET
import zipfile

from wimapper.model import Device, DevicePosition, GeoAnchor, TrajectoryPoint
from wimapper.process.kml_export import export_kml

NS = {"k": "http://www.opengis.net/kml/2.2"}
ANCHOR = GeoAnchor(lat=51.0, lon=-1.0, heading_deg=90.0, valid=True)
TRAJ = [TrajectoryPoint(t=i, x=float(i), y=0.0, heading=0.0) for i in range(5)]
POLY = [(0, 0), (4, 0), (4, 3), (0, 3), (0, 0)]


def _dev(mac, enc="WPA2", ssid="Office"):
    return Device(mac=mac, kind="ap", vendor="Acme", encryption=enc, channel=6,
                  ssid=ssid, associated=("aa:aa:aa:aa:aa:01",), observations=())


def _pos(mac, placed=True):
    return DevicePosition(mac=mac, x=2.0, y=1.0,
                          uncertainty_m=2.5 if placed else 0.0, placed=placed)


def _parse(path):
    if str(path).endswith(".kmz"):
        with zipfile.ZipFile(path) as z:
            return ET.fromstring(z.read("doc.kml"))
    return ET.parse(path).getroot()


def _placemarks(root):
    return root.findall(".//k:Placemark", NS)


def _desc(pm):
    return pm.findtext("k:description", default="", namespaces=NS)


def test_kml_has_path_polygon_and_device_balloons(tmp_path):
    out = tmp_path / "m.kml"
    devs = [_dev("11:22:33:44:55:66", "WPA2"), _dev("66:55:44:33:22:11", "WEP")]
    export_kml(TRAJ, POLY, [_pos(d.mac) for d in devs], devs, ANCHOR, str(out))
    root = _parse(out)
    assert len(root.findall(".//k:LineString", NS)) == 1
    assert len(root.findall(".//k:Polygon", NS)) == 1
    descs = [_desc(pm) for pm in _placemarks(root)]
    for d in devs:
        match = [x for x in descs if d.mac in x]
        assert len(match) == 1
        assert d.encryption in match[0]
        assert "Acme" in match[0] and "2.5" in match[0] and "Office" in match[0]
    lon, lat, _ = root.find(".//k:LineString/k:coordinates", NS).text.split()[0].split(",")
    assert abs(float(lat) - 51.0) < 0.01  # georeferenced, not local metres


def test_local_fallback_when_anchor_invalid(tmp_path):
    out = tmp_path / "m.kml"
    bad = GeoAnchor(lat=0.0, lon=0.0, heading_deg=0.0, valid=False)
    d = _dev("11:22:33:44:55:66")
    export_kml(TRAJ, POLY, [_pos(d.mac)], [d], bad, str(out))
    root = _parse(out)
    notes = [pm for pm in _placemarks(root)
             if "local" in _desc(pm).lower() and "not georeferenced" in _desc(pm).lower()]
    assert len(notes) == 1
    assert len(root.findall(".//k:LineString", NS)) == 1


def test_unplaced_device_not_rendered_as_point(tmp_path):
    out = tmp_path / "m.kml"
    d = _dev("11:22:33:44:55:66")
    export_kml(TRAJ, POLY, [_pos(d.mac, placed=False)], [d], ANCHOR, str(out))
    assert not any(d.mac in _desc(pm) for pm in _placemarks(_parse(out)))
    assert not _parse(out).findall(".//k:Point", NS)


def test_degenerate_polygon_and_empty_path_tolerated(tmp_path):
    out = tmp_path / "m.kml"
    export_kml([], [(0, 0), (1, 1)], [], [], ANCHOR, str(out))
    root = _parse(out)
    assert not root.findall(".//k:Polygon", NS)


def test_kmz_with_imagery_overlay(tmp_path):
    out = tmp_path / "m.kmz"
    img = tmp_path / "plan.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")
    d = _dev("11:22:33:44:55:66")
    export_kml(TRAJ, POLY, [_pos(d.mac)], [d], ANCHOR, str(out),
               imagery=(str(img), (51.001, 51.0, -0.999, -1.0)))
    root = _parse(out)
    assert len(root.findall(".//k:GroundOverlay", NS)) == 1
    assert root.findtext(".//k:GroundOverlay/k:LatLonBox/k:north", namespaces=NS) == "51.001"
