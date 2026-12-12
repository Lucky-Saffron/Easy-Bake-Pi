"""Tests for floor-plan geometry from the walked path."""
from wimapper.model import TrajectoryPoint
from wimapper.process.geometry import compute_geometry


def tp(i, x, y):
    return TrajectoryPoint(t=float(i), x=x, y=y, heading=0.0)


def square_path(side=10.0, per_side=10):
    corners = [(0, 0), (side, 0), (side, side), (0, side), (0, 0)]
    pts = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:]):
        for i in range(per_side):
            f = i / per_side
            pts.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    pts.append((0.0, 0.0))
    return [tp(i, x, y) for i, (x, y) in enumerate(pts)]


def test_square_simplifies_to_closed_ring():
    ring = compute_geometry(square_path())
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    assert ring[0] == ring[-1]
    assert abs((max(xs) - min(xs)) - 10) <= 0.5
    assert abs((max(ys) - min(ys)) - 10) <= 0.5
    assert len(ring) <= 6  # 4 corners + closing vertex (+ slack)


def test_open_path_is_closed():
    traj = [tp(i, x, y) for i, (x, y) in enumerate([(0, 0), (10, 0), (10, 10), (0, 10)])]
    ring = compute_geometry(traj)
    assert ring[0] == ring[-1]


def test_degenerate_inputs_do_not_raise():
    assert compute_geometry([]) == []
    assert compute_geometry([tp(0, 1, 2)]) == [(1.0, 2.0), (1.0, 2.0)]
    two = compute_geometry([tp(0, 0, 0), tp(1, 3, 0)])
    assert two[0] == two[-1]
