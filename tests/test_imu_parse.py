"""Tests for the IMU CSV parser: good rows round-trip, corrupt rows are skipped."""

import csv

from wimapper.model import ImuSample
from wimapper.process.imu_parse import IMU_CSV_HEADER, load_imu


def test_load_imu_roundtrip_and_skips_corrupt(tmp_path):
    path = tmp_path / "imu.csv"
    good = [
        ImuSample(t=1000.0, ax=0.1, ay=0.2, az=9.8, gx=0.0, gy=0.0, gz=0.01,
                  mx=20.0, my=-5.0, mz=40.0),
        ImuSample(t=1000.02, ax=0.3, ay=0.1, az=9.7, gx=0.02, gy=0.0, gz=0.0,
                  mx=20.5, my=-5.1, mz=40.2),
        ImuSample(t=1000.04, ax=0.0, ay=0.0, az=9.81, gx=0.0, gy=-0.01, gz=0.0,
                  mx=19.8, my=-4.9, mz=39.7),
    ]
    with path.open("w", newline="") as f:
        f.write("\n")  # blank line before the header
        writer = csv.writer(f)
        writer.writerow(IMU_CSV_HEADER)
        for s in good:
            writer.writerow([getattr(s, name) for name in IMU_CSV_HEADER])
        f.write("1000.06,0.1,0.2\n")  # truncated row: too few fields
        f.write("1000.07,nan,0.0,9.8,0.0,0.0,0.0,20.0,-5.0,40.0\n")  # non-finite field
        f.write("1000.08,abc,0.0,9.8,0.0,0.0,0.0,20.0,-5.0,40.0\n")  # non-float field
        f.write("1000.09,0.1,0.2,9.8,0.0,0.0,0.0,20.0,-5.0,40.0,7.0\n")  # 11 fields
        f.write("\n")  # blank line after the data

    samples = load_imu(path)

    assert [s.t for s in samples] == [1000.0, 1000.02, 1000.04]
    assert samples == good
