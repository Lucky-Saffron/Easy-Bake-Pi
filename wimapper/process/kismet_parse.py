"""Read a Kismet ``.kismet`` log (plain SQLite) into ``Device`` records.

Metadata comes from the ``devices`` table (a JSON blob per device); the
RSSI-over-time series comes from the ``packets`` table, grouped by source MAC.
Only the Python standard library is used.
"""

import json
import sqlite3
from pathlib import Path

from wimapper.model import Device, DeviceObservation



def _kind(type_str: str) -> str:
    """Map a Kismet device type string (e.g. "Wi-Fi AP") to "ap" or "client"."""
    words = (type_str or "").lower().split()
    return "ap" if "ap" in words else "client"  # clients, bridged, ad-hoc, plain devices -> client


def _encryption(crypt: str) -> str:
    """Map Kismet's crypt string (e.g. "WPA2-PSK") to open/WEP/WPA2/WPA3."""
    c = (crypt or "").upper()
    if "WPA3" in c or "SAE" in c:
        return "WPA3"
    # The brief restricts labels to open/WEP/WPA2/WPA3, so WPA/WPA1 collapsing to "WPA2" is a deliberate concession.
    if "WPA" in c:  # WPA, WPA1 and WPA2 all collapse to the WPA2 label
        return "WPA2"
    if "WEP" in c:
        return "WEP"
    return "open"


def _channel(value) -> int:
    """Parse Kismet's channel field (a string like "6", maybe empty) to an int; 0 if unknown."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return 0


def _ssid(dev: dict) -> str | None:
    """Last beaconed SSID from the dot11 record, or None (clients, hidden SSIDs)."""
    rec = dev.get("dot11.device.last_beaconed_ssid_record") or {}
    ssid = rec.get("dot11.advertisedssid.ssid") or dev.get("dot11.device.last_beaconed_ssid")
    return ssid or None


def _associated(dev: dict, mac: str) -> tuple[str, ...]:
    """BSSID a client last associated with (dot11.device.last_bssid), if any and not itself."""
    bssid = dev.get("dot11.device.last_bssid")
    if bssid and bssid.lower() != mac.lower() and bssid != "00:00:00:00:00:00":
        return (bssid,)
    return ()


def load_devices(kismetdb_path: str | Path) -> list[Device]:
    """Return one ``Device`` per MAC in the kismetdb, observations sorted by time.

    A device with no packets keeps an empty ``observations`` tuple.
    """
    con = sqlite3.connect(f"file:{Path(kismetdb_path)}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT devmac, device FROM devices").fetchall()
        # Packets: epoch time = ts_sec + ts_usec/1e6; signal is dBm (0 = not reported).
        pkts = con.execute(
            "SELECT sourcemac, ts_sec, ts_usec, signal FROM packets "
            "WHERE sourcemac IS NOT NULL AND sourcemac != '' AND signal IS NOT NULL AND signal != 0 ORDER BY ts_sec, ts_usec"
        ).fetchall()
    finally:
        con.close()

    obs: dict[str, list[DeviceObservation]] = {}
    for mac, sec, usec, signal in pkts:
        obs.setdefault(str(mac).lower(), []).append(
            DeviceObservation(t=sec + (usec or 0) / 1e6, rssi=float(signal))
        )

    devices = []
    for devmac, blob in rows:
        try:
            dev = json.loads(blob) if blob else {}
        except (ValueError, TypeError):  # corrupt/compressed/non-UTF8 row: keep going with devmac only
            dev = {}
        if not isinstance(dev, dict):
            dev = {}
        mac = devmac or dev.get("kismet.device.base.macaddr") or ""
        if not mac:
            continue  # no usable identity
        devices.append(
            Device(
                mac=mac,
                kind=_kind(dev.get("kismet.device.base.type", "")),
                vendor=dev.get("kismet.device.base.manuf", "") or "",
                encryption=_encryption(dev.get("kismet.device.base.crypt", "")),
                channel=_channel(dev.get("kismet.device.base.channel")),
                ssid=_ssid(dev),
                associated=_associated(dev, mac),
                observations=tuple(obs.get(mac.lower(), ())),
            )
        )
    return devices
