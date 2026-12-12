"""Place wireless devices by fusing their RSSI-over-time with the walked trajectory.

Output is in the same local PDR frame as the trajectory (no transform here).
"""
import math

import numpy as np

from wimapper.model import Device, DevicePosition, TrajectoryPoint

# Uncertainty radius (m) = BASE_M + spread + SPARSE_M / sqrt(n)
BASE_M = 2.0     # floor: trajectory error + room-scale slop
SPARSE_M = 15.0  # penalty for few observations; one observation -> 17 m + spread(0)


def localize_devices(devices: list[Device], traj: list[TrajectoryPoint]) -> list[DevicePosition]:
    """Estimate an (x, y) and uncertainty radius for every device; never raises.

    Each observation is matched to the time-nearest trajectory point (the walk is
    closest to a device when it hears it strongest). The estimate is the centroid
    of those points weighted by w = 10**((rssi - strongest_rssi)/10), i.e. linear
    signal power relative to the device's strongest reading (stable, monotonic).
    Uncertainty = BASE_M + spread + SPARSE_M/sqrt(n), where n is the number of
    usable observations and spread is the weighted RMS distance of the matched
    points from the estimate. Unplaced devices get (0, 0), placed=False.
    """
    if not traj:
        return [DevicePosition(d.mac, 0.0, 0.0, 0.0, False) for d in devices]
    ordered = sorted(traj, key=lambda p: p.t)
    times = np.array([p.t for p in ordered])
    xy = np.array([[p.x, p.y] for p in ordered])
    return [_localize(d, times, xy) for d in devices]


def _localize(dev: Device, times: np.ndarray, xy: np.ndarray) -> DevicePosition:
    """Localize one device against time-sorted trajectory arrays."""
    obs = [o for o in dev.observations if math.isfinite(o.t) and math.isfinite(o.rssi)]
    if not obs:
        return DevicePosition(dev.mac, 0.0, 0.0, 0.0, False)
    t = np.array([o.t for o in obs])
    rssi = np.array([o.rssi for o in obs])
    # Nearest trajectory point in time for each observation.
    hi = np.clip(np.searchsorted(times, t), 1, len(times) - 1) if len(times) > 1 else np.zeros(len(t), int)
    lo = np.maximum(hi - 1, 0)
    idx = np.where(np.abs(times[lo] - t) <= np.abs(times[hi] - t), lo, hi)
    pts = xy[idx]
    w = 10.0 ** ((rssi - rssi.max()) / 10.0)  # max weight is exactly 1, so sum >= 1
    centre = (pts * w[:, None]).sum(axis=0) / w.sum()
    spread = math.sqrt(float((w * ((pts - centre) ** 2).sum(axis=1)).sum() / w.sum()))
    unc = BASE_M + spread + SPARSE_M / math.sqrt(len(obs))
    return DevicePosition(dev.mac, float(centre[0]), float(centre[1]), unc, True)
