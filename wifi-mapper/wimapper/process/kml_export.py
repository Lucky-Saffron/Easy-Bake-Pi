"""KML/KMZ export of the walked path, floor-plan polygon and placed devices."""
import html
import os

import simplekml

from wimapper.process.georef import local_to_latlon

# Without a GPS anchor, 1 local metre is drawn as this many degrees from (0, 0).
_DEG_PER_M = 1.0 / 111_320.0


def _balloon(device, pos):
    """HTML description for one device: identity, security and position quality."""
    rows = [
        ("MAC", device.mac),
        ("Vendor", device.vendor),
        ("Kind", device.kind),
        ("Encryption", device.encryption),
        ("Channel", device.channel),
        ("SSID", device.ssid or "(none)"),
        ("Associations", ", ".join(device.associated) or "(none)"),
        ("Uncertainty (m)", f"{pos.uncertainty_m:.1f}"),
    ]
    return "<br/>".join(f"<b>{k}</b>: {html.escape(str(v))}" for k, v in rows)


def export_kml(traj, polygon, positions, devices, anchor, out_path, imagery=None):
    """Write the survey map to ``out_path`` (``.kmz`` -> KMZ, otherwise KML).

    ``traj``/``polygon``/``positions`` share the PDR local frame. With a valid
    ``anchor`` they are converted to lat/lon; otherwise they are drawn as a flat
    local projection and a note placemark says so. Unplaced devices have no real
    position, so they are skipped. ``imagery`` is ``(image_path, (n, s, e, w))``.
    """
    if anchor.valid:
        def conv(x, y):
            lat, lon = local_to_latlon(x, y, anchor)
            return (lon, lat)
    else:
        def conv(x, y):
            return (x * _DEG_PER_M, y * _DEG_PER_M)

    kml = simplekml.Kml(name="WiMapper survey")
    if not anchor.valid:
        note = kml.newpoint(name="Note: local coordinates", coords=[(0.0, 0.0)])
        note.description = ("Coordinates are local (metres from the start point), "
                            "not georeferenced: no usable GPS fix was available.")

    if traj:
        line = kml.newlinestring(name="Walked path",
                                 coords=[conv(p.x, p.y) for p in traj])
        line.style.linestyle.width = 3

    # A polygon needs at least 3 distinct vertices; skip degenerate rings.
    ring = [conv(x, y) for x, y in polygon]
    if len(set(ring)) >= 3:
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        kml.newpolygon(name="Floor plan", outerboundaryis=ring)

    by_mac = {d.mac: d for d in devices}
    for pos in positions:
        device = by_mac.get(pos.mac)
        if device is None or not pos.placed:
            continue
        pm = kml.newpoint(name=device.ssid or device.mac,
                          coords=[conv(pos.x, pos.y)])
        pm.description = _balloon(device, pos)

    if imagery is not None:
        image_path, (north, south, east, west) = imagery
        overlay = kml.newgroundoverlay(name="Overhead imagery")
        overlay.icon.href = kml.addfile(image_path) if out_path.endswith(".kmz") \
            else os.path.abspath(image_path)
        overlay.latlonbox.north, overlay.latlonbox.south = north, south
        overlay.latlonbox.east, overlay.latlonbox.west = east, west

    if out_path.endswith(".kmz"):
        kml.savekmz(out_path)
    else:
        kml.save(out_path)
