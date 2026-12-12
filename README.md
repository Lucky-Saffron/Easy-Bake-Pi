# Easy-Bake-Pi
Quick and easy setup for raspberry-pi wardriving rig.

# Hardware and Software Requirements 
The hardware consists of a raspberry pi, preferably a 4 or 5, an Alfa USB external wifi antenna, and a USB GPS puck (optional)
The software requirements are: KISMET and the AIRCRACK-NG suite of tools (specifically airmon-ng and aireplay-ng), as well as any drivers needed to support the Alfa WiFi card, and/or GPS module.
- Flashing an SD card with Kali Linux is probably the easiest way to get everything setup. A headless Kali image will reduce time-to-boot, but a head-on Kali image makes it easier to analyze the captured data afterwards. Both work fine, though.

# Setting up a service to run on boot

## For WiFi Surveys:
Kismet has a built in service (at least when running it from a fresh Kali image), so setting it to run on boot is very simple. 
``` 
sudo systemctl enable kismet
```
Disabling it is equally as simple.
``` 
sudo systemctl disable kismet
```
While Kismet is enabled via systemctl it will always start on boot. It is important to keep track of this, as Kismet will pull resources and will slow the machine down if you are attempting to perform any work on it while it is still capturing in the background. It will also save the files to a preconfigured location, but this can be changed in the kismet.conf file. Deleting the saved capture files will be necessary in order to keep the fileshare tidy. 

Once you have conducted a collection with Kismet, you will need to convert the file into a usable format with the following command:
```
kismetdb_to_pcap --in [Original Kismet file] --out [Converted File Name].pcap
```
The same can be done to convert the file to a kml, for use with **gpsprune**.
```
kismetdb_to_kml --in [Original Kismet file] --out [Converted File Name].kml
```

## For Deauthentication:
Setting our own script up to run as its own service on boot requires a few more steps than it does to set up Kismet. 

1. Take the DeauthScript.sh file and place it into the directory of your choice. Make note of the entire filepath to the file. For example, if you've placed it in the home Kali directory it will be as such: /home/kali/DeauthScript.sh
2. Ensure that the script has full permissions to read and write with the following command:
```
sudo chmod +x DeauthScript.sh
```
3. Create a .service file within the system directory.
```
sudo nano /etc/systemd/system/DeauthScript.service
```
4. Edit the .service file as you are creating it. Include the following:
```
[Unit]
Description=Deauth Script on boot
After=network.target

[Service]
Type=simple
ExecStart=[PATH/TO/SCRIPT]/DeauthScript.sh
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```
5. Lastly, reload the systemd daemon and enable the service file for the script:
```
sudo systemctl daemon-reload
```
```
sudo systemctl enable DeauthScript.service
```
**In the case you need to turn on the Pi while the script is still armed, you may TEMPORARILY disable the service with:**
```
sudo systemctl stop DeauthScript.service
```
**Do not forget to edit the Deauth Script to include the target MAC addresses recovered from digital surveillance.**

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
