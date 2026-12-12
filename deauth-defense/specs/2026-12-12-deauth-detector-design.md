# Deauth-Frame Detector — Design (short)

**Status:** Approved (approach A, default settings)
**Date:** 2026-12-12
**Project:** Easy-Bake-Pi (Raspberry Pi recon/defense rig)

## Intent and why

A **passive** monitor that watches the wireless environment for 802.11
deauthentication and disassociation frames and reports each one to the
operator with full detail: the transmitter's MAC, RSSI and channel, plus the
target(s) the frame is aimed at and the BSSID involved. Used defensively — to
notice deauth attacks against the operator's own network — and to verify the
rig's own deauth scripts are behaving as intended. It transmits nothing.

This is the detection half of a pair. A sibling thread builds an active
blocking daemon (item 2); the frame-parsing/detection logic lives in a shared
module so that daemon imports it rather than reinventing it.

## Goals

- Detect deauth (management subtype 0x0C) and disassociation (0x0A) frames in
  real time on a monitor-mode interface.
- For each frame, surface: frame type, transmitter (addr2), target (addr1),
  BSSID (addr3), RSSI, channel, 802.11 reason code, and timestamp.
- Live operator view aggregated by transmitter, with running counts, plus an
  optional structured log (CSV/JSON) for later analysis.
- A clean, importable detection module reusable by the item-2 daemon.
- Fit the existing rig: `airmon-ng` for monitor mode, Alfa card, `wlan0`
  default, runnable on a Pi.

## Non-goals

- No transmitting, no active defense (that is item 2).
- Not a replacement for Kismet's own alerting; this is a focused, transparent,
  scriptable tool.
- No attribution/geolocation of the attacker beyond RSSI as a proximity hint.

## Anti-goals

- Emitting any frame (would break the passive premise and is detectable).
- Depending on a running Kismet instance or external services.
- Silently missing frames with no indication of coverage (channel hopping
  samples the air, so the tool is explicit about dwell and which channel it is
  on).

## Constraints

- Pi-class compute; monitor mode via `airmon-ng check kill` / `start`.
- RSSI comes from the radiotap header and may be absent on some drivers; the
  tool degrades gracefully (reports "n/a") rather than crashing.
- A single radio can only listen on one channel at a time. Channel hopping
  gives breadth at the cost of completeness; locking a channel gives
  completeness on that channel only. The operator chooses.

## Approaches considered

- **A — Python + Scapy (CHOSEN).** Sniff the monitor interface, parse frames
  in code, extract addresses/RSSI/channel/reason. Detection logic factored into
  a shared module (`wifi_defense.detection`) that both this CLI and the item-2
  daemon import. Structured output is straightforward. Scapy ships in Kali.
- **B — Bash + tshark.** A wrapper over a tshark display filter. Lighter and
  matches the repo's current bash scripts, but hard to factor into a reusable
  module for the daemon and awkward for structured per-frame output. Rejected
  because the shared-module reuse is a primary goal.
- **C — Consume Kismet alerts.** Kismet already flags deauth floods. Rejected:
  ties detection to a running Kismet instance, is less transparent, and does
  not give the per-frame, scriptable record the daemon needs.

## The design (decisions made)

### Module layout

- `wifi_defense/detection.py` — the shared, import-safe core. No root, no I/O
  side effects on import. Contains:
  - `DeauthEvent` dataclass: `frame_type` (`deauth`/`disassoc`), `transmitter`,
    `target`, `bssid`, `rssi` (int or None), `channel` (int or None),
    `reason_code` (int or None), `reason_text`, `timestamp` (epoch float).
  - `parse_deauth_frame(pkt) -> DeauthEvent | None` — returns an event for a
    deauth/disassoc frame, else `None`. Pure function over a scapy packet; this
    is the unit-tested heart and what the daemon reuses.
  - `REASON_CODES` map (802.11 reason code → human text).
  - A small `DeauthTracker` that accumulates events keyed by transmitter and
    exposes per-transmitter counts and a short rolling-window rate, so both the
    detector's live table and the daemon's flagging can share counting logic.
- `wifi_defense/detector.py` — the operator CLI. Owns monitor-mode setup,
  channel hopping, the scapy sniff loop, the live console table, and logging.
  Imports everything factual from `detection.py`.
- `tests/test_detection.py` — unit tests that build synthetic RadioTap/Dot11
  frames and assert the parser and tracker behave correctly. Runs without root
  or a radio.

### CLI behavior (defaults)

- `--interface/-i wlan0` (default). `--setup` runs `airmon-ng check kill` and
  `airmon-ng start` first; without it, assumes the interface is already in
  monitor mode.
- Channel hopping by default across the 2.4GHz band (1–13) and, if the card
  supports them, common 5GHz channels, with `--dwell` seconds per channel
  (default 0.5s). `--channel N` locks to one channel for complete capture there
  and disables hopping.
- `--disassoc/--no-disassoc` toggles whether disassociation frames count
  (default on, flagged distinctly from deauth).
- Live table keyed by transmitter MAC: columns for type, target, BSSID, channel,
  last RSSI, count, last reason. Redraws as events arrive.
- `--log FILE` writes every event; format inferred from extension
  (`.csv`/`.json`/`.jsonl`), default CSV. Logging is append-only and flushed per
  event so a killed process keeps its data.
- `--quiet` suppresses the live table (log only), for headless/service use.

### Operation notes (for the README, later)

- Must run as root (raw sockets / monitor mode).
- Reminds the operator that channel hopping samples the air; for watching one
  known AP, lock its channel.
- Does not touch the internal-WiFi blacklist or the deauth service; it only
  reads.

## What's left to the builder

- Exact 5GHz channel list to probe (keep conservative/region-safe; make it
  easy to extend).
- Console redraw mechanism (simple full-redraw vs. curses) — pick the simplest
  that stays readable on a Pi over SSH.
