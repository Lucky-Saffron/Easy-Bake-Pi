# Deauth Detection & Defense (defensive)

Two defensive tools that share one code package (`wifi_defense`):

1. A **passive detector** that listens for deauthentication attacks and shows
   you who is sending them.
2. An **always-on defense daemon** that watches for an attack and takes the
   strongest defensive action the device actually supports.

Neither tool sends attack frames.

← Back to the [project catalog](../README.md).

> **New to the command line?** Follow the full step-by-step
> **[OPERATING-GUIDE.md](OPERATING-GUIDE.md)** in this folder instead. It walks
> you through every single command, from downloading the project to running it
> on the Pi and setting it to start on boot, assuming no prior experience.

> **All commands below are run from inside this `deauth-defense` folder** (the
> one containing the `wifi_defense` folder). After cloning the project:
> ```
> cd Easy-Bake-Pi/deauth-defense
> ```

## What you need

- **Python 3** and **scapy** (both on Kali):
  ```
  sudo apt install python3-scapy
  ```
- A **monitor-mode-capable** WiFi interface to listen to the air. Ideally a
  **second** interface, so one stays connected (or serving, for an access
  point) while the other sniffs. With only one radio the daemon still runs, in a
  reduced mode, and tells you so.
- `iw`, `wpa_supplicant`/`wpa_cli`, `hostapd`/`hostapd_cli`, and `ebtables` as
  needed for your role.

---

# Tool 1 — Passive detector

Listens for 802.11 deauthentication and disassociation frames and reports who is
sending them. It transmits nothing. Use it to notice a deauth attack against
your own network, or to verify your own deauth scripts are behaving as intended.
Run it as root.

Put the Alfa card into monitor mode and start watching (the `--setup` flag runs
`airmon-ng check kill` / `start` for you, like the other scripts):

```
sudo python3 -m wifi_defense.detector --setup -i wlan0
```

If the interface is already in monitor mode (e.g. `wlan0mon`), skip `--setup`:

```
sudo python3 -m wifi_defense.detector -i wlan0mon
```

By default it channel-hops the 2.4GHz band so it can catch an attack on any
channel. A single radio only hears one channel at a time, so hopping *samples*
the air. If you are watching one known access point, lock onto its channel for
complete capture there:

```
sudo python3 -m wifi_defense.detector -i wlan0mon --channel 6
```

The live table is keyed by the **transmitter** (the device sending the deauth
frames) and shows, for each one: frame type (deauth vs. disassoc), the target it
is aimed at (or `broadcast`), the BSSID, the channel, the last RSSI, a running
count, a short-window rate, and the 802.11 reason code in plain text.

Useful options:

- `--band both` to also hop common 5GHz channels (`--band 5` for 5GHz only).
- `--dwell 0.3` to change seconds spent per channel while hopping.
- `--no-disassoc` to count deauth frames only.
- `--log hits.csv` (or `.json` / `.jsonl`) to record every event for later
  analysis; the file is flushed per event, so a killed process keeps its data.
- `--quiet` to stream one line per event instead of the live table (handy when
  running it headless or as a service).

---

# Tool 2 — Defense daemon

An always-on, defensive countermeasure to deauthentication attacks. It is
portable to any Linux device acting as a WiFi **client** or an **access point**,
runs as a systemd service, watches for a source flooding deauth/disassoc frames,
flags it, and takes the strongest defensive action physically available on the
device. It sends no attack frames.

## The honest limit you must understand first

**A device cannot filter deauth frames out of the air.** On an open or
pre-802.11w network, deauth/disassoc are *unauthenticated* management frames;
the radio has no way to reject a spoofed one. There is no firewall rule for RF.
So the daemon has two postures, and it always tells you which one is in force:

1. **Prevention — 802.11w / PMF (the only true block).** Where both ends support
   Protected Management Frames (and especially WPA3/SAE), a spoofed deauth is
   cryptographically ignored and the flood simply does nothing. The daemon
   detects and (optionally) enforces this. **This is also what protects your WPA
   handshake**, because with PMF on you are never forced to reconnect.

2. **Mitigation (when PMF is unavailable).** The daemon cannot block the frames,
   so it: flags the flood with full metadata and a confidence label; protects
   the handshake by holding off reassociation and locking to the known-good
   BSSID (so you do not leak a fresh handshake on every forced reconnect);
   blacklists the attacker where that is genuinely enforceable (AP: `hostapd`
   deny ACL; client: `ebtables` drop of an associated peer's data frames); and
   alerts the operator.

Two facts baked into the design: a deauth frame's source address is almost
always **spoofed to be the AP's own BSSID**, so the daemon reports attacker
identity as *low confidence* and **never blacklists the current BSSID** (doing
so would complete the attack). And a MAC blacklist cannot touch deauth frames at
all — it only governs ordinary traffic.

## Install and run

```
# create a monitor interface to watch the air
sudo airmon-ng start wlan1        # -> wlan1mon

# dry run first: logs everything it WOULD do, changes nothing
sudo python3 -m wifi_defense --role client --monitor-iface wlan1mon \
    --managed-iface wlan0 --dry-run -v

# live
sudo python3 -m wifi_defense --config /etc/deauth-defense.conf
```

See `deauth-defense.conf.example` in this folder for every setting. Note: the
monitor interface will conflict with the attack/survey tools if run at the same
time — give the defense daemon its own radio.

## Run on boot (systemd)

A unit file is provided at `systemd/deauth-defense.service` in this folder. Edit
its `ExecStart` for your install and role, then:

```
sudo cp deauth-defense.conf.example /etc/deauth-defense.conf   # and edit it
sudo cp systemd/deauth-defense.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now deauth-defense.service
sudo systemctl stop deauth-defense.service                     # to disable
```

The unit's `WorkingDirectory` is already set to this `deauth-defense` folder, so
systemd can find the `wifi_defense` package. Change the `kali` username in it if
yours is different.

---

## How the code is organized

The detection logic lives in `wifi_defense/detection.py` as a reusable,
import-safe module (no root, no I/O on import). The passive detector owns the
canonical copy; the defense daemon imports it unchanged and adds the prevention
and countermeasure layers on top. That way both tools detect attacks
identically.

Design specs for both tools are in the [`specs/`](specs/) folder.

## Tests

All radio and command I/O is mocked, so the full suite runs with no hardware and
no root. From inside this folder:

```
pip install pytest scapy
python3 -m pytest tests/ -q
```
