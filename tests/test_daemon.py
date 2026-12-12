import pytest

from wifi_defense import daemon as d
from wifi_defense.config import DaemonConfig
from wifi_defense.detection import DeauthEvent
from wifi_defense.pmf import PmfStatus
from wifi_defense.shell import CommandRunner

BSSID = "aa:bb:cc:dd:ee:ff"
ATTACKER = "11:22:33:44:55:66"
VICTIM = "99:88:77:66:55:44"


def make_event(transmitter=ATTACKER, target=VICTIM, bssid=BSSID,
               frame_type="deauth", reason_code=7, ts=0.0):
    return DeauthEvent(frame_type=frame_type, transmitter=transmitter,
                       target=target, bssid=bssid, reason_code=reason_code,
                       rssi=-50, channel=6, timestamp=ts)


def make_daemon(role="client", threshold=5, pmf_active=False,
                protected_bssid=None, dry_run=True, blacklist=True):
    cfg = DaemonConfig(role=role, rate_threshold=threshold,
                       window_seconds=10, flag_cooldown_seconds=15,
                       reconnect_holdoff_seconds=20, dry_run=dry_run,
                       blacklist_enabled=blacklist,
                       managed_iface="wlan0", wpa_ctrl_iface="wlan0",
                       ap_iface=("wlan0" if role == "ap" else None),
                       hostapd_iface=("wlan0" if role == "ap" else None))
    pmf = PmfStatus(enforced=pmf_active, negotiated=pmf_active or None,
                    detail="test")
    daemon = d.DeauthDefenseDaemon(cfg, runner=CommandRunner(dry_run=dry_run),
                                   pmf_status=pmf)
    if protected_bssid:
        daemon.set_protected_bssid(protected_bssid)
    return daemon


def flood(daemon, n, start=0.0, step=0.1, **ev):
    """Feed n events at increasing timestamps; return actions from the last."""
    actions = []
    t = start
    for _ in range(n):
        actions = daemon.decide(make_event(ts=t, **ev), now=t)
        t += step
    return actions


def test_below_threshold_no_actions():
    daemon = make_daemon(threshold=5)
    actions = flood(daemon, 4)
    assert actions == []


def test_threshold_triggers_alert_and_mitigation():
    daemon = make_daemon(threshold=5, role="client",
                         protected_bssid=BSSID)
    actions = flood(daemon, 5)
    kinds = [a.kind for a in actions]
    assert d.ALERT in kinds
    assert d.HOLD_OFF_RECONNECT in kinds
    assert d.LOCK_BSSID in kinds
    assert d.CLIENT_DROP in kinds


def test_cooldown_suppresses_repeat_flag():
    daemon = make_daemon(threshold=5)
    first = flood(daemon, 5, start=0.0)
    assert first  # flagged at ~t=0.4
    # One more event inside the cooldown window -> no new flag.
    again = daemon.decide(make_event(ts=0.5), now=0.5)
    assert again == []


def test_pmf_active_does_not_disrupt():
    daemon = make_daemon(threshold=5, pmf_active=True, role="client",
                         protected_bssid=BSSID)
    actions = flood(daemon, 5)
    kinds = [a.kind for a in actions]
    assert d.ALERT in kinds
    assert d.PMF_PROTECTED_NOOP in kinds
    # No disruptive mitigation when PMF already blocks the attack.
    assert d.HOLD_OFF_RECONNECT not in kinds
    assert d.LOCK_BSSID not in kinds
    assert d.CLIENT_DROP not in kinds


def test_never_blacklists_spoofed_bssid_source():
    # Attacker spoofs the AP's BSSID as the source (the common case).
    daemon = make_daemon(threshold=5, role="client", protected_bssid=BSSID)
    actions = flood(daemon, 5, transmitter=BSSID)
    kinds = [a.kind for a in actions]
    assert d.ALERT in kinds            # still alerts
    assert d.HOLD_OFF_RECONNECT in kinds  # still protects the handshake
    assert d.CLIENT_DROP not in kinds  # but must NOT blacklist the AP
    assert BSSID not in daemon.blacklist


def test_broadcast_target_not_blacklisted_when_source_is_bssid():
    daemon = make_daemon(threshold=5, role="client", protected_bssid=BSSID)
    actions = flood(daemon, 5, transmitter=BSSID,
                    target="ff:ff:ff:ff:ff:ff")
    assert d.CLIENT_DROP not in [a.kind for a in actions]


def test_ap_role_denies_client():
    daemon = make_daemon(threshold=5, role="ap", protected_bssid=BSSID)
    actions = flood(daemon, 5)
    kinds = [a.kind for a in actions]
    assert d.AP_DENY in kinds
    assert d.LOCK_BSSID not in kinds


def test_blacklist_disabled_skips_drop():
    daemon = make_daemon(threshold=5, role="client", protected_bssid=BSSID,
                         blacklist=False)
    actions = flood(daemon, 5)
    assert d.CLIENT_DROP not in [a.kind for a in actions]
    assert d.HOLD_OFF_RECONNECT in [a.kind for a in actions]  # still mitigates


def test_reconnect_holdoff_engaged_after_flag():
    daemon = make_daemon(threshold=5, role="client", protected_bssid=BSSID)
    flood(daemon, 5, start=0.0)
    # Attack noted around t=0.4; hold-off is 20s.
    assert daemon.reconnect.should_hold_off(now=10) is True
    assert daemon.reconnect.should_hold_off(now=100) is False


def test_execute_runs_commands_via_runner():
    daemon = make_daemon(threshold=5, role="client", protected_bssid=BSSID,
                         dry_run=True)
    actions = flood(daemon, 5)
    daemon.runner.history.clear()
    for a in actions:
        daemon.execute(a)
    # The LOCK_BSSID and CLIENT_DROP actions should have produced commands.
    flat = [tuple(c) for c in daemon.runner.history]
    assert any("bssid" in c for c in flat)
    assert any("ebtables" in c[0] for c in flat)


def test_none_event_is_ignored():
    daemon = make_daemon()
    assert daemon.decide(None, now=0.0) == []


def test_confidence_label_mentions_spoofable():
    directed = d.confidence_for(make_event())
    broadcast = d.confidence_for(make_event(target="ff:ff:ff:ff:ff:ff"))
    assert "spoofable" in directed
    assert "broadcast" in broadcast
