#!/usr/bin/env bash
# WiMapper one-step installer for the Raspberry Pi. Safe to run more than once.
set -euo pipefail

# Stop early with a clear message if this is not a Linux machine.
if [ "$(uname -s)" != "Linux" ]; then
  echo "This installer only works on the Raspberry Pi (Linux)." >&2
  exit 1
fi

# Find the folder this script lives in (the WiMapper download).
SRC="$(cd "$(dirname "$0")" && pwd)"
APP=/opt/wimapper

# Refresh the package lists first so an out-of-date Pi image can still find everything.
sudo apt-get update

# Install the system tools needed to build a Python environment.
sudo apt-get install -y python3-venv python3-pip i2c-tools gpsd

# Create a private Python environment (the Pi blocks installing into system Python).
sudo python3 -m venv "$APP/venv"

# Install WiMapper and its Pi parts into that private environment.
sudo "$APP/venv/bin/pip" install "$SRC[pi]"

# Turn on the motion-sensor connection (I2C) so the Pi can talk to the sensor.
sudo raspi-config nonint do_i2c 0 || echo "Could not enable I2C automatically; see the setup guide."

# Make sure the GPS service (gpsd) is on; WiMapper reads the GPS puck through it.
sudo systemctl enable --now gpsd.socket || echo "Could not start gpsd; see the setup guide."

# Make the folder where walks are saved.
sudo mkdir -p /var/lib/wimapper

# Install the capture service file.
sudo cp "$SRC/systemd/wimapper-capture.service" /etc/systemd/system/wimapper-capture.service

# Tell the system about the new service.
sudo systemctl daemon-reload

# Start the capture service now and every time the Pi powers on.
sudo systemctl enable --now wimapper-capture.service

echo "Done. WiMapper will record automatically whenever the Pi is on."
