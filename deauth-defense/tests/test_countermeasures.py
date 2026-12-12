from wifi_defense import countermeasures as cm
from wifi_defense.shell import CommandRunner

BSSID = "aa:bb:cc:dd:ee:ff"
ATTACKER = "11:22:33:44:55:66"


def test_is_safe_to_blacklist_guards():
    # Never blacklist None, broadcast, or the protected BSSID.
    assert cm.is_safe_to_blacklist(None, BSSID) is False
    assert cm.is_safe_to_blacklist("", BSSID) is False
    assert cm.is_safe_to_blacklist(cm.BROADCAST, BSSID) is False
    assert cm.is_safe_to_blacklist(BSSID, BSSID) is False
    # Case-insensitive match on the protected BSSID.
    assert cm.is_safe_to_blacklist(BSSID.upper(), BSSID) is False
    # A genuinely different MAC is safe.
    assert cm.is_safe_to_blacklist(ATTACKER, BSSID) is True


def test_blacklist_refuses_protected_bssid():
    bl = cm.Blacklist(protected_bssid=BSSID)
    assert bl.add(BSSID) is False
    assert BSSID not in bl
    assert bl.add(ATTACKER) is True
    assert ATTACKER in bl
    assert ATTACKER.upper() in bl  # membership is case-insensitive


def test_reconnect_controller_holdoff():
    rc = cm.ReconnectController(holdoff_seconds=20)
    assert rc.allow_reconnect(now=100) is True
    rc.note_attack(now=100)
    assert rc.should_hold_off(now=105) is True
    assert rc.should_hold_off(now=119.9) is True
    assert rc.should_hold_off(now=120.1) is False
    assert rc.allow_reconnect(now=120.1) is True


def test_reconnect_note_extends_window():
    rc = cm.ReconnectController(holdoff_seconds=20)
    rc.note_attack(now=100)   # until 120
    rc.note_attack(now=115)   # extends to 135
    assert rc.should_hold_off(now=130) is True


def test_lock_bssid_argv():
    runner = CommandRunner(dry_run=True)
    assert cm.lock_bssid(runner, "wlan0", BSSID) is True
    assert runner.history[-1] == ("wpa_cli", "-i", "wlan0", "bssid", "0", BSSID)


def test_ap_deny_client_argv():
    runner = CommandRunner(dry_run=True)
    assert cm.ap_deny_client(runner, "wlan0", ATTACKER) is True
    assert ("hostapd_cli", "-i", "wlan0", "deny_acl", "ADD_MAC", ATTACKER) \
        in runner.history
    assert ("hostapd_cli", "-i", "wlan0", "disassociate", ATTACKER) \
        in runner.history


def test_client_drop_peer_argv():
    runner = CommandRunner(dry_run=True)
    assert cm.client_drop_peer(runner, ATTACKER) is True
    assert runner.history[-1] == (
        "ebtables", "-A", "INPUT", "-s", ATTACKER, "-j", "DROP")
