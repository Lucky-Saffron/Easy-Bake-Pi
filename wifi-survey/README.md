# WiFi Survey & Mapping

Capture the WiFi signals around you with **Kismet**, so you can map and analyze
a physical space (a "WiFi survey", also known as wardriving). This tool is
**passive** — it listens to the air and records what it hears; it transmits no
attack frames.

← Back to the [project catalog](../README.md).

## What you need

- A Raspberry Pi running **Kali Linux** (Kismet is pre-installed on a fresh Kali
  image).
- An **Alfa USB WiFi antenna** (monitor-mode capable).
- A **USB GPS puck** (optional) — add it if you want location data with your
  capture, for mapping.

## Run Kismet on boot

Kismet ships with its own service on Kali, so turning it on at boot is one
command:

```
sudo systemctl enable kismet
```

To stop it starting on boot again:

```
sudo systemctl disable kismet
```

While Kismet is enabled it **always starts on boot** and keeps capturing in the
background. Keep this in mind: a background capture uses resources and will slow
the Pi down if you try to do other work on it at the same time. It also saves
capture files to a preconfigured location (you can change that location in the
`kismet.conf` file). Delete old capture files from time to time to keep storage
tidy.

## Turn a capture into a usable file

After a capture, convert the Kismet file into a common format.

To a **pcap** (for most analysis tools):

```
kismetdb_to_pcap --in [Original Kismet file] --out [Converted File Name].pcap
```

To a **kml** (for mapping in **gpsprune**):

```
kismetdb_to_kml --in [Original Kismet file] --out [Converted File Name].kml
```

Replace the bracketed names with your own file names.

## See also: WiMapper

If you want a finished floor-plan map rather than a raw capture, the
**[wifi-mapper/](../wifi-mapper/)** tool walks you once around a building and
produces a map with every Wi-Fi device marked on it. It listens only, just like
this survey workflow.
