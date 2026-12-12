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
    assert len(traj) == 20


def test_right_angle_turn():
    leg1 = walk(1000.0, 5.0)
    turn = walk(1005.0, 2.0, yaw_rate=(math.pi / 2) / 2.0)  # 90 deg over 2 s
    leg2 = walk(1007.0, 5.0)
    traj = compute_trajectory(leg1 + turn + leg2)
    assert abs(traj[-1].heading - math.pi / 2) < 0.1
    assert traj[-1].y > 3.0  # second leg really heads along +y


def test_time_gap_does_not_poison_path():
    # Turn 90 deg (completed before the gap), then a 2 s data gap, then walk on.
    pre = (walk(1000.0, 3.0) + walk(1003.0, 2.0, yaw_rate=(math.pi / 2) / 2.0)
           + walk(1005.0, 2.0))
    pre_traj = compute_trajectory(pre, stride_m=0.7)
    heading_before_gap = pre_traj[-1].heading
    post = walk(1009.0, 5.0, yaw_rate=0.5)  # nonzero yaw: would integrate if leaked
    traj = compute_trajectory(pre + post, stride_m=0.7)
    assert all(math.isfinite(p.x) and math.isfinite(p.y) and math.isfinite(p.heading)
               for p in traj)
    # Heading just before the gap is the turned heading (+90 deg).
    assert abs(heading_before_gap - math.pi / 2) < 0.1
    # Steps after the gap start at the heading held across it; the continued
    # yaw within the post segment adds only its own 5 s * 0.5 rad/s.
    first_after = next(p for p in traj if p.t >= 1009.0)
    assert abs(first_after.heading - heading_before_gap) < 0.4  # a leak across the gap would add ~0.5 rad
    assert abs(traj[-1].heading - (math.pi / 2 + 0.5 * 5.0)) < 0.2
    # Only the 12 s actually sampled produce steps: exactly 24, no phantoms.
    assert len(traj) == 24


def test_short_fragment_after_gap_does_not_crash():
    a = walk(1000.0, 5.0)
    frag = walk(1015.0, 30 / RATE)  # ~30 samples, shorter than the baseline window
    traj = compute_trajectory(a + frag, stride_m=0.7)
    assert all(math.isfinite(p.x) and math.isfinite(p.y) and math.isfinite(p.heading)
               for p in traj)
    assert len(traj) >= 10
