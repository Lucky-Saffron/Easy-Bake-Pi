# WiMapper setup guide

WiMapper records the wireless devices it hears and how you move while walking through a building. Afterwards it turns that into a map. It only listens; it never sends anything.

## What you need

- A Raspberry Pi, powered by a battery pack.
- The Alfa WiFi card, plugged into the Pi's USB port.
- The GPS puck, plugged into another USB port.
- A 9-axis motion sensor board (e.g. MPU-9250 or MPU-9255, about $15). Search online for "MPU-9250 breakout board"; any with pins labelled VCC, SDA, SCL and GND will do. It needs four wires from the board to the Pi:

| Sensor board pin | Pi pin (counting on the Pi's 40-pin strip) |
|---|---|
| VCC (power) | Pin 1 (3.3 volts) |
| SDA (data) | Pin 3 |
| SCL (clock) | Pin 5 |
| GND (ground) | Pin 6 |

Keep the sensor flat and fixed inside your bag or case, always the same way up.

## Set it up

Do this once, with the Pi connected to the internet. Open the Terminal on the Pi (press Ctrl+Alt+T, or click the black ">_" icon at the top of the screen) and paste each block, pressing Enter.

Download WiMapper.
```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi
```

Go into the WiMapper folder.
```
cd Easy-Bake-Pi
```

Install everything and turn it on. This can take a few minutes.
```
bash install.sh
```

From now on the Pi records your motion and GPS position whenever it is powered on. Each walk is saved in its own folder under `/var/lib/wimapper`. Wi-Fi listening is done by Kismet, which runs as its own separate service (set it up following the Kismet instructions); WiMapper notes in each walk's `metadata.json` when the walk started and ended, and where Kismet's `.kismet` file is expected, so the walk and the Wi-Fi recording can be matched up later.

## Do a walk

1. Power on the Pi outside, a short distance from the building, where you can see open sky. Wait about two minutes for the GPS to settle.
2. Walk toward the entrance in a straight line, without stopping or turning.
3. Go inside and walk slowly and steadily.
4. Walk around the room or floor along the walls, keeping the walls on your right (this goes clockwise).
5. Finish back at the door you came in through.
6. Shut the Pi down properly before pulling the power. Paste this and wait for the lights to stop blinking:
```
sudo shutdown now
```
This tells the Pi to close its files safely.

## Make the map

Back on a computer with WiMapper installed, run this with your walk's folder name and the file you want to create.
```
wimapper-map /var/lib/wimapper/session-NAME map.kmz
```
This creates a map file you can open in Google Earth.

## If something goes wrong

- **Install says it could not turn on I2C:** run `sudo raspi-config`, choose Interface Options, then I2C, then Yes, and reboot.
- **Nothing is recorded:** check that the four sensor wires are firm, then paste `sudo systemctl restart wimapper-capture.service`. This restarts the recorder.
- **To see if it is running:** paste `systemctl status wimapper-capture.service`. This shows whether the recorder is on.
- **Install says it cannot reach the internet:** connect the Pi to the internet and run `bash install.sh` again. It is safe to repeat.
- **The map is in the wrong place or twisted:** the GPS probably did not get a clear view at the start. Repeat the walk and wait longer outside first.
- **The map looks stretched:** walk slower and return exactly to the door.
