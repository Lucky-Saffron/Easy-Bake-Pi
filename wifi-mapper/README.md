# WiMapper: map the Wi-Fi devices in a building

WiMapper turns a walk through a building into a map. You carry the Pi in a bag,
walk once around the inside tracing the walls, and WiMapper works out the shape
of the floor and where every Wi-Fi device it heard along the way is sitting on
that floor — all without transmitting anything itself. It only listens, so this
tool is **passive**.

← Back to the [project catalog](../README.md).

For the full walkthrough, with pictures of the wiring and every step spelled
out, see **[docs/wimapper-setup.md](docs/wimapper-setup.md)**. This page is the
short version.

## What you need

- A Raspberry Pi with a battery pack.
- An **Alfa USB WiFi antenna**, plugged into a USB port.
- A **USB GPS puck**, plugged into another USB port.
- A small **motion sensor board** (an "MPU-9250" or "MPU-9255", about $15
  online), wired to the Pi with four jumper wires. The exact pins are in
  [docs/wimapper-setup.md](docs/wimapper-setup.md).

A few words used below: **Kismet** is the program that listens for nearby WiFi
devices. **I2C** is the way the motion sensor board connects to the Pi. The
**MPU-9250** is the name of that 9-axis motion sensor board.

**About the clock:** WiMapper does not set the Pi's clock from GPS. The motion
sensor, GPS and Kismet all use the same Pi clock, so if the clock jumps during a
walk everything shifts together and the map is still fine (it just shows up as a
brief gap in the recording).

## Install it (once)

On the Pi, with it connected to the internet, paste this one block into a
Terminal window and wait for it to finish:
```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi && cd Easy-Bake-Pi/wifi-mapper && bash install.sh
```
This downloads WiMapper and turns on recording for every future walk — you do
not need to run it again.

## How to do a walk

1. Power on the Pi outside, where you have a clear view of the sky, and wait
   about two minutes so the GPS can get its bearings.
2. Walk straight toward the building's entrance, without turning or stopping.
3. Go inside and slow down to a steady, even pace.
4. Trace the inside walls all the way around, keeping the walls on your right
   (this is a clockwise loop; going the other way round also works, as long as
   you trace the walls and finish back at the start).
5. Finish back at the same door you came in through.
6. Before pulling the power, shut the Pi down properly. Paste this and wait for
   the lights to stop blinking:
```
sudo shutdown now
```

## Make the map

After the walk, power the Pi back on and run this in a Terminal window on the Pi
itself (no files need copying first). Replace `session-NAME` with your walk's
folder name; to see the names, paste `ls /var/lib/wimapper`:
```
sudo /opt/wimapper/venv/bin/wimapper-map /var/lib/wimapper/session-NAME ~/map.kmz
```
This reads that walk's recording and writes a single `map.kmz` file into your
home folder on the Pi. To get it onto your computer, either copy it with a USB
stick, or from your computer run
`scp YOUR-PI-USERNAME@YOUR-PI-ADDRESS:map.kmz .` (the Pi's address is shown by
`hostname -I` on the Pi). If it prints a short message instead of making a map,
read it: it says which file it could not find.

## Viewing the map

Open the `.kmz` file in [Google Earth](https://earth.google.com/). In the **2D**
view it looks like an architectural floor plan with each device marked;
switching to **3D** tilts the same map into a satellite view of the building
from above. Click any marked point to see that device's details (its address,
name if it has one, and how it was secured).

## If something goes wrong

- **Install says it could not turn on I2C:** run `sudo raspi-config`, choose
  Interface Options, then I2C, then Yes, and reboot.
- **Nothing was recorded:** check the four sensor wires are firmly seated, then
  paste `sudo systemctl restart wimapper-capture.service`.
- **The map is in the wrong place, or twisted:** the GPS likely did not get a
  clear view before you walked in. Repeat the walk and wait longer outside
  first.
- **The map looks stretched or lopsided:** walk at a steady pace and make sure
  you return exactly to the door you started at.
- **No devices show up on the map:** make sure Kismet was running during the
  walk, and that the walk was long enough for it to hear something more than
  once.

See [docs/wimapper-setup.md](docs/wimapper-setup.md) for more detail and more
troubleshooting.
