#!/usr/bin/env python3
"""Passive deauthentication-frame detector for the Easy-Bake-Pi rig.

Watches a monitor-mode interface for 802.11 deauth/disassoc frames and reports,
for each, the transmitter (attacker) MAC/RSSI/channel and the target it is
aimed at. Transmits nothing. For AUTHORIZED defensive monitoring and for
testing the rig's own deauth scripts.

Detection logic lives in wifi_defense.detection and is shared with the active
blocking daemon (item 2).

Run as root (monitor mode / raw sockets):

    sudo python3 -m wifi_defense.detector --setup -i wlan0
    sudo python3 -m wifi_defense.detector -i wlan0mon --channel 6 --log hits.csv
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import asdict
from typing import List, Optional

from .detection import DeauthEvent, DeauthTracker, parse_deauth_frame

# 2.4GHz channels 1-13 (14 is Japan-only); a conservative, widely legal set of
# 5GHz channels. Extend _CHANNELS_5 for your region/hardware as needed.
_CHANNELS_24 = list(range(1, 14))
_CHANNELS_5 = [36, 40, 44, 48, 149, 153, 157, 161]


def channels_for_band(band: str) -> List[int]:
    """Channel list for a band selector: '2.4', '5', or 'both'."""
    if band == "2.4":
        return list(_CHANNELS_24)
    if band == "5":
        return list(_CHANNELS_5)
    if band == "both":
        return _CHANNELS_24 + _CHANNELS_5
    raise ValueError(f"unknown band: {band!r}")


def choose_logger_format(path: str) -> str:
    """Infer log format from a path's extension. Defaults to csv."""
    lower = path.lower()
    if lower.endswith(".jsonl"):
        return "jsonl"
    if lower.endswith(".json"):
        return "json"
    if lower.endswith(".csv"):
        return "csv"
    return "csv"


def event_to_record(event: DeauthEvent) -> dict:
    """Flat, serializable record for logging."""
    rec = asdict(event)
    rec["reason_text"] = event.reason_text
    rec["iso_time"] = time.strftime(
        "%Y-%m-%dT%H:%M:%S", time.localtime(event.timestamp)
    )
    return rec


_CSV_FIELDS = [
    "iso_time",
    "timestamp",
    "frame_type",
    "transmitter",
    "target",
    "bssid",
    "channel",
    "rssi",
    "reason_code",
    "reason_text",
]


class EventLogger:
    """Append-only logger. Flushes per event so a killed process keeps data.

    csv/jsonl stream one record at a time. json rewrites a valid array on each
    write (fine for post-walk analysis; use jsonl for very long runs).
    """

    def __init__(self, path: str, fmt: Optional[str] = None):
        self.path = path
        self.fmt = fmt or choose_logger_format(path)
        self._records: List[dict] = []
        new_file = not os.path.exists(path) or os.path.getsize(path) == 0
        self._fh = open(path, "a", newline="", encoding="utf-8")
        if self.fmt == "csv":
            import csv

            self._csv = csv.DictWriter(self._fh, fieldnames=_CSV_FIELDS)
            if new_file:
                self._csv.writeheader()
                self._fh.flush()

    def write(self, event: DeauthEvent) -> None:
        rec = event_to_record(event)
        if self.fmt == "csv":
            self._csv.writerow({k: rec.get(k, "") for k in _CSV_FIELDS})
            self._fh.flush()
        elif self.fmt == "jsonl":
            self._fh.write(json.dumps(rec) + "\n")
            self._fh.flush()
        elif self.fmt == "json":
            self._records.append(rec)
            self._fh.seek(0)
            self._fh.truncate()
            self._fh.write(json.dumps(self._records, indent=2))
            self._fh.flush()

    def close(self) -> None:
        try:
            self._fh.flush()
        finally:
            self._fh.close()


# --------------------------------------------------------------------------
# Monitor-mode setup and channel hopping (I/O; exercised against hardware).
# --------------------------------------------------------------------------

def _run(cmd: List[str]) -> None:
    subprocess.run(cmd, check=False)


def enable_monitor(interface: str) -> str:
    """Put the interface into monitor mode via airmon-ng, as the rig does.

    Returns the monitor interface name (airmon-ng may rename, e.g. wlan0mon).
    """
    _run(["airmon-ng", "check", "kill"])
    _run(["airmon-ng", "start", interface])
    # airmon-ng commonly renames wlan0 -> wlan0mon. Probe both.
    for candidate in (f"{interface}mon", interface):
        if os.path.exists(f"/sys/class/net/{candidate}"):
            return candidate
    return interface


def set_channel(interface: str, channel: int) -> None:
    _run(["iw", "dev", interface, "set", "channel", str(channel)])


class ChannelHopper(threading.Thread):
    """Background thread that cycles the interface through a channel list."""

    def __init__(self, interface: str, channels: List[int], dwell: float):
        super().__init__(daemon=True)
        self.interface = interface
        self.channels = channels
        self.dwell = dwell
        self.current = channels[0] if channels else None
        self._stop = threading.Event()

    def run(self) -> None:
        idx = 0
        while not self._stop.is_set():
            self.current = self.channels[idx % len(self.channels)]
            set_channel(self.interface, self.current)
            idx += 1
            self._stop.wait(self.dwell)

    def stop(self) -> None:
        self._stop.set()


# --------------------------------------------------------------------------
# Live console table
# --------------------------------------------------------------------------

def _fmt_rssi(rssi: Optional[int]) -> str:
    return f"{rssi} dBm" if rssi is not None else "n/a"


