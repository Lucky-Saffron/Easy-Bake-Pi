"""End-to-end: real scapy deauth frames through parse -> decide -> execute."""
from scapy.layers.dot11 import Dot11, Dot11Deauth
from scapy.layers.dot11 import RadioTap

from wifi_defense import daemon as d
from wifi_defense.config import DaemonConfig
from wifi_defense.detection import parse_deauth_frame
from wifi_defense.pmf import PmfStatus
from wifi_defense.shell import CommandRunner

BSSID = "aa:bb:cc:dd:ee:ff"
ATTACKER = "11:22:33:44:55:66"
VICTIM = "99:88:77:66:55:44"


def deauth_pkt(transmitter=ATTACKER, target=VICTIM, bssid=BSSID, reason=7):
    return (RadioTap() /
            Dot11(type=0, subtype=12, addr1=target, addr2=transmitter,
                  addr3=bssid) /
            Dot11Deauth(reason=reason))


def test_scapy_frame_parses():
    event = parse_deauth_frame(deauth_pkt(), channel=6)
    assert event is not None
    assert event.frame_type == "deauth"
    assert event.transmitter == ATTACKER
    assert event.target == VICTIM
    assert event.bssid == BSSID
    assert event.reason_code == 7
    assert event.channel == 6


def test_non_deauth_frame_ignored():
    # A beacon-ish management frame (subtype 8) is not a deauth/disassoc.
    pkt = RadioTap() / Dot11(type=0, subtype=8, addr1=VICTIM,
                             addr2=BSSID, addr3=BSSID)
    assert parse_deauth_frame(pkt) is None


def test_handle_packet_end_to_end():
    cfg = DaemonConfig(role="client", rate_threshold=3, window_seconds=10,
                       flag_cooldown_seconds=0, dry_run=True,
                       managed_iface="wlan0", wpa_ctrl_iface="wlan0")
    daemon = d.DeauthDefenseDaemon(
        cfg, runner=CommandRunner(dry_run=True),
        pmf_status=PmfStatus(enforced=False, negotiated=None, detail="t"))
    daemon.set_protected_bssid(BSSID)

    last = []
    for _ in range(3):
        last = daemon.handle_packet(deauth_pkt())
    kinds = [a.kind for a in last]
    assert d.ALERT in kinds
    assert d.HOLD_OFF_RECONNECT in kinds
    # Real commands were recorded through the dry-run runner.
    assert daemon.runner.history
