"""The always-on deauthentication defense daemon.

Pipeline, per observed 802.11 frame:

    sniff -> parse_deauth_frame -> DeauthTracker -> decide() -> execute()

:meth:`DeauthDefenseDaemon.decide` is pure: given the current tracker state and
PMF posture it returns a list of :class:`Action` records describing what to do,
without performing any I/O. :meth:`execute` carries each action out through the
injected :class:`~wifi_defense.shell.CommandRunner`. This split makes the whole
decision logic unit-testable with no radio and no root, and makes ``--dry-run``
a property of the runner rather than scattered conditionals.
"""
from __future__ import annotations

import logging
import shlex
import subprocess
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from . import countermeasures as cm
from .config import DaemonConfig
from .detection import DeauthEvent, DeauthTracker, parse_deauth_frame
from .pmf import PmfStatus
from .shell import CommandRunner

log = logging.getLogger("wifi_defense")


# Action kinds the daemon can decide on.
ALERT = "alert"
PMF_PROTECTED_NOOP = "pmf_protected_noop"
HOLD_OFF_RECONNECT = "hold_off_reconnect"
LOCK_BSSID = "lock_bssid"
AP_DENY = "ap_deny"
CLIENT_DROP = "client_drop"


@dataclass
class Action:
    """One decided countermeasure/alert. Executing it is a separate step."""

    kind: str
    target: Optional[str] = None       # MAC the action concerns
    detail: str = ""
    event: Optional[DeauthEvent] = None


def confidence_for(event: DeauthEvent) -> str:
    """A blunt confidence label for attacker attribution.

    Deauth source addresses are spoofable, so attribution is never certain. A
    broadcast-target flood is a classic untargeted attack; a directed flood
    naming the BSS as source is the common spoof. We never claim high
    confidence in the *identity* behind the frames.
    """
    if event.is_broadcast_target:
        return "low (broadcast flood; source address is spoofable)"
    return "low (directed flood; source address is spoofable)"


