"""Tests for pedestrian dead-reckoning on synthetic IMU signals."""
import math

from wimapper.model import ImuSample
from wimapper.process.pdr import compute_trajectory

RATE = 50.0  # Hz
STEP_HZ = 2.0  # steps per second
G = 9.81


def walk(t0, seconds, yaw_rate=0.0):
    """Synthetic walking: gravity plus a 2 Hz bounce on z, constant yaw rate."""
    out = []
    for i in range(int(seconds * RATE)):
        t = t0 + i / RATE
        az = G + 3.0 * math.sin(2 * math.pi * STEP_HZ * (t - t0))
        out.append(ImuSample(t, 0.0, 0.0, az, 0.0, 0.0, yaw_rate, 0.0, 0.0, 0.0))
    return out


def test_straight_walk_advances_x():
    traj = compute_trajectory(walk(1000.0, 10.0), stride_m=0.7)
    n = 10 * STEP_HZ
    assert abs(traj[-1].x - n * 0.7) <= 0.05 * n * 0.7
    assert abs(traj[-1].y) < 1e-6
    assert len(traj) > 0


def test_right_angle_turn():
    leg1 = walk(1000.0, 5.0)
    turn = walk(1005.0, 2.0, yaw_rate=(math.pi / 2) / 2.0)  # 90 deg over 2 s
    leg2 = walk(1007.0, 5.0)
    traj = compute_trajectory(leg1 + turn + leg2)
    assert abs(traj[-1].heading - math.pi / 2) < 0.1
    assert traj[-1].y > 3.0  # second leg really heads along +y


def test_time_gap_does_not_poison_path():
    a = walk(1000.0, 5.0)
    b = walk(1007.0, 5.0)  # 2 s with no samples in between
    traj = compute_trajectory(a + b, stride_m=0.7)
    assert all(math.isfinite(p.x) and math.isfinite(p.y) and math.isfinite(p.heading)
               for p in traj)
    expected = 10 * STEP_HZ * 0.7  # only the 10 s actually sampled count
    assert abs(traj[-1].x - expected) <= 0.1 * expected
    assert abs(traj[-1].heading) < 1e-9
