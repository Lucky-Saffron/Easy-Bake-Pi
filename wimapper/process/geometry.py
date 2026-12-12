"""Floor-plan geometry: simplify the walked path into a closed polygon ring."""
import math

from wimapper.model import TrajectoryPoint

# Douglas-Peucker tolerance in metres: wiggles smaller than this are
# treated as straight wall; larger deviations become polygon corners.
TOLERANCE_M = 0.5


def _perp_dist(p, a, b):
    """Distance from point p to the segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    seg2 = dx * dx + dy * dy
    if seg2 == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    u = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / seg2))
    return math.hypot(p[0] - (a[0] + u * dx), p[1] - (a[1] + u * dy))


def _douglas_peucker(pts, tol):
    """Iterative Douglas-Peucker; returns the kept points in order."""
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        lo, hi = stack.pop()
        far, far_d = None, tol
        for i in range(lo + 1, hi):
            d = _perp_dist(pts[i], pts[lo], pts[hi])
            if d > far_d:
                far, far_d = i, d
        if far is not None:
            keep[far] = True
            stack += [(lo, far), (far, hi)]
    return [p for p, k in zip(pts, keep) if k]


def compute_geometry(traj: list[TrajectoryPoint]) -> list[tuple[float, float]]:
    """Return a closed polygon ring (local metres) approximating the walked outline.

    The path is simplified with Douglas-Peucker (TOLERANCE_M). Because a
    loop-closed path starts and ends at the same spot, the simplified ring
    is closed by repeating the first vertex if needed. Empty input gives [];
    fewer than 3 distinct points are returned closed as-is.
    """
    pts = [(float(p.x), float(p.y)) for p in traj]
    if not pts:
        return []
    if len(set(pts)) >= 3:
        pts = _douglas_peucker(pts, TOLERANCE_M)
    if pts[0] != pts[-1] or len(pts) == 1:
        pts.append(pts[0])
    return pts
