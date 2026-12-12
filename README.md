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

# Disabling onboard WiFi
When deauthenticating it is important to disable the onboard WiFi on the Pi (which is a broadcom chip, from what I've seen). This is to decrease the likelihood that the Pi can be targeted while conducting its deauthentication, and also to prevent the software from unintentionally selecting the wrong wlan interface on boot. 
```
sudo nano /etc/modprobe.d/blacklist-internal-wifi.conf
```
Then, while inside the file, add:
```
blacklist brcmfmac
blacklist brcmutil
```
**However, note that while these blacklists are in place, the device will be incapable of conducting digital surveillance.**

# WiMapper: mapping the Wi-Fi devices in a building

WiMapper turns a walk through a building into a map. You carry the Pi in a bag, walk once around the inside tracing the walls, and WiMapper works out the shape of the floor and where every Wi-Fi device it heard along the way is sitting on that floor, all without transmitting anything itself — it only listens.

For the full walkthrough, with pictures of the wiring and every step spelled out, see **[docs/wimapper-setup.md](docs/wimapper-setup.md)**. This section is the short version.

## Parts you need

- A Raspberry Pi with a battery pack.
- The Alfa WiFi card (already covered above), plugged into a USB port.
- A USB GPS puck, plugged into another USB port.
- A small motion sensor board (an "MPU-9250" or "MPU-9255", about $15 online), wired to the Pi with four jumper wires. Exact pins are in [docs/wimapper-setup.md](docs/wimapper-setup.md).

A few words used below: **Kismet** is the program that listens for nearby WiFi devices. **I2C** is the way the motion sensor board connects to the Pi. The **MPU-9250** is the name of that 9-axis motion sensor board.

**About the clock:** WiMapper does not set the Pi's clock from GPS. The motion sensor, GPS and Kismet all use the same Pi clock, so if the clock jumps during a walk everything shifts together and the map is still fine (it just shows up as a brief gap in the recording).

## Install it (once)

On the Pi, with it connected to the internet, paste this one block into a Terminal window and wait for it to finish:
```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi && cd Easy-Bake-Pi && bash install.sh
```
This downloads WiMapper and turns on recording for every future walk — you do not need to run it again.

## How to do a walk

1. Power on the Pi outside, where you have a clear view of the sky, and wait about two minutes so the GPS can get its bearings.
2. Walk straight toward the building's entrance, without turning or stopping.
3. Go inside and slow down to a steady, even pace.
4. Trace the inside walls all the way around, keeping the walls on your right (this is a clockwise loop; going the other way round also works, as long as you trace the walls and finish back at the start).
5. Finish back at the same door you came in through.
6. Before pulling the power, shut the Pi down properly. Paste this and wait for the lights to stop blinking:
```
sudo shutdown now
```

## Make the map

After the walk, power the Pi back on and run this in a Terminal window on the Pi itself (no files need copying first). Replace `session-NAME` with your walk's folder name; to see the names, paste `ls /var/lib/wimapper`:
```
sudo /opt/wimapper/venv/bin/wimapper-map /var/lib/wimapper/session-NAME ~/map.kmz
```
This reads that walk's recording and writes a single `map.kmz` file into your home folder on the Pi. To get it onto your computer, either copy it with a USB stick, or from your computer run `scp YOUR-PI-USERNAME@YOUR-PI-ADDRESS:map.kmz .` (the Pi's address is shown by `hostname -I` on the Pi). If it prints a short message instead of making a map, read it: it says which file it could not find.

## Viewing the map

Open the `.kmz` file in [Google Earth](https://earth.google.com/). In the **2D** view it looks like an architectural floor plan with each device marked; switching to **3D** tilts the same map into a satellite view of the building from above. Click any marked point to see that device's details (its address, name if it has one, and how it was secured).

## If something goes wrong

- **Install says it could not turn on I2C:** run `sudo raspi-config`, choose Interface Options, then I2C, then Yes, and reboot.
- **Nothing was recorded:** check the four sensor wires are firmly seated, then paste `sudo systemctl restart wimapper-capture.service`.
- **The map is in the wrong place, or twisted:** the GPS likely did not get a clear view before you walked in. Repeat the walk and wait longer outside first.
- **The map looks stretched or lopsided:** walk at a steady pace and make sure you return exactly to the door you started at.
- **No devices show up on the map:** make sure Kismet was running during the walk, and that the walk was long enough for it to hear something more than once.

See [docs/wimapper-setup.md](docs/wimapper-setup.md) for more detail and more troubleshooting.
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
