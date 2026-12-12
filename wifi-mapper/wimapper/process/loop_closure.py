"""Loop closure: remove accumulated drift when the operator returns to the start."""
import math
from dataclasses import replace

from wimapper.model import TrajectoryPoint


def close_loop(traj: list[TrajectoryPoint], max_gap_m: float = 5.0) -> list[TrajectoryPoint]:
    """Close a return-to-start walk by spreading the end gap along the path.

    If the last point is within ``max_gap_m`` of the first, each point is shifted
    by (path length so far / total path length) * (start - end), so the start stays
    fixed and the end lands exactly on it. Otherwise (open loop, fewer than two
    points, or zero path length) ``traj`` is returned unchanged.
    """
    if len(traj) < 2:
        return traj
    gap_x = traj[0].x - traj[-1].x
    gap_y = traj[0].y - traj[-1].y
    if math.hypot(gap_x, gap_y) > max_gap_m:
        return traj

    cumulative = [0.0]
    for a, b in zip(traj, traj[1:]):
        cumulative.append(cumulative[-1] + math.hypot(b.x - a.x, b.y - a.y))
    total = cumulative[-1]
    if total == 0.0:
        return traj

    out = []
    for p, c in zip(traj, cumulative):
        f = c / total
        out.append(replace(p, x=p.x + f * gap_x, y=p.y + f * gap_y))
    # Pin the end exactly to the start, free of rounding error.
    out[-1] = replace(out[-1], x=traj[0].x, y=traj[0].y)
    return out
