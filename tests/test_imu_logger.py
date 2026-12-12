"""Tests for the IMU logger, using a fake sensor (no hardware, no smbus2)."""
import threading

from wimapper.capture.imu_logger import run_logger
from wimapper.model import ImuSample
from wimapper.process.imu_parse import IMU_CSV_HEADER, load_imu


class FakeImuSensor:
    """Returns a counting sample; sets the stop event after n reads."""

    def __init__(self, stop_event, n=5):
        self.stop_event, self.n, self.count = stop_event, n, 0

    def read(self):
        self.count += 1
        if self.count >= self.n:
            self.stop_event.set()
        c = float(self.count)
        return ImuSample(1000.0 + c, c, 0.0, 9.8, 0.0, 0.0, 0.1, 20.0, 0.0, -40.0)


def test_logger_writes_header_and_rows(tmp_path):
    stop = threading.Event()
    out = tmp_path / "imu.csv"
    run_logger(FakeImuSensor(stop), out, 1000.0, stop)
    assert out.read_text().splitlines()[0] == ",".join(IMU_CSV_HEADER)
    samples = load_imu(out)
    assert len(samples) >= 1
    assert samples[0].ax == 1.0


class FlakySensor(FakeImuSensor):
    """Raises OSError on the first read, then behaves normally."""

    def read(self):
        if self.count == 0:
            self.count += 1
            raise OSError("i2c glitch")
        return super().read()


def test_logger_skips_oserror(tmp_path):
    stop = threading.Event()
    out = tmp_path / "imu.csv"
    run_logger(FlakySensor(stop, n=4), out, 1000.0, stop)
    assert len(load_imu(out)) >= 1
