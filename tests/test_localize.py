"""Tests for RSSI-trajectory device localization."""
import math

from wimapper.model import Device, DeviceObservation, TrajectoryPoint
from wimapper.process.localize import localize_devices


def straight_traj():
    """A 20 s walk along +x at 1 m/s, one point per second."""
    return [TrajectoryPoint(1000.0 + i, float(i), 0.0, 0.0) for i in range(21)]


def device(mac, obs):
    return Device(mac, "ap", "Acme", "WPA2", 6, "net", (), tuple(DeviceObservation(t, r) for t, r in obs))


def test_strong_near_one_point():
    # Strongest readings at t=1010 (x=10); weak readings far away at both ends.
    d = device("aa", [(1002.0, -90), (1009.0, -55), (1010.0, -40), (1011.0, -55), (1018.0, -90)])
    (pos,) = localize_devices([d], straight_traj())
    assert pos.placed
    assert math.hypot(pos.x - 10.0, pos.y) < 2.0


def test_single_observation_large_uncertainty():
    (pos,) = localize_devices([device("bb", [(1005.0, -60)])], straight_traj())
    assert pos.placed
    assert pos.uncertainty_m > 10.0
    assert abs(pos.x - 5.0) < 1e-6


def test_zero_observations_unplaced():
    (pos,) = localize_devices([device("cc", [])], straight_traj())
    assert not pos.placed


def test_empty_trajectory_unplaced():
    (pos,) = localize_devices([device("dd", [(1.0, -50)])], [])
    assert not pos.placed
