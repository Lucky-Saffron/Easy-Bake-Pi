"""Capture entry point: ``python -m wimapper.capture`` logs IMU and GPS into a new session folder."""

import argparse
import signal
import threading
import time

from wimapper.capture.clock import monotonic_epoch_offset, check_clock_step
from wimapper.capture.gps_logger import run_gps_logger
from wimapper.capture.imu_logger import run_logger
from wimapper.capture.imu_sensor import ImuSensor
from wimapper.capture.session import create_session, write_metadata

CLOCK_CHECK_S = 10.0  # how often to re-check the wall clock (survives power loss between checks)


def main() -> None:
    """Start a session, log IMU and GPS until stopped, and keep clock/time metadata current.

    The clock is never adjusted here; a step is only detected and recorded (see ``clock.py``).
    """
    p = argparse.ArgumentParser(description="WiMapper capture")
    p.add_argument("--base-dir", default="/var/lib/wimapper")
    p.add_argument("--rate", type=float, default=50.0)
    p.add_argument("--kismet-log-dir", default="/var/log/kismet",
                   help="where the separate Kismet service writes its .kismet database")
    args = p.parse_args()

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    session = create_session(args.base_dir)
    offset = monotonic_epoch_offset()
    start = time.time()
    stepped = False

    def save() -> None:
        # end_epoch is the last time we knew the capture was alive; refreshed every check.
        write_metadata(session, clock_offset=offset, rate_hz=args.rate, clock_stepped=stepped,
                       start_epoch=start, end_epoch=time.time(), kismet_log_dir=args.kismet_log_dir)

    save()
    gps = threading.Thread(target=run_gps_logger, args=(session / "gps.jsonl", stop), daemon=True)
    gps.start()

    def heartbeat() -> None:
        nonlocal stepped
        while not stop.wait(CLOCK_CHECK_S):
            stepped = stepped or check_clock_step(offset)
            save()

    hb = threading.Thread(target=heartbeat, daemon=True)
    hb.start()
    try:
        run_logger(ImuSensor(), session / "imu.csv", args.rate, stop)
    finally:
        stop.set()
        gps.join(timeout=5)
        hb.join(timeout=5)
        stepped = stepped or check_clock_step(offset)
        save()


if __name__ == "__main__":
    main()
