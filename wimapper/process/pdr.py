"""Pedestrian dead-reckoning: turn raw IMU samples into a walked path.

Steps are found as peaks in the acceleration magnitude (with gravity removed
by a running average) separated by a refractory window. Heading is the
trapezoidal integral of the gyro z rate. Each step moves ``stride_m`` along
the heading at that moment. The magnetometer is deliberately not used.
"""
import math

import numpy as np

from wimapper.model import ImuSample, TrajectoryPoint

# Largest sample spacing (s) that is integrated; a bigger dt is a data gap.
MAX_GAP_S = 1.0
# Minimum time (s) between steps; walking is ~1-3 steps/s, so 0.3 s rejects
# double peaks within one footfall without missing fast walking.
REFRACTORY_S = 0.3
# A step peak must rise this far (m/s^2) above the gravity baseline.
PEAK_THRESHOLD = 1.0
# Length (s) of the moving average that estimates gravity / slow drift.
BASELINE_WINDOW_S = 1.0


def _segment_steps(t: np.ndarray, mag: np.ndarray) -> list[int]:
    """Return indices of step peaks within one gap-free run of samples."""
    n = len(t)
    if n < 3:
        return []
    dt = float(np.median(np.diff(t)))
    win = max(1, int(round(BASELINE_WINDOW_S / dt))) if dt > 0 else 1
    win = min(win, n)  # a short segment must not outgrow itself (convolve "same" pads)
    kernel = np.ones(win) / win
    # Edge-corrected moving average so the baseline is valid at the ends.
    baseline = np.convolve(mag, kernel, mode="same") / np.convolve(np.ones(n), kernel, mode="same")
    d = mag - baseline
    steps: list[int] = []
    last_t = -math.inf
    for i in range(1, n - 1):
        if d[i] > PEAK_THRESHOLD and d[i] > d[i - 1] and d[i] >= d[i + 1] \
                and t[i] - last_t >= REFRACTORY_S:
            steps.append(i)
            last_t = t[i]
    return steps


def compute_trajectory(samples: list[ImuSample], stride_m: float = 0.7) -> list[TrajectoryPoint]:
    """Dead-reckon a path from IMU samples; one point per detected step.

    The path starts at (0, 0) with heading 0 (+x). Gaps longer than
    ``MAX_GAP_S`` split the data: heading is carried across unchanged and no
    steps are invented inside the gap.
    """
    if not samples:
        return []
    samples = sorted(samples, key=lambda s: s.t)
    t = np.array([s.t for s in samples])
    mag = np.array([math.sqrt(s.ax ** 2 + s.ay ** 2 + s.az ** 2) for s in samples])
    gz = np.array([s.gz for s in samples])

    # Heading at every sample: trapezoidal gyro-z integral, frozen over gaps.
    heading = np.zeros(len(samples))
    for i in range(1, len(samples)):
        dt = t[i] - t[i - 1]
        heading[i] = heading[i - 1]
        if 0 < dt <= MAX_GAP_S:
            heading[i] += 0.5 * (gz[i] + gz[i - 1]) * dt

    # Split into gap-free segments and detect steps in each.
    breaks = [0] + [i for i in range(1, len(t)) if t[i] - t[i - 1] > MAX_GAP_S] + [len(t)]
    step_idx: list[int] = []
    for a, b in zip(breaks, breaks[1:]):
        step_idx += [a + k for k in _segment_steps(t[a:b], mag[a:b])]

    x = y = 0.0
    traj = []
    for i in step_idx:
        x += stride_m * math.cos(heading[i])
        y += stride_m * math.sin(heading[i])
        traj.append(TrajectoryPoint(float(t[i]), x, y, float(heading[i])))
    return traj
