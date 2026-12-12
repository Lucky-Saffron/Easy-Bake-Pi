"""Shared, passive deauth/disassoc detection core for the Easy-Bake-Pi rig.

This module is import-safe: it takes no root, opens no interface and has no
I/O side effects on import. It is the single source of truth for turning an
802.11 management frame into a structured event, so that both the operator
detector CLI and the active blocking daemon (item 2) can rely on identical
detection and counting logic.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Deque, Dict, Optional

from scapy.layers.dot11 import Dot11, Dot11Deauth, Dot11Disas

# 802.11 management-frame subtypes we care about.
_SUBTYPE_DEAUTH = 12
_SUBTYPE_DISASSOC = 10

# 802.11 reason codes (IEEE 802.11, Table 9-45). Not exhaustive; the common
# ones seen in deauth/disassoc attacks and normal operation.
REASON_CODES: Dict[int, str] = {
    0: "Reserved",
    1: "Unspecified reason",
    2: "Previous authentication no longer valid",
    3: "Deauthenticated because sending station is leaving",
    4: "Disassociated due to inactivity",
    5: "Disassociated because AP is unable to handle all stations",
    6: "Class 2 frame received from nonauthenticated station",
    7: "Class 3 frame received from nonassociated station",
    8: "Disassociated because sending station is leaving BSS",
    9: "Station requesting (re)association is not authenticated",
    10: "Disassociated because of unacceptable power capability",
    11: "Disassociated because of unacceptable supported channels",
    13: "Invalid information element",
    14: "MIC failure",
    15: "4-Way Handshake timeout",
    16: "Group Key Handshake timeout",
    17: "Information element differs from (re)association request",
    18: "Invalid group cipher",
    19: "Invalid pairwise cipher",
    20: "Invalid AKMP",
    23: "IEEE 802.1X authentication failed",
    24: "Cipher suite rejected because of security policy",
}


def reason_text(code: Optional[int]) -> str:
    """Human-readable text for an 802.11 reason code.

    Always returns a non-empty, safe string, even for unknown codes.
    """
    if code is None:
        return "unknown"
    return REASON_CODES.get(code, f"Reserved/unknown reason ({code})")


@dataclass
class DeauthEvent:
    """One observed deauthentication or disassociation frame."""

    frame_type: str  # "deauth" or "disassoc"
    transmitter: Optional[str]  # addr2 -- who sent the frame
    target: Optional[str]  # addr1 -- who it is aimed at (may be broadcast)
    bssid: Optional[str]  # addr3 -- the BSS involved
    reason_code: Optional[int]
    rssi: Optional[int]
    channel: Optional[int] = None
    timestamp: float = field(default_factory=time.time)

    @property
    def reason_text(self) -> str:
        return reason_text(self.reason_code)

    @property
    def is_broadcast_target(self) -> bool:
        return self.target in (None, "ff:ff:ff:ff:ff:ff")


def _extract_rssi(pkt) -> Optional[int]:
    """Pull signal strength (dBm) from the radiotap header, if present."""
    try:
        val = pkt.dBm_AntSignal
    except AttributeError:
        return None
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def parse_deauth_frame(pkt, channel: Optional[int] = None) -> Optional[DeauthEvent]:
    """Return a DeauthEvent for a deauth/disassoc frame, else None.

    Pure function over a scapy packet. This is the heart of detection and the
    piece the item-2 daemon imports and reuses. `channel` is the channel the
    capture interface is currently tuned to, since the frame itself does not
    carry it reliably.
    """
    if not pkt.haslayer(Dot11):
        return None

    dot11 = pkt.getlayer(Dot11)
    if dot11.type != 0:  # 0 == management frame
        return None

    if pkt.haslayer(Dot11Deauth):
        frame_type = "deauth"
        reason = pkt.getlayer(Dot11Deauth).reason
    elif pkt.haslayer(Dot11Disas):
        frame_type = "disassoc"
        reason = pkt.getlayer(Dot11Disas).reason
    elif dot11.subtype == _SUBTYPE_DEAUTH:
        frame_type = "deauth"
        reason = None
    elif dot11.subtype == _SUBTYPE_DISASSOC:
        frame_type = "disassoc"
        reason = None
    else:
        return None

    return DeauthEvent(
        frame_type=frame_type,
        transmitter=dot11.addr2,
        target=dot11.addr1,
        bssid=dot11.addr3,
        reason_code=int(reason) if reason is not None else None,
        rssi=_extract_rssi(pkt),
        channel=channel,
    )


class DeauthTracker:
    """Accumulates events keyed by transmitter MAC.

    Shared by the detector's live table and the daemon's flagging so counting
    is identical in both. Keeps a total count, the most recent observation, and
    a rolling window of timestamps for a short-term rate.
    """

    def __init__(self, window_seconds: float = 10.0):
        self.window_seconds = window_seconds
        self._counts: Dict[str, int] = defaultdict(int)
        self._last: Dict[str, DeauthEvent] = {}
        self._recent: Dict[str, Deque[float]] = defaultdict(deque)

    def record(self, event: Optional[DeauthEvent]) -> None:
        if event is None:
            return
        key = event.transmitter or "unknown"
        self._counts[key] += 1
        self._last[key] = event
        self._recent[key].append(event.timestamp)

    def count(self, transmitter: str) -> int:
        return self._counts.get(transmitter, 0)

    def last(self, transmitter: str) -> Optional[DeauthEvent]:
        return self._last.get(transmitter)

    def recent_rate(self, transmitter: str, now: Optional[float] = None) -> int:
        """Number of events from `transmitter` within the rolling window."""
        now = time.time() if now is None else now
        cutoff = now - self.window_seconds
        stamps = self._recent.get(transmitter)
        if not stamps:
            return 0
        while stamps and stamps[0] < cutoff:
            stamps.popleft()
        return len(stamps)

    def transmitters(self):
        """All transmitter MACs seen, ordered by total count descending."""
        return sorted(self._counts, key=self._counts.get, reverse=True)
