"""Clock helpers: detect a wall-clock step (e.g. GPS time being applied mid-walk)."""

import time


def monotonic_epoch_offset() -> float:
    """Return wall-clock minus monotonic time; constant unless the wall clock is stepped."""
    return time.time() - time.monotonic()


def check_clock_step(prev_offset: float, tol_s: float = 0.5) -> bool:
    """Return True if the wall clock stepped by more than ``tol_s`` since ``prev_offset``."""
    return abs(monotonic_epoch_offset() - prev_offset) > tol_s