class DeauthDefenseDaemon:
    """Orchestrates detection, prevention posture, and countermeasures."""

    def __init__(
        self,
        config: DaemonConfig,
        runner: Optional[CommandRunner] = None,
        pmf_status: Optional[PmfStatus] = None,
        parser: Callable = parse_deauth_frame,
        clock: Callable[[], float] = None,
    ):
        self.config = config
        self.runner = runner or CommandRunner(dry_run=config.dry_run)
        self.pmf = pmf_status or PmfStatus(
            enforced=False, negotiated=None,
            detail="posture not yet determined")
        self.parser = parser
        import time as _time
        self.clock = clock or _time.monotonic
        self.tracker = DeauthTracker(window_seconds=config.window_seconds)
        self.reconnect = cm.ReconnectController(
            holdoff_seconds=config.reconnect_holdoff_seconds)
        self.blacklist = cm.Blacklist(protected_bssid=None)
        # Per-source last-flag time, for cooldown.
        self._last_flag: Dict[str, float] = {}
        self._protected_bssid: Optional[str] = None

    # -- posture ------------------------------------------------------------

    def set_pmf_status(self, status: PmfStatus) -> None:
        self.pmf = status
        log.info("PMF posture: %s", status.posture_line())

    def set_protected_bssid(self, bssid: Optional[str]) -> None:
        """Record the known-good BSSID so it is never blacklisted."""
        self._protected_bssid = bssid
        self.blacklist.protected_bssid = bssid

    def describe_posture(self) -> str:
        return self.pmf.posture_line()

    # -- decision (pure) ----------------------------------------------------

    def _should_flag(self, transmitter: str, now: float) -> bool:
        """Rate crossed threshold and cooldown elapsed for this source."""
        rate = self.tracker.recent_rate(transmitter, now=now)
        if rate < self.config.rate_threshold:
            return False
        last = self._last_flag.get(transmitter)
        if last is not None and (now - last) < self.config.flag_cooldown_seconds:
            return False
        return True

    def decide(self, event: Optional[DeauthEvent], now: Optional[float] = None
               ) -> List[Action]:
        """Record ``event`` and return the actions it warrants (no I/O).

        Returns an empty list for non-events and for floods still below the
        threshold or inside the cooldown.
        """
        if event is None:
            return []
        now = self.clock() if now is None else now
        self.tracker.record(event)

        transmitter = event.transmitter or "unknown"
        if not self._should_flag(transmitter, now):
            return []
        self._last_flag[transmitter] = now

        rate = self.tracker.recent_rate(transmitter, now=now)
        actions: List[Action] = [
            Action(
                kind=ALERT,
                target=transmitter,
                detail=(f"{event.frame_type} flood: {rate} frames/"
                        f"{self.config.window_seconds:g}s from {transmitter} "
                        f"-> {event.target}; reason={event.reason_text}; "
                        f"confidence={confidence_for(event)}"),
                event=event,
            )
        ]

        # If PMF is actively blocking, the attack is already neutralised; do
        # nothing disruptive, just note it.
        if self.pmf.is_true_block:
            actions.append(Action(
                kind=PMF_PROTECTED_NOOP, target=transmitter,
                detail="PMF active: frames ignored at the radio, no "
                       "mitigation needed", event=event))
            return actions

        # Mitigation path. Protect the handshake by holding off reconnection.
        self.reconnect.note_attack(now)
        actions.append(Action(
            kind=HOLD_OFF_RECONNECT, target=transmitter,
            detail=(f"suppress reassociation for "
                    f"{self.config.reconnect_holdoff_seconds:g}s to avoid "
                    f"leaking a handshake"), event=event))

        role = self._effective_role()
        if role == "client":
            if self._protected_bssid:
                actions.append(Action(
                    kind=LOCK_BSSID, target=self._protected_bssid,
                    detail="lock to known-good BSSID", event=event))
            # Only drop the source as a peer if it is safe (never the BSSID).
            if (self.config.blacklist_enabled
                    and self.blacklist.add(transmitter)):
                actions.append(Action(
                    kind=CLIENT_DROP, target=transmitter,
                    detail="drop data frames from flagged peer (does not "
                           "affect deauth frames)", event=event))
        elif role == "ap":
            if (self.config.blacklist_enabled
                    and self.blacklist.add(transmitter)):
                actions.append(Action(
                    kind=AP_DENY, target=transmitter,
                    detail="deny client MAC on AP and disassociate",
                    event=event))
        return actions

    def _effective_role(self) -> str:
        role = self.config.role
        if role != "auto":
            return role
        # Auto: AP if an AP interface is configured, else client.
        return "ap" if self.config.ap_iface else "client"

    # -- execution ----------------------------------------------------------

    def execute(self, action: Action) -> None:
        """Carry out one action via the runner (or log it, in dry-run)."""
        if action.kind == ALERT:
            log.warning("DEAUTH FLOOD: %s", action.detail)
            self._run_alert_hook(action)
            return
        if action.kind == PMF_PROTECTED_NOOP:
            log.info("%s", action.detail)
            return
        if action.kind == HOLD_OFF_RECONNECT:
            log.warning("handshake protection: %s", action.detail)
            return
        if action.kind == LOCK_BSSID:
            iface = self.config.wpa_ctrl_iface or self.config.managed_iface
            if iface and action.target:
                cm.lock_bssid(self.runner, iface, action.target)
            return
        if action.kind == AP_DENY:
            iface = self.config.hostapd_iface or self.config.ap_iface
            if iface and action.target:
                cm.ap_deny_client(self.runner, iface, action.target)
            return
        if action.kind == CLIENT_DROP:
            if action.target:
                cm.client_drop_peer(self.runner, action.target)
            return
        log.error("unknown action kind: %s", action.kind)

    def _run_alert_hook(self, action: Action) -> None:
        hook = self.config.alert_hook
        if not hook:
            return
        try:
            argv = shlex.split(hook) + [action.detail]
            subprocess.Popen(argv)  # fire-and-forget; never block the loop
        except Exception as exc:  # noqa: BLE001 - never let a hook kill the daemon
            log.error("alert hook failed: %s", exc)

    # -- top-level per-packet / loop ---------------------------------------

    def handle_packet(self, pkt) -> List[Action]:
        """Parse one scapy packet, decide, and execute. Returns the actions."""
        event = self.parser(pkt, channel=self.config.channel)
        actions = self.decide(event)
        for action in actions:
            self.execute(action)
        return actions

    def run(self) -> None:  # pragma: no cover - requires a radio
        """Block in a monitor-mode sniff loop. Requires root and a monitor
        interface; not exercised by the unit tests."""
        from scapy.all import sniff  # local import: heavy, radio-only path
        iface = self.config.monitor_iface
        if not iface:
            raise RuntimeError(
                "monitor_iface is required for the active sniff loop; "
                "configure it or run in reduced mode")
        log.info("deauth-defense starting on %s; %s", iface,
                 self.describe_posture())
        sniff(iface=iface, store=False, prn=self.handle_packet)
