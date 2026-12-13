# Deauth Defense Daemon — Step-by-Step Operating Guide

This guide assumes you have **never installed software from a command line
before**. Follow it in order. Every command is written out in full — type it
exactly (or copy and paste it), then press Enter.

A line that starts with `sudo` asks the computer for administrator powers. The
first time you use `sudo` in a session it will ask for your password. When you
type the password **nothing appears on screen** — that is normal. Type it and
press Enter.

If a command fails, jump to **Section 9 — Troubleshooting** at the bottom.

---

## 0. What you need before you start

- A Raspberry Pi (4 or 5) running **Kali Linux**, the same setup this project's
  wardriving rig uses. (Any Debian/Ubuntu-based Linux also works; only the
  default username changes.)
- Internet access on the Pi (to download the software once).
- **Two WiFi interfaces is strongly recommended.** One stays connected to your
  network (the thing you are protecting); the other is put into "monitor mode"
  so it can watch the air for attacks. The Pi's built-in WiFi plus one Alfa USB
  adapter is a perfect combination. With only one radio the daemon still runs,
  but in a reduced mode that cannot watch raw frames.

Throughout this guide the username is assumed to be **`kali`**, so your home
folder is `/home/kali`. If your username is different, replace `kali` with your
own everywhere it appears.

---

## 1. Open a terminal

On the Pi's desktop, open the **Terminal** app (black icon). Everything below is
typed into that window. If your Pi is "headless" (no screen) and you connect
with SSH, you are already in a terminal.

---

## 2. Install the tools this script needs

First, update the list of available software. Copy and paste this line, then
press Enter:

```
sudo apt update
```

Now install the pieces the daemon relies on. This one command installs all of
them at once:

```
sudo apt install -y git python3 python3-scapy wpasupplicant hostapd ebtables iw aircrack-ng
```

What each piece is, in plain terms:

- **git** — downloads the project from GitHub.
- **python3** — the language the daemon is written in.
- **python3-scapy** — lets the daemon read WiFi frames out of the air.
- **wpasupplicant** — manages your WiFi *client* connection (gives us
  `wpa_cli`).
- **hostapd** — the access-point software (gives us `hostapd_cli`); only needed
  if the device is an access point.
- **ebtables** — lets us drop traffic from a specific device.
- **iw**, **aircrack-ng** — tools for inspecting WiFi and creating a
  monitor-mode interface (`airmon-ng` comes from aircrack-ng).

Most of these are already on a fresh Kali image; the command simply makes sure.

---

## 3. Download the project from GitHub

Download the project into your home folder:

```
cd /home/kali
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi.git
```

Then move into the folder you just downloaded:

```
cd /home/kali/Easy-Bake-Pi/deauth-defense
```

You are now **inside** this tool's folder (the whole project lives in
`Easy-Bake-Pi`; this defense tool lives in the `deauth-defense` folder inside
it). This matters: the daemon must be started from here (or told where here is
— the service file in Section 7 does that for you). To confirm you are in the
right place, run:

```
ls
```

You should see names including `wifi_defense`, `systemd`, `README.md`, and
`deauth-defense.conf.example`.

---

## 4. Find your WiFi interfaces

Ask the Pi what network interfaces it has:

```
iw dev
```

You will see one or more blocks, each with an `Interface` line, for example
`Interface wlan0` and `Interface wlan1`. These names matter:

- Pick the interface that is (or will be) **connected to your network** — often
  the built-in `wlan0`. This is your **managed** interface, the one you are
  protecting.
- Pick a **second** interface to watch the air — often the Alfa USB adapter,
  e.g. `wlan1`. This will become your **monitor** interface.

Write both names down. The rest of the guide uses `wlan0` (managed) and `wlan1`
(monitor) as examples — substitute your real names.

> **Tip — be sure which radio is which.** Linux does not always give the same
> radio the same name every boot, so confirm rather than assume. This one line
> prints which name is the built-in WiFi and which is your Alfa/USB adapter:
>
> ```
> for d in /sys/class/net/wl*; do n=$(basename "$d"); \
>   case "$(readlink -f "$d/device")" in *"/usb"*) echo "$n = USB adapter (Alfa)";; \
>   *) echo "$n = built-in WiFi";; esac; done
> ```
>
> Use the built-in one as **managed** and the Alfa as **monitor**. (If you also
> installed the `secure-link` tool, the command `secure-link-radios` shows the
> same thing in plainer words.)

---

## 5. Put the second interface into monitor mode

"Monitor mode" lets an interface listen to *all* nearby WiFi frames instead of
just your own connection. Turn it on for your **second** interface only:

```
sudo airmon-ng start wlan1
```

This creates a new interface, usually named **`wlan1mon`**. Confirm it exists:

```
iw dev
```

Look for `Interface wlan1mon` with `type monitor`. That is the name you will
give the daemon.

> **Important:** Do **not** run `sudo airmon-ng check kill`. That command is
> used by the *attack* scripts to free up the radio, but it also disconnects
> your network — which is exactly what we are trying to defend against. Skip it
> here.

---

## 6. First run — a safe "dry run" that changes nothing

Before letting the daemon take any action, run it in **dry-run** mode. In this
mode it watches for attacks and prints exactly what it *would* do, but it does
not change anything on your system. This is the safe way to see it working.

