"""IMU logger loop: samples a sensor at a fixed rate and writes ``imu.csv``."""

import time
from pathlib import Path

from wimapper.process.imu_parse import IMU_CSV_HEADER

_FLUSH_EVERY_S = 1.0


def run_logger(sensor, out_path: str | Path, rate_hz: float, stop_event) -> None:
    """Write the CSV header, then one row per ``sensor.read()`` at ~``rate_hz`` until ``stop_event`` is set.

    A failed read is skipped (the processing side tolerates gaps) so a loose wire cannot end the walk.
    """
    period = 1.0 / rate_hz
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(",".join(IMU_CSV_HEADER) + "\n")
        next_t = time.monotonic()
        last_flush = next_t
        while not stop_event.is_set():
            try:
                s = sensor.read()
                f.write(",".join(repr(float(v)) for v in
                                 (s.t, s.ax, s.ay, s.az, s.gx, s.gy, s.gz, s.mx, s.my, s.mz)) + "\n")
            except OSError:  # transient I2C error: skip this sample
                pass
            now = time.monotonic()
            if now - last_flush >= _FLUSH_EVERY_S:
                f.flush()
                last_flush = now
            next_t += period
            delay = next_t - now
            if delay > 0:
                stop_event.wait(delay)
            else:
                next_t = now  # fell behind; do not burst to catch up
        f.flush()
