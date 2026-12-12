"""Unit tests for the shared deauth detection core.

These build synthetic 802.11 frames with scapy and assert the parser and
tracker behave correctly. No root or radio needed.
"""
import time

from scapy.all import RadioTap, Dot11, Dot11Deauth, Dot11Disas

from wifi_defense.detection import (
    DeauthEvent,
    DeauthTracker,
    parse_deauth_frame,
    reason_text,
)

TX = "11:22:33:44:55:66"   # transmitter / attacker (addr2)
TARGET = "aa:bb:cc:dd:ee:ff"  # victim client (addr1)
BSSID = "11:22:33:44:55:66"


def _deauth(dst=TARGET, src=TX, bssid=BSSID, reason=7, rssi=-42):
    # present='dBm_AntSignal' mirrors how a real monitor-mode radiotap header
    # advertises that the signal field is populated.
    rt = RadioTap(present="dBm_AntSignal", dBm_AntSignal=rssi)
    dot11 = Dot11(type=0, subtype=12, addr1=dst, addr2=src, addr3=bssid)
    return RadioTap(bytes(rt / dot11 / Dot11Deauth(reason=reason)))


def _disassoc(dst=TARGET, src=TX, bssid=BSSID, reason=8, rssi=-55):
    rt = RadioTap(present="dBm_AntSignal", dBm_AntSignal=rssi)
    dot11 = Dot11(type=0, subtype=10, addr1=dst, addr2=src, addr3=bssid)
    return RadioTap(bytes(rt / dot11 / Dot11Disas(reason=reason)))


def test_parses_deauth_frame_fields():
    event = parse_deauth_frame(_deauth())
    assert event is not None
    assert event.frame_type == "deauth"
    assert event.transmitter == TX
    assert event.target == TARGET
    assert event.bssid == BSSID
    assert event.reason_code == 7


def test_parses_disassoc_as_distinct_type():
    event = parse_deauth_frame(_disassoc())
    assert event is not None
    assert event.frame_type == "disassoc"
    assert event.reason_code == 8


def test_extracts_rssi_from_radiotap():
    event = parse_deauth_frame(_deauth(rssi=-42))
    assert event.rssi == -42


def test_rssi_is_none_when_radiotap_absent():
    # A bare Dot11 deauth with no RadioTap header: RSSI unknown, not a crash.
    pkt = Dot11(type=0, subtype=12, addr1=TARGET, addr2=TX, addr3=BSSID) / Dot11Deauth(reason=1)
    event = parse_deauth_frame(pkt)
    assert event is not None
    assert event.rssi is None


def test_ignores_non_deauth_frames():
    beacon = RadioTap() / Dot11(type=0, subtype=8, addr1=TARGET, addr2=TX, addr3=BSSID)
    assert parse_deauth_frame(beacon) is None


def test_reason_text_known_and_unknown():
    assert reason_text(7) != ""
    assert "7" in reason_text(7) or reason_text(7)  # has human text
    # Unknown code still yields a non-empty, safe string.
    assert reason_text(999)


def test_event_timestamp_defaults_to_now():
    before = time.time()
    event = parse_deauth_frame(_deauth())
    after = time.time()
    assert before <= event.timestamp <= after


def test_tracker_counts_per_transmitter():
    tracker = DeauthTracker()
    tracker.record(parse_deauth_frame(_deauth()))
    tracker.record(parse_deauth_frame(_deauth()))
    tracker.record(parse_deauth_frame(_deauth(src="99:99:99:99:99:99")))

    assert tracker.count(TX) == 2
    assert tracker.count("99:99:99:99:99:99") == 1
    assert tracker.count("00:00:00:00:00:00") == 0


def test_tracker_rate_counts_only_recent_events():
    tracker = DeauthTracker(window_seconds=10)
    now = 1000.0
    for i in range(5):
        ev = parse_deauth_frame(_deauth())
        ev.timestamp = now - 20 + i  # old, outside the 10s window
        tracker.record(ev)
    for i in range(3):
        ev = parse_deauth_frame(_deauth())
        ev.timestamp = now - 2 + (i * 0.1)  # recent, inside window
        tracker.record(ev)

    assert tracker.recent_rate(TX, now=now) == 3


def test_tracker_remembers_last_observation():
    tracker = DeauthTracker()
    tracker.record(parse_deauth_frame(_deauth(rssi=-70, reason=3)))
    last = tracker.last(TX)
    assert last.rssi == -70
    assert last.reason_code == 3