For a device you are protecting as a **client** (connected to a WiFi network):

```
sudo python3 -m wifi_defense --role client --monitor-iface wlan1mon --managed-iface wlan0 --dry-run -v
```

For a device that is an **access point** (serving WiFi to others):

```
sudo python3 -m wifi_defense --role ap --monitor-iface wlan1mon --ap-iface wlan0 --dry-run -v
```

The daemon starts and prints a line telling you your **protection posture** —
read it carefully. It says one of:

- `PMF ACTIVE -- deauth frames are blocked at the radio` → you are genuinely
  protected; attacks will simply fail.
- `MITIGATION ONLY -- deauth frames are not blockable` → your network does not
  support the cryptographic protection (802.11w), so the daemon can only detect
  attacks and limit the damage, not block them. (See the README for why.)

Now leave it running. If a deauthentication attack happens nearby, you will see
a line like:

```
DEAUTH FLOOD: deauth flood: 24 frames/10s from 11:22:33:44:55:66 -> 99:88:77:66:55:44; reason=...; confidence=low (directed flood; source address is spoofable)
```

To stop the dry run, press **Ctrl+C** (hold Ctrl, press C).

When you are happy it is detecting correctly, you can drop `--dry-run` to let it
actually apply countermeasures:

```
sudo python3 -m wifi_defense --role client --monitor-iface wlan1mon --managed-iface wlan0 -v
```

---

## 7. Make it run automatically, always, on every boot

This is the "always-on" part. We register the daemon as a **service** so the Pi
starts it by itself every time it powers on.

**Step 7a — create your settings file.** Copy the example and open it to edit:

```
sudo cp /home/kali/Easy-Bake-Pi/deauth-defense/deauth-defense.conf.example /etc/deauth-defense.conf
sudo nano /etc/deauth-defense.conf
```

`nano` is a simple text editor. Change the interface names to match yours
(the `monitor_iface`, `managed_iface`, and — for an access point — `ap_iface`
lines). When done, press **Ctrl+O** then Enter to save, then **Ctrl+X** to
exit.

**Step 7b — install the service file.** Open the provided service file to check
the username is right:

```
sudo nano /home/kali/Easy-Bake-Pi/deauth-defense/systemd/deauth-defense.service
```

If your username is not `kali`, change the `WorkingDirectory=/home/kali/...`
line to your folder. Save (Ctrl+O, Enter) and exit (Ctrl+X). Then copy it into
place:

```
sudo cp /home/kali/Easy-Bake-Pi/deauth-defense/systemd/deauth-defense.service /etc/systemd/system/
```

**Step 7c — turn it on.** These three commands load the service, start it now,
and tell the Pi to start it on every future boot:

```
sudo systemctl daemon-reload
sudo systemctl enable --now deauth-defense.service
```

Done. The daemon is now running and will come back automatically after a
reboot.

---

## 8. Everyday use: check it, watch it, stop it

**See whether it is running:**

```
sudo systemctl status deauth-defense.service
```

Look for the green `active (running)`.

**Watch its live output** (what it is detecting, including attack alerts).
Press Ctrl+C to stop watching — this does **not** stop the daemon, only your
view of it:

```
journalctl -u deauth-defense.service -f
```

**Stop it temporarily** (for example, if you want to use that radio for the
survey or attack scripts):

```
sudo systemctl stop deauth-defense.service
```

**Start it again:**

```
sudo systemctl start deauth-defense.service
```

**Turn off auto-start on boot** (and stop it now):

```
sudo systemctl disable --now deauth-defense.service
```

---

## 9. Troubleshooting

**"command not found" for `airmon-ng`, `wpa_cli`, etc.**
A tool did not install. Re-run the install command in Section 2.

**`iw dev` shows no `wlan1mon` after Section 5.**
Your second adapter may not support monitor mode, or it has a different name.
Run `iw dev` again and use whatever monitor-type interface name it created. If
none appears, your adapter cannot do monitor mode — the daemon will still run
for PMF protection but cannot watch the air.

**"monitor_iface is required for the active sniff loop".**
You started the daemon without telling it the monitor interface. Add
`--monitor-iface wlan1mon` (or set `monitor_iface` in the config file).

**"Permission denied" or it exits immediately.**
You must run it with `sudo` (or as the service, which already runs as root).

**It keeps flagging normal activity as an attack.**
Your environment is busy. Raise the threshold, e.g. add
`--rate-threshold 40`, or set `rate_threshold = 40` in the config file.

**It says MITIGATION ONLY and I want true blocking.**
True blocking needs 802.11w / PMF, which both your device **and** your access
point must support. Enable WPA3 or "Protected Management Frames" on your
router/AP; then the posture line should change to `PMF ACTIVE`.

**I only have one WiFi radio.**
The daemon runs in reduced mode: it still enforces/reports PMF and watches the
connection, but cannot sniff raw frames. For full detection, add a cheap second
USB WiFi adapter that supports monitor mode (the Alfa card already in the kit is
ideal).

---

## 10. Confirming it actually works (optional test)

With permission, from a **separate** device you can send a small burst of
deauth frames at a test client while the daemon runs in `--dry-run -v`. You
should see a `DEAUTH FLOOD` line appear. Never do this against networks or
devices you are not authorized to test.
