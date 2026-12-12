# Deauthentication Defense Daemon — Design

**Status:** Draft for approval
**Date:** 2026-12-12
**Project:** Easy-Bake-Pi
**Companion:** item (1), the passive deauth *detector*, is a sibling effort that
produces the shared `wifi_defense.detection` module this daemon consumes.

## Intent and why

A single defensive script, droppable onto **any** Linux device — whether that
device is a WiFi *client* (station) or an *access point* — that protects the
device against **deauthentication attacks**. It runs always-on as a systemd
service and provides an active, standing countermeasure: it watches for a
source flooding deauth/disassoc frames, flags it, and takes the strongest
defensive action physically available on that device.

This is a **defensive** tool for authorized security assessments and for
hardening the operator's own devices. It sends no attack frames.

## The one hard fact this design is built around

**A device cannot filter deauthentication frames out of the air.** On an open
or pre-802.11w network, deauth/disassoc are *unauthenticated* management
frames; the victim's NIC has no cryptographic way to reject a spoofed one, and
typically acts on it before software sees it. There is no firewall rule for
RF. Two consequences shape everything below:

1. **The only true "block" is 802.11w / PMF** (Protected Management Frames),
   which cryptographically authenticates management frames so a spoofed deauth
   is silently ignored. It requires both ends to support it. Where available,
   the attack simply stops working. This is the daemon's *prevention* layer and
   its first-class goal.

2. **Where PMF is unavailable, the daemon cannot block — it mitigates.** It
   detects the flood, flags the (spoofed, low-confidence) source, protects the
   host's WPA handshake by controlling reconnection, blacklists the attacker
   where that is genuinely enforceable, and alerts the operator.

### Two misconceptions corrected, because they change the build

- **"Locate the attacker's MAC."** A deauth frame's source address is almost
  always *spoofed* to be the AP's BSSID (or the victim's own MAC). So the
  address in the frame is not the attacker's radio. Blindly blacklisting it
  would blacklist your own AP and complete the attack. The daemon therefore
  reports the *claimed* source/target with a **confidence label** and
  heuristics (rate, broadcast vs directed, sequence-number anomalies), and
  **never** blacklists the currently-associated BSSID.

- **"Protect the handshake" and "blacklist traffic."** A WPA 4-way handshake is
  captured precisely when a client is *forced to reconnect* — the purpose of a
  deauth flood. So handshake protection = **not reconnecting under attack**.
  With PMF on, deauths fail and no reconnect occurs. Without PMF, the daemon
  rate-limits/holds off reassociation and locks to the known-good BSSID so it
  is not continuously leaking fresh handshakes. A **MAC blacklist** is
  genuinely enforceable in the **AP role** (`hostapd` deny list) and for an
  *associated* client's ordinary (data) traffic (`ebtables`); it cannot touch
  spoofed deauth frames.

## Goals

- One Python daemon, portable to any Linux device, configured for **client** or
  **AP** role (or auto-detected), running as an always-on systemd service that
  mirrors the repo's existing service pattern.
- **Prevention layer:** configure and *verify* 802.11w/PMF (prefer WPA3/SAE
  where available) for the active connection (client) or for served clients
  (AP). Report whether the host is actually PMF-protected.
- **Detection layer:** reuse the sibling's `wifi_defense.detection` module on a
  monitor interface to see deauth/disassoc frames, with per-source
  sliding-window rate tracking.
- **Countermeasure layer (fallback when PMF is unavailable / under active
  attack):**
  - flag the flood source with a confidence label and full metadata (claimed
    source/target MAC, RSSI, channel, reason code, rate);
  - protect the handshake by controlling reconnection (hold-off / rate-limit,
    BSSID lock);
  - blacklist where enforceable (AP: `hostapd` deny; client: `ebtables` drop of
    data frames from a flagged *associated* MAC), never the current BSSID;
  - alert the operator (structured log; optional hooks for LED/console/
    notification).
- Honest, loud reporting: the daemon always tells the operator which posture is
  actually in force (true block via PMF, or mitigation-only).

## Non-goals

- Filtering/dropping deauth frames at the radio (physically impossible).
- Reliable attacker attribution from spoofed frames (heuristic only).
- A GUI or live dashboard (structured logs + optional hooks only).
- Replacing or interfering with the existing attack/survey scripts; the daemon
  is a separate, independent component.

## Anti-goals (failure even if it runs)

- **Blacklisting the host's own AP** because a spoofed deauth named it — this
  would do the attacker's job. Guard against it explicitly.
- Claiming to "block" when only mitigation is in force — the operator must
  never be misled about their real protection.
- A panicked reconnect loop under attack that leaks a fresh handshake on every
  cycle (the exact thing an attacker wants).
- Requiring two radios where none exist without saying so (see constraints).

## Constraints

- **Radios.** True monitor-mode detection needs an interface that can enter
  monitor mode. Defending a *client* link while *also* sniffing ideally wants a
  second interface (one managed/associated, one monitor); on single-radio
  devices the daemon runs in a reduced mode (PMF prevention + connection
  watching via `wpa_supplicant` events, without raw frame sniffing) and says
  so. AP role: the AP's own radio serves clients; monitoring may use a second
  interface if present.
- **Privilege.** Needs root for monitor mode, `iw`/`wpa_cli`/`hostapd_cli`/
  `ebtables`. The daemon drops no privileges but shells out to these tools.
