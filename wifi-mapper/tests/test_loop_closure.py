"""Tests for return-to-start loop closure."""
import math

from wimapper.model import TrajectoryPoint
from wimapper.process.loop_closure import close_loop


def square(side=10.0, end_offset=(0.0, 0.0), per_side=10):
    """Square path of 4*per_side steps, ending offset from the start."""
    corners = [(0, 0), (side, 0), (side, side), (0, side), (0, 0)]
    pts = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:]):
        for i in range(per_side):
            f = i / per_side
            pts.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    pts.append((end_offset[0], end_offset[1]))
    return [TrajectoryPoint(float(i), x, y, 0.1 * i) for i, (x, y) in enumerate(pts)]


def test_closes_known_drift():
    traj = square(end_offset=(1.0, 0.5))
    out = close_loop(traj)
    assert math.hypot(out[-1].x - out[0].x, out[-1].y - out[0].y) < 1e-6
    # Start fixed; t and heading preserved.
    assert (out[0].x, out[0].y) == (traj[0].x, traj[0].y)
    assert [p.t for p in out] == [p.t for p in traj]
    assert [p.heading for p in out] == [p.heading for p in traj]
    # Interior point moved by roughly its path fraction of the (-1.0, -0.5) correction.
    mid = len(traj) // 2
    frac = 0.5  # square is symmetric: midpoint is ~half the path length
    assert abs((out[mid].x - traj[mid].x) - (-1.0 * frac)) < 0.1
    assert abs((out[mid].y - traj[mid].y) - (-0.5 * frac)) < 0.1


def test_open_loop_untouched():
    traj = [TrajectoryPoint(float(i), float(i), 0.0, 0.0) for i in range(21)]
    out = close_loop(traj)
    assert out is traj or out == traj


def test_degenerate_inputs():
    assert close_loop([]) == []
    one = [TrajectoryPoint(0.0, 1.0, 2.0, 0.0)]
    assert close_loop(one) == one
    still = [TrajectoryPoint(float(i), 1.0, 1.0, 0.0) for i in range(3)]
    assert close_loop(still) == still
