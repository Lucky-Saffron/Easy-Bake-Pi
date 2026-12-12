# Easy-Bake-Pi

A one-stop collection of WiFi tools for a Raspberry Pi field rig. Each tool
lives in its own folder with its own step-by-step instructions, so you can
browse to the one you need and follow it start to finish.

## The tools

| Folder | Tool | What it does | Posture |
| --- | --- | --- | --- |
| **[wifi-survey/](wifi-survey/)** | WiFi Survey & Mapping | Capture the WiFi around you with Kismet to map and analyze a physical space (wardriving). | Passive / observe |
| **[deauth-attack/](deauth-attack/)** | Deauthentication Scripts | Boot-time scripts that send 802.11 deauthentication frames at chosen targets. | Offensive |
| **[deauth-defense/](deauth-defense/)** | Deauth Detection & Defense | A passive detector that spots deauth attacks, plus an always-on daemon that defends against them. Sends no attack frames. | Defensive |

**New here?** Open the folder for the tool you want and read its `README.md`.
Each folder is self-contained — you do not need to read the others.

## Hardware you will need

The tools share one basic field rig:

- A **Raspberry Pi** (a Pi 4 or 5 is best).
- An **Alfa USB external WiFi antenna** — a WiFi adapter that can run in
  "monitor mode" so it can listen to the air. The Pi's built-in WiFi cannot do
  everything these tools need on its own.
- A **USB GPS puck** (optional) — only needed if you want map coordinates while
  surveying.

Some tools (the defense daemon especially) work best with **two** WiFi
interfaces: the Pi's built-in radio plus one Alfa adapter. Each tool's README
says exactly what it needs.

## Software you will need

- **Kali Linux** on the Pi is the easiest starting point — it already includes
  most of the tools below. Flashing an SD card with Kali gets you going
  quickly. A "headless" image (no desktop) boots faster; a normal image makes
  it easier to look at captured data afterward. Either works.
- **Kismet** — WiFi survey/capture (used by `wifi-survey/`).
- The **aircrack-ng** suite, especially `airmon-ng` and `aireplay-ng` (used by
  `deauth-attack/` and for putting cards into monitor mode).
- **Python 3** and **scapy** (used by `deauth-defense/`).
- Any drivers your Alfa WiFi card or GPS module need.

Each tool's README lists the one install command for its own requirements, so
you only install what the tool you picked actually uses.

## A note on the project name

This project is called **WiMapper** — the long-term goal is a WiFi survey tool
that maps the layout of a physical space from signal strength. For now the
[wifi-survey/](wifi-survey/) folder covers the Kismet-based survey workflow, and
it is where a dedicated mapper tool will live when it is ready.

## Use responsibly

Several tools here transmit or can disrupt WiFi. Only use them on networks and
devices you own or have explicit, written permission to test. Sending
deauthentication frames at networks you do not control is illegal in many
places.
