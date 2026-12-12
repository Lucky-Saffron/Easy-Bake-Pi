"""Capture entry point: ``python -m wimapper.capture`` logs the IMU into a new session folder."""

import argparse
import signal
import threading

from wimapper.capture.clock import monotonic_epoch_offset, check_clock_step
from wimapper.capture.imu_logger import run_logger
from wimapper.capture.imu_sensor import ImuSensor
from wimapper.capture.session import create_session, write_metadata


def main() -> None:
    """Start a session, log the IMU until stopped, and record whether the clock stepped."""
    p = argparse.ArgumentParser(description="WiMapper IMU capture")
    p.add_argument("--base-dir", default="/var/lib/wimapper")
    p.add_argument("--rate", type=float, default=50.0)
    args = p.parse_args()

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    session = create_session(args.base_dir)
    offset = monotonic_epoch_offset()
    write_metadata(session, clock_offset=offset, rate_hz=args.rate)
    run_logger(ImuSensor(), session / "imu.csv", args.rate, stop)
    write_metadata(session, clock_offset=offset, rate_hz=args.rate,
                   clock_stepped=check_clock_step(offset))


if __name__ == "__main__":
    main()
