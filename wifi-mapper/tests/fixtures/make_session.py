"""Builds a synthetic capture session (IMU, GPS, kismetdb) for the end-to-end pipeline test.

The walk is a closed square so loop closure and the floor-plan geometry have
something realistic to work with; two devices are "heard" at the midpoints of
the four legs, so they localize near the square's centre.
"""
import json
import math
import sqlite3
from pathlib import Path

RATE = 50.0       # IMU sample rate, Hz
STEP_HZ = 2.0      # steps per second in the synthetic acceleration signal
G = 9.81
LEG_SECONDS = 7.0  # ~14 steps/leg at 0.7 m/stride -> ~9.8 m per side
TURN_SECONDS = 2.0
T0 = 1_700_000_000.0  # arbitrary Unix start time

AP_MAC = "AA:BB:CC:00:00:01"
CLIENT_MAC = "11:22:33:00:00:02"


def _walk_samples(t0: float, seconds: float, yaw_rate: float = 0.0) -> list[tuple]:
    """One straight-or-turning segment: a 2 Hz bounce on z (steps), constant yaw rate."""
    out = []
    for i in range(int(seconds * RATE)):
        t = t0 + i / RATE
        az = G + 3.0 * math.sin(2 * math.pi * STEP_HZ * (t - t0))
        out.append((t, 0.0, 0.0, az, 0.0, 0.0, yaw_rate, 0.0, 0.0, 0.0))
    return out


def _square_walk(t0: float) -> tuple[list[tuple], list[tuple[float, float]]]:
    """Four legs with 90-degree left turns between them, returning to the start.

    Returns (imu_rows, leg_midtimes) where leg_midtimes is one (start, end) pair
    per leg, used to time device observations near the middle of each wall.
    """
    turn_rate = (math.pi / 2) / TURN_SECONDS
    t = t0
    rows: list[tuple] = []
    legs: list[tuple[float, float]] = []
    for i in range(4):
        leg_start = t
        rows += _walk_samples(t, LEG_SECONDS)
        t += LEG_SECONDS
        legs.append((leg_start, t))
        if i < 3:  # no turn needed after the last leg
            rows += _walk_samples(t, TURN_SECONDS, yaw_rate=turn_rate)
            t += TURN_SECONDS
    return rows, legs


def _write_imu(path: Path, rows: list[tuple]) -> None:
    """Write the IMU CSV in the on-disk column order (see wimapper.process.imu_parse)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("t,ax,ay,az,gx,gy,gz,mx,my,mz\n")
        for row in rows:
            f.write(",".join(repr(float(v)) for v in row) + "\n")


def _write_gps(path: Path) -> None:
    """A short open-sky approach walking north toward the door, ending at the door."""
    lat0, lon0 = 51.0, -1.0
    m_per_deg = 111_320.0
    fixes = []
    # Five fixes, 3 m apart, approaching the door from the south.
    for i in range(5):
        north_m = i * 3.0
        fixes.append({
            "t": T0 - 60.0 + i * 5.0,
            "lat": lat0 + north_m / m_per_deg,
            "lon": lon0,
            "speed": 1.0,
            "track": 0.0,
            "fix": True,
        })
    with open(path, "w", encoding="utf-8") as f:
        for fix in fixes:
            f.write(json.dumps(fix) + "\n")


def _device_blob(mac: str, kind: str, ssid: str | None) -> dict:
    """Minimal Kismet device JSON blob, matching the real column names the parser reads."""
    d = {
        "kismet.device.base.macaddr": mac,
        "kismet.device.base.type": "Wi-Fi AP" if kind == "ap" else "Wi-Fi Client",
        "kismet.device.base.crypt": "WPA2-PSK" if kind == "ap" else "",
        "kismet.device.base.channel": "6",
        "kismet.device.base.manuf": "Acme" if kind == "ap" else "Phoneco",
    }
    if ssid is not None:
        d["dot11.device.last_beaconed_ssid_record"] = {"dot11.advertisedssid.ssid": ssid}
    return d


def _write_kismetdb(path: Path, legs: list[tuple[float, float]]) -> None:
    """A mini kismetdb with one AP and one client, heard once near each wall's midpoint."""
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE devices (first_time INT, last_time INT, devkey TEXT, "
                "phyname TEXT, devmac TEXT, type TEXT, device BLOB)")
    con.execute("CREATE TABLE packets (ts_sec INT, ts_usec INT, phyname TEXT, "
                "sourcemac TEXT, destmac TEXT, signal INT)")
    for mac, kind, ssid in ((AP_MAC, "ap", "OfficeNet"), (CLIENT_MAC, "client", None)):
        blob = json.dumps(_device_blob(mac, kind, ssid))
        con.execute("INSERT INTO devices VALUES (0,0,?,?,?,?,?)",
                    ("k" + mac, "IEEE802.11", mac, "", blob))
        # Equal signal at the midpoint of every leg: the weighted centroid
        # (localize.py) lands on the average of the four legs' midpoints,
        # i.e. the centre of the square.
        for leg_start, leg_end in legs:
            mid = (leg_start + leg_end) / 2.0
            sec, usec = int(mid), int((mid % 1) * 1e6)
            con.execute("INSERT INTO packets VALUES (?,?,?,?,?,?)",
                        (sec, usec, "IEEE802.11", mac, "", -60))
    con.commit()
    con.close()


def build_session(tmp_path: Path) -> Path:
    """Build a full synthetic session under ``tmp_path`` and return its directory.

    Lays out ``imu.csv``, ``gps.jsonl``, ``metadata.json`` (pointing at a
    ``kismet`` subfolder) and a ``.kismet`` database in that subfolder, matching
    the real capture layout from Task 10.
    """
    session_dir = tmp_path / "session-test"
    session_dir.mkdir()
    kismet_dir = tmp_path / "kismet-logs"
    kismet_dir.mkdir()

    rows, legs = _square_walk(T0)
    _write_imu(session_dir / "imu.csv", rows)
    _write_gps(session_dir / "gps.jsonl")
    _write_kismetdb(kismet_dir / "capture.kismet", legs)

    (session_dir / "metadata.json").write_text(json.dumps({
        "kismet_log_dir": str(kismet_dir),
        "start_epoch": T0,
        "end_epoch": legs[-1][1],
    }))
    return session_dir