- **Platform.** Targets Kali/Debian on Pi-class and general Linux. Python 3 +
  Scapy (already present on Kali). External tools: `iw`, `wpa_supplicant`/
  `wpa_cli`, `hostapd`/`hostapd_cli`, `ebtables` (or `nftables` bridge),
  `aircrack-ng` not required.
- **PMF availability is out of our control.** If the peer (AP for a client, or
  a legacy client for an AP) does not support PMF, prevention is unavailable
  and only mitigation remains. The daemon detects and reports this.

## Approaches considered

**1 — Bash, matching the existing rig.** Fits the repo's style. Rejected as the
primary: an always-on, stateful daemon with per-source rate windows, two roles,
PMF state machine, and blacklist bookkeeping is fragile and unreadable in bash.

**2 — Python daemon (CHOSEN).** Long-running service: own monitor-mode
`sniff()` loop feeding the shared `wifi_defense.detection` parser and a
`DeauthTracker`; threshold-driven countermeasure/PMF layer; config file for
role/interfaces/thresholds; shells out to `wpa_cli`/`hostapd_cli`/`ebtables`/
`iw`; systemd unit mirroring the repo pattern. Chosen: only option that carries
always-on + stateful + portable + two roles cleanly, and Python/Scapy are on
Kali. Reuses the sibling detection module.

**3 — Harden-first (PMF config + thin alert-only watcher).** Rejected as the
whole: it is the most honest but drops the active flag/countermeasure behavior
Lucky-Saffron explicitly asked for. Its PMF-hardening is **absorbed into option 2** as
the prevention layer.

## The design (decisions made)

### Package layout

Shared package `wifi_defense` (co-owned with the detector thread):

- `wifi_defense/detection.py` — **owned by the detector thread.** Passive
  parsing: `parse_deauth_frame`, `DeauthEvent`, `DeauthTracker`, `REASON_CODES`.
  This daemon imports it and does not modify it.
- `wifi_defense/config.py` — load/validate daemon config (role, interfaces,
  thresholds, countermeasure toggles) from a file with sane defaults.
- `wifi_defense/pmf.py` — prevention layer: detect PMF capability, enforce/
  verify `ieee80211w` for client (`wpa_supplicant`) and AP (`hostapd`), report
  posture.
- `wifi_defense/countermeasures.py` — reconnection control (hold-off, BSSID
  lock), enforceable blacklisting (AP `hostapd` deny; client `ebtables`),
  with the never-blacklist-current-BSSID guard.
- `wifi_defense/daemon.py` — the always-on orchestrator: sniff loop → tracker →
  threshold → prevention/countermeasure/alert; signal handling; reduced-mode
  fallback on single-radio devices.
- `wifi_defense/__main__.py` / console entry — CLI: `--role`, `--config`,
  `--dry-run`, `--iface`, etc.
- `systemd/deauth-defense.service` — unit mirroring the repo's documented
  pattern.
- `tests/` — unit tests with all radio/subprocess I/O mocked (no hardware, no
  root needed to run the suite).
- README section documenting install, config, roles, and the honest
  posture reporting.

### Control flow (per observed deauth/disassoc frame)

1. `parse_deauth_frame(pkt)` → `DeauthEvent` (or skip).
2. Feed `DeauthTracker.record(event)`; compute `recent_rate(transmitter)`.
3. If rate crosses the configured threshold → **flag**: emit a structured alert
   with metadata + confidence label.
4. Apply countermeasures for the role, subject to the current PMF posture:
   - If PMF is already enforced and negotiated: log that the attack is being
     ignored at the radio; take no disruptive action.
   - Else (client): hold off/rate-limit reassociation, lock BSSID; optionally
     `ebtables`-drop data frames from a flagged *associated* MAC (never the
     BSSID).
   - Else (AP): add the flagged client MAC to the `hostapd` deny list (guarded),
     deauth-protect served clients via `ieee80211w`.
5. Decay old observations from the tracker window.

### Safety guards (explicit)

- Current/known-good BSSID is never blacklisted.
- Mitigation actions are rate-limited and reversible; a `--dry-run` mode logs
  intended actions without executing them.
- The daemon logs its **actual posture** ("PMF ENFORCED — true block" vs
  "MITIGATION ONLY — frames not blockable") at startup and on every state
  change.

### Integration with the detector thread (merge sequencing)

Both efforts share one canonical `wifi_defense/detection.py`, owned by the
detector thread. To avoid a duplicate-file conflict: the **detector PR lands
first**, then this daemon branch rebases onto it so this PR adds only
`config.py`, `pmf.py`, `countermeasures.py`, `daemon.py`, `__main__.py`, the
systemd unit, tests, and README — importing the detection module rather than
duplicating it. (For development before either branch is pushed, the detection
module is vendored locally from the shared project folder and removed from the
final daemon PR.)

## What's left to the builder

- Exact config file format (INI vs YAML vs TOML) and default threshold values —
  builder's call, documented in README; defaults tuned to "clearly abnormal"
  deauth rates with headroom above normal roaming churn.
- Precise `wpa_cli`/`hostapd_cli`/`ebtables`/`iw` invocations and parsing of
  their output per tool version — builder verifies against Kali's versions.
- Single-radio reduced-mode detail: how far connection-event watching via
  `wpa_supplicant` control socket substitutes for raw sniffing.
- Alert hook interface (shell-command hook vs Python entry points).
