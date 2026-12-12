"""Clock helpers: detect (not prevent) a wall-clock step during a walk.

WiMapper does not set the system clock from GPS and does not suppress NTP.
Instead the IMU, GPS and Kismet streams are all stamped from the same
``time.time()`` clock, so a step in that clock shifts every stream equally and
does not break fusion; it just looks like a brief gap in the data. A detected
step is recorded in ``metadata.json`` as ``clock_stepped``.
"""

import time


def monotonic_epoch_offset() -> float:
    """Return wall-clock minus monotonic time; constant unless the wall clock is stepped."""
    return time.time() - time.monotonic()


def check_clock_step(prev_offset: float, tol_s: float = 0.5) -> bool:
    """Return True if the wall clock stepped by more than ``tol_s`` since ``prev_offset``."""
    return abs(monotonic_epoch_offset() - prev_offset) > tol_s
