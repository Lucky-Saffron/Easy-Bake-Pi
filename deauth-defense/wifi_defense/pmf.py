"""Prevention layer: 802.11w / Protected Management Frames (PMF).

PMF is the *only* true defense against deauthentication: when management frames
are cryptographically protected, a spoofed deauth is silently ignored and the
flood does nothing. This module detects whether PMF is in force and enforces it
where the peer supports it, for both the client and AP roles.

The parsing functions are pure and unit-tested; the enforcement functions shell
out through a :class:`~wifi_defense.shell.CommandRunner` so they are testable
without radios or root.

Honesty note carried through the whole daemon: PMF requires *both* ends to
support it. If the AP (client role) or a legacy client (AP role) does not,
prevention is simply unavailable and only mitigation remains. We never pretend
otherwise.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from .shell import CommandRunner


@dataclass
class PmfStatus:
    """Whether PMF is understood to be protecting the host right now."""

    enforced: bool                 # config requests/requires PMF
    negotiated: Optional[bool]     # observed as active on the live link
    detail: str                    # human-readable explanation

    @property
    def is_true_block(self) -> bool:
        """True only when PMF is actually active on the link -- the one
        condition under which deauth frames are genuinely blocked."""
        return bool(self.negotiated)

    def posture_line(self) -> str:
        if self.is_true_block:
            return f"PMF ACTIVE -- deauth frames are blocked at the radio ({self.detail})"
        if self.enforced:
            return (f"PMF REQUESTED but not confirmed active -- treat as "
                    f"MITIGATION ONLY ({self.detail})")
        return f"MITIGATION ONLY -- deauth frames are not blockable ({self.detail})"


# -- pure parsers -----------------------------------------------------------


def parse_wpa_status(text: str) -> Dict[str, str]:
    """Parse ``wpa_cli status`` key=value output into a dict."""
    out: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip()
    return out


def pmf_active_from_wpa_status(status: Dict[str, str]) -> Optional[bool]:
    """Best-effort read of whether PMF is active on a client link.

    wpa_supplicant exposes this inconsistently across versions. We look, in
    order, at ``pmf`` (0/1/2), the ``[MFPC]``/``[MFPR]`` flags sometimes present
    in ``key_mgmt``, and SAE key management (WPA3, which mandates PMF). Returns
    None when nothing conclusive is present.
    """
    if status.get("wpa_state", "").upper() not in ("COMPLETED", ""):
        # Not associated -> nothing is protected right now.
        if status.get("wpa_state"):
            return False
    pmf = status.get("pmf")
    if pmf is not None:
        # pmf=2 required, pmf=1 optional+negotiated, pmf=0 disabled.
        try:
            return int(pmf) >= 1
        except ValueError:
            pass
    key_mgmt = status.get("key_mgmt", "").upper()
    if "SAE" in key_mgmt:  # WPA3-Personal: PMF is mandatory
        return True
    if "MFPC" in key_mgmt or "MFPR" in key_mgmt:
        return True
    return None


def parse_hostapd_conf(text: str) -> Dict[str, str]:
    """Parse a hostapd.conf into a dict of its last-set key=value lines.

    Comment lines (leading ``#``) are ignored, matching hostapd's own parsing.
    """
    out: Dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        out[key.strip()] = value.strip()
    return out


def pmf_from_hostapd_conf(conf: Dict[str, str]) -> Optional[bool]:
    """Whether a hostapd config enforces PMF (ieee80211w=1 or 2)."""
    raw = conf.get("ieee80211w")
    if raw is None:
        return None
    try:
        return int(raw) >= 1
    except ValueError:
        return None


# -- enforcement / inspection (shell-backed) --------------------------------


def client_pmf_status(
    runner: CommandRunner,
    ctrl_iface: Optional[str],
    want_enforced: bool,
) -> PmfStatus:
    """Inspect the live client link for PMF via ``wpa_cli status``."""
    if not ctrl_iface:
        return PmfStatus(enforced=want_enforced, negotiated=None,
                         detail="no managed interface configured")
    res = runner.run(["wpa_cli", "-i", ctrl_iface, "status"])
    if not res.ok or not res.stdout:
        return PmfStatus(enforced=want_enforced, negotiated=None,
                         detail="could not query wpa_supplicant")
    status = parse_wpa_status(res.stdout)
    active = pmf_active_from_wpa_status(status)
    ssid = status.get("ssid", "?")
    return PmfStatus(
        enforced=want_enforced,
        negotiated=active,
        detail=f"ssid={ssid} key_mgmt={status.get('key_mgmt', '?')}",
    )


def enforce_client_pmf(
    runner: CommandRunner,
    ctrl_iface: str,
    network_id: str = "0",
    required: bool = True,
) -> bool:
    """Set ``ieee80211w`` on the active wpa_supplicant network and reload.

    ``required=True`` sets 2 (PMF required); otherwise 1 (optional). Returns
    whether every command succeeded. Does not restart the link beyond
    ``reconfigure`` -- the peer must also support PMF for it to take effect.
    """
    value = "2" if required else "1"
    steps = [
        ["wpa_cli", "-i", ctrl_iface, "set_network", network_id,
         "ieee80211w", value],
        ["wpa_cli", "-i", ctrl_iface, "save_config"],
        ["wpa_cli", "-i", ctrl_iface, "reconfigure"],
    ]
    ok = True
    for step in steps:
        ok = runner.run(step).ok and ok
    return ok


def ap_pmf_status(
    runner: CommandRunner,
    hostapd_conf_text: Optional[str],
) -> PmfStatus:
    """Report PMF posture for the AP role from its hostapd.conf text."""
    if hostapd_conf_text is None:
        return PmfStatus(enforced=False, negotiated=None,
                         detail="hostapd.conf not available")
    conf = parse_hostapd_conf(hostapd_conf_text)
    enforced = bool(pmf_from_hostapd_conf(conf))
    required = conf.get("ieee80211w") == "2"
    return PmfStatus(
        enforced=enforced,
        # On an AP, ieee80211w=2 means served clients' management frames are
        # protected; we treat required-mode as an active block for the BSS.
        negotiated=required or None,
        detail=f"ieee80211w={conf.get('ieee80211w', 'unset')}",
    )