def render_table(tracker: DeauthTracker) -> str:
    lines = []
    header = (
        f"{'TRANSMITTER (attacker)':<22} {'TYPE':<9} {'TARGET':<18} "
        f"{'BSSID':<18} {'CH':>3} {'RSSI':>8} {'COUNT':>6} {'~/10s':>6}  REASON"
    )
    lines.append(header)
    lines.append("-" * len(header))
    now = time.time()
    for tx in tracker.transmitters():
        ev = tracker.last(tx)
        if ev is None:
            continue
        target = "broadcast" if ev.is_broadcast_target else (ev.target or "?")
        lines.append(
            f"{tx:<22} {ev.frame_type:<9} {target:<18} "
            f"{(ev.bssid or '?'):<18} {str(ev.channel or '?'):>3} "
            f"{_fmt_rssi(ev.rssi):>8} {tracker.count(tx):>6} "
            f"{tracker.recent_rate(tx, now=now):>6}  {ev.reason_text}"
        )
    return "\n".join(lines)


def _clear_screen() -> None:
    sys.stdout.write("\033[2J\033[H")


# --------------------------------------------------------------------------
# Main sniff loop
# --------------------------------------------------------------------------

def run_detector(args) -> int:
    from scapy.all import sniff  # imported lazily so unit tests need no radio

    interface = args.interface
    if args.setup:
        print(f"[*] Enabling monitor mode on {interface} ...", file=sys.stderr)
        interface = enable_monitor(interface)
        print(f"[*] Capturing on {interface}", file=sys.stderr)

    tracker = DeauthTracker(window_seconds=args.window)
    logger = EventLogger(args.log) if args.log else None

    hopper = None
    locked_channel = args.channel
    if locked_channel is not None:
        set_channel(interface, locked_channel)
        print(f"[*] Locked to channel {locked_channel}", file=sys.stderr)
    else:
        channels = channels_for_band(args.band)
        hopper = ChannelHopper(interface, channels, args.dwell)
        hopper.start()
        print(
            f"[*] Channel-hopping {args.band}GHz "
            f"({len(channels)} channels, {args.dwell}s dwell)",
            file=sys.stderr,
        )

    print(
        "[*] Passive deauth detector running. Nothing is transmitted. "
        "Ctrl-C to stop.\n",
        file=sys.stderr,
    )

    def handle(pkt):
        channel = locked_channel if hopper is None else hopper.current
        event = parse_deauth_frame(pkt, channel=channel)
        if event is None:
            return
        if event.frame_type == "disassoc" and not args.disassoc:
            return
        tracker.record(event)
        if logger is not None:
            logger.write(event)
        if not args.quiet:
            _clear_screen()
            print(render_table(tracker))
            print(f"\n[last: {time.strftime('%H:%M:%S')}]  Ctrl-C to stop.")
        else:
            print(
                f"{time.strftime('%H:%M:%S')} {event.frame_type} "
                f"from {event.transmitter} -> "
                f"{'broadcast' if event.is_broadcast_target else event.target} "
                f"ch={event.channel} rssi={_fmt_rssi(event.rssi)} "
                f"reason={event.reason_text}"
            )

    stop = {"flag": False}

    def _sigint(_signum, _frame):
        stop["flag"] = True

    signal.signal(signal.SIGINT, _sigint)

    try:
        sniff(
            iface=interface,
            prn=handle,
            store=False,
            stop_filter=lambda _p: stop["flag"],
        )
    except PermissionError:
        print("[!] Permission denied. Run as root (sudo).", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"[!] Could not capture on {interface}: {exc}", file=sys.stderr)
        print("    Is the interface in monitor mode? Try --setup.", file=sys.stderr)
        return 1
    finally:
        if hopper is not None:
            hopper.stop()
        if logger is not None:
            logger.close()

    print("\n[*] Stopped.", file=sys.stderr)
    if args.log:
        print(f"[*] Events logged to {args.log}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="deauth-detector",
        description="Passive 802.11 deauth/disassoc frame detector "
        "(defensive monitoring; transmits nothing).",
    )
    p.add_argument(
        "-i", "--interface", default="wlan0",
        help="Capture interface (default: wlan0). With --setup this is the "
        "base interface before airmon-ng renames it.",
    )
    p.add_argument(
        "--setup", action="store_true",
        help="Put the interface into monitor mode first (airmon-ng check "
        "kill / start), like the rig's other scripts.",
    )
    p.add_argument(
        "--channel", type=int, default=None,
        help="Lock to a single channel for complete capture there, instead "
        "of channel-hopping.",
    )
    p.add_argument(
        "--band", choices=["2.4", "5", "both"], default="2.4",
        help="Band to hop when not locked to a channel (default: 2.4).",
    )
    p.add_argument(
        "--dwell", type=float, default=0.5,
        help="Seconds per channel while hopping (default: 0.5).",
    )
    disassoc = p.add_mutually_exclusive_group()
    disassoc.add_argument(
        "--disassoc", dest="disassoc", action="store_true", default=True,
        help="Include disassociation frames (default: on).",
    )
    disassoc.add_argument(
        "--no-disassoc", dest="disassoc", action="store_false",
        help="Ignore disassociation frames; deauth only.",
    )
    p.add_argument(
        "--window", type=float, default=10.0,
        help="Rolling window (seconds) for the per-attacker rate (default: 10).",
    )
    p.add_argument(
        "--log", metavar="FILE", default=None,
        help="Append every event to FILE. Format from extension: "
        ".csv (default), .json, .jsonl.",
    )
    p.add_argument(
        "--quiet", action="store_true",
        help="No live table; stream one line per event (for headless/service "
        "use).",
    )
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return run_detector(args)


if __name__ == "__main__":
    sys.exit(main())
