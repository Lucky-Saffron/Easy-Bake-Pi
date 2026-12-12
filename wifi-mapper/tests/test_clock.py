"""Tests for wall-clock step detection."""
import time

from wimapper.capture import clock


def test_no_step():
    assert clock.check_clock_step(clock.monotonic_epoch_offset()) is False


def test_detects_clock_step(monkeypatch):
    prev = clock.monotonic_epoch_offset()
    real = time.time
    monkeypatch.setattr(clock.time, "time", lambda: real() + 30.0)  # wall clock jumps
    assert clock.check_clock_step(prev) is True
