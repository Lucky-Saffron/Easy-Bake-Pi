"""Read the IMU CSV written by the capture logger into ``ImuSample`` records.

The column order below is the on-disk contract shared with the capture logger.
Rows that are blank, the header, not exactly 10 parseable floats, or contain any
non-finite value (nan, inf) are skipped.
Only the Python standard library is used.
"""

import math
from pathlib import Path

from wimapper.model import ImuSample

# Canonical column order: time (Unix epoch seconds), accel, gyro, magnetometer.
IMU_CSV_HEADER: list[str] = ["t", "ax", "ay", "az", "gx", "gy", "gz", "mx", "my", "mz"]


def _parse_row(line: str) -> ImuSample | None:
    """Return an ``ImuSample`` for one CSV line, or None if it is not 10 finite floats."""
    fields = line.strip().split(",")  # manual split: a bad line cannot raise csv.Error
    if len(fields) != len(IMU_CSV_HEADER):
        return None
    try:
        values = [float(f) for f in fields]
    except ValueError:  # the header row and any corrupt field land here
        return None
    # float() accepts "nan" and "inf"; such a sample would NaN-poison the trajectory.
    if not all(math.isfinite(v) for v in values):
        return None
    return ImuSample(*values)


def load_imu(path: str | Path) -> list[ImuSample]:
    """Parse an IMU CSV file, skipping unusable lines (including non-finite ones) instead of raising."""
    samples: list[ImuSample] = []
    # errors="replace" keeps undecodable bytes from aborting the whole file.
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip():  # blank line
                continue
            sample = _parse_row(line)
            if sample is not None:
                samples.append(sample)
    return samples
