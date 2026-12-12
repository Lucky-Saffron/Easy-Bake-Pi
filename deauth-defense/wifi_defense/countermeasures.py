"""Active countermeasures applied when PMF cannot block the attack.

These mitigate; they do not stop deauth frames (nothing in software can). They
cover the two achievable goals Lucky-Saffron asked for:

* **Protect the handshake** -- a WPA 4-way handshake is captured when a client
  is *forced to reconnect*, which is the whole point of a deauth flood. So we
  control reconnection: hold off / rate-limit reassociation while under attack
  and lock to the known-good BSSID, so the host is not continuously emitting
  fresh handshakes for an attacker to capture.
* **Blacklist the attacker** -- enforceable only where it is real: an AP can
  deny a misbehaving client MAC (``hostapd`` deny ACL), and a client can drop a
  flagged, *associated* peer's ordinary data frames (``ebtables``). Neither can
  touch spoofed deauth frames.

The overriding safety guard: a deauth frame's source is almost always *spoofed*
to be the AP's own BSSID, so we **never** blacklist the current/known-good
BSSID (that would complete the attack).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Set

from .shell import CommandRunner

BROADCAST = "ff:ff:ff:ff:ff:ff"


def is_safe_to_blacklist(mac: Optional[str], protected_bssid: Optional[str]) -> bool:
    """False for anything we must never blacklist.

    Refuses None/empty, the broadcast address, and the currently-associated
    (known-good) BSSID -- the address a spoofed deauth usually claims.
    """
    if not mac:
        return False
    mac = mac.lower()
    if mac == BROADCAST:
        return False
    if protected_bssid and mac == protected_bssid.lower():
        return False
    return True


@dataclass
class ReconnectController:
    """Decides whether a reassociation should be allowed right now.

    After an attack is noted, reconnection is held off for
    ``holdoff_seconds`` so each forced disconnect does not trigger an immediate
    reassociation (and a fresh, capturable handshake). Time is injected for
    testing.
    """

    holdoff_seconds: float
    _attack_until: float = 0.0

    def note_attack(self, now: float) -> None:
        """Record that an attack is in progress as of ``now``."""
        self._attack_until = max(self._attack_until, now + self.holdoff_seconds)

    def should_hold_off(self, now: float) -> bool:
        """True while reconnection should be suppressed."""
        return now < self._attack_until

    def allow_reconnect(self, now: float) -> bool:
        """Convenience inverse of :meth:`should_hold_off`."""
        return not self.should_hold_off(now)


@dataclass
class Blacklist:
    """Set of MACs flagged for blocking, with the safety guard enforced."""

    protected_bssid: Optional[str] = None
    _macs: Set[str] = field(default_factory=set)

    def add(self, mac: Optional[str]) -> bool:
        """Add ``mac`` unless it is unsafe. Returns whether it was added."""
        if not is_safe_to_blacklist(mac, self.protected_bssid):
            return False
        self._macs.add(mac.lower())
        return True

    def __contains__(self, mac: object) -> bool:
        return isinstance(mac, str) and mac.lower() in self._macs

    def macs(self) -> Set[str]:
        return set(self._macs)


# -- shell-backed actions ---------------------------------------------------


def lock_bssid(runner: CommandRunner, ctrl_iface: str, bssid: str,
               network_id: str = "0") -> bool:
    """Pin the client to a specific BSSID so it will not roam onto a rogue AP
    during the attack."""
    return runner.run(
        ["wpa_cli", "-i", ctrl_iface, "bssid", network_id, bssid]
    ).ok


def ap_deny_client(runner: CommandRunner, ctrl_iface: str, mac: str) -> bool:
    """Add ``mac`` to the AP's deny ACL and kick it if associated."""
    added = runner.run(
        ["hostapd_cli", "-i", ctrl_iface, "deny_acl", "ADD_MAC", mac]
    ).ok
    runner.run(["hostapd_cli", "-i", ctrl_iface, "disassociate", mac])
    return added


def client_drop_peer(runner: CommandRunner, mac: str,
                     bridge_iface: Optional[str] = None) -> bool:
    """Drop ordinary (data) frames from ``mac`` via ebtables.

    Only meaningful for a peer whose data traffic we actually receive; it does
    nothing to management/deauth frames. Caller must ensure ``mac`` passed the
    safety guard.
    """
    argv = ["ebtables", "-A", "INPUT", "-s", mac, "-j", "DROP"]
    if bridge_iface:
        argv[2:2] = ["-i", bridge_iface]
    return runner.run(argv).ok
