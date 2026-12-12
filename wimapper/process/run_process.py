"""End-to-end processing pipeline: turns one captured session into a KML/KMZ map.

Wires together every ``wimapper.process`` stage in order: parse the IMU and
GPS logs and the Kismet database, dead-reckon and loop-close the walked
path, infer the floor-plan polygon, georeference, localize devices, and
export. The trajectory, polygon and device positions all stay in the same
local PDR frame throughout; ``export_kml`` is the only place coordinates are
converted to lat/lon, so no transform happens here.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from wimapper.process.geometry import compute_geometry
from wimapper.process.georef import compute_anchor, load_gps
from wimapper.process.imu_parse import load_imu
from wimapper.process.kismet_parse import load_devices
from wimapper.process.kml_export import export_kml
from wimapper.process.localize import localize_devices
from wimapper.process.loop_closure import close_loop
from wimapper.process.pdr import compute_trajectory


def _find_kismetdb(session_dir: Path) -> Path | None:
    """Best-effort: find a ``.kismet`` file via the session's recorded Kismet log directory.

    Returns None (never raises) if ``metadata.json`` is missing or unreadable,
    names no directory, or no ``.kismet`` file is found there.
    """
    meta_path = session_dir / "metadata.json"
    if not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text())
    except (ValueError, OSError):
        return None
    log_dir = meta.get("kismet_log_dir")
    if not log_dir or not Path(log_dir).is_dir():
        return None
    matches = sorted(Path(log_dir).glob("*.kismet"))
    # Kismet's default filenames are timestamped, so the lexically last one is the newest.
    return matches[-1] if matches else None


def process_session(session_dir: str | Path, out_path: str | Path, imagery=None, kismetdb=None) -> None:
    """Build a KML/KMZ map for one capture session.

    ``session_dir`` must hold ``imu.csv`` and ``gps.jsonl`` (written by capture)
    and ``metadata.json``. ``kismetdb`` is the path to the Kismet ``.kismet``
    database; if omitted, it is searched for under the directory named in
    ``metadata.json``'s ``kismet_log_dir``. If none can be found, the map is
    still produced, with an empty device list, rather than failing the walk.
    ``imagery`` is passed straight through to ``export_kml``.
    """
    session_dir = Path(session_dir)
    out_path = str(out_path)

    db_path = Path(kismetdb) if kismetdb is not None else _find_kismetdb(session_dir)
    if db_path is not None:
        devices = load_devices(db_path)
    else:
        devices = []
        print("wimapper: no Kismet database found for this session; the map will have no devices.")

    samples = load_imu(session_dir / "imu.csv")
    fixes = load_gps(session_dir / "gps.jsonl")

    traj = close_loop(compute_trajectory(samples))
    polygon = compute_geometry(traj)
    anchor = compute_anchor(fixes)
    # localize_devices preserves the order of `devices`, so positions line up with it.
    positions = localize_devices(devices, traj)

    export_kml(traj, polygon, positions, devices, anchor, out_path, imagery=imagery)


def main() -> None:
    """``wimapper-map`` CLI: the one command an operator runs to turn a session into a map."""
    parser = argparse.ArgumentParser(
        prog="wimapper-map",
        description="Turn a WiMapper capture session into a KML/KMZ map of the floor plan and devices.",
    )
    parser.add_argument("session_dir", help="session folder (contains imu.csv, gps.jsonl, metadata.json)")
    parser.add_argument("out_path", help="output file to write, e.g. map.kmz")
    parser.add_argument(
        "--kismetdb", default=None,
        help="path to the Kismet .kismet database (auto-detected from the session's metadata if omitted)",
    )
    args = parser.parse_args()
    # Only the CLI turns common operator mistakes into plain messages;
    # process_session still raises normally for library callers.
    try:
        process_session(args.session_dir, args.out_path, kismetdb=args.kismetdb)
    except FileNotFoundError as e:
        missing = e.filename or "a required file"
        print(
            f"wimapper-map: could not find {missing}.\n"
            f"Check that '{args.session_dir}' is a walk folder (it should contain "
            "imu.csv, gps.jsonl and metadata.json) and that the name is spelled correctly.",
            file=sys.stderr,
        )
        sys.exit(1)
    except sqlite3.Error:
        print(
            f"wimapper-map: could not open the Kismet recording"
            + (f" '{args.kismetdb}'" if args.kismetdb else "")
            + ".\nCheck that the --kismetdb path is correct and points to a .kismet file.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
