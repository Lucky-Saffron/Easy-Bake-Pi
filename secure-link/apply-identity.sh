#!/usr/bin/env bash
#
# apply-identity.sh — set the Pi's name and (optionally) its MAC address.
#
# This is the small worker script. It runs:
#   * once, from setup.sh, so you can see it work immediately, and
#   * again on every boot, started automatically by secure-link.service,
#     before the Pi joins any WiFi.
#
# It does NOT ask any questions. It simply reads the choices you already
# made in /etc/secure-link/config and puts them into effect. You normally
# never run this by hand — setup.sh is the script you use.
#
set -euo pipefail

CONFIG_FILE="/etc/secure-link/config"

# If there is no saved configuration yet, there is nothing to do.
if [ ! -f "$CONFIG_FILE" ]; then
  echo "No configuration found at $CONFIG_FILE. Run setup.sh first." >&2
  exit 0
fi

# Load the saved choices. These fill in the variables used below.
#   DEVICE_NAME          the name the Pi should answer to
#   MANAGED_INTERFACES   which radios/ports to set a MAC on (may be empty)
#   MAC_MODE             keep | random | preset
#   MAC_OUI              first 3 octets to use when MAC_MODE=preset
# shellcheck disable=SC1090
. "$CONFIG_FILE"

# ----------------------------------------------------------------------------
# 1. Set the name the Pi presents to the world.
# ----------------------------------------------------------------------------
if [ -n "${DEVICE_NAME:-}" ]; then
  # hostnamectl is the standard tool for naming a Linux machine.
  hostnamectl set-hostname "$DEVICE_NAME" 2>/dev/null || true
fi

# ----------------------------------------------------------------------------
# 2. Helpers that build a MAC address.
# ----------------------------------------------------------------------------
# A MAC address is the unique "license plate" burned into every network radio.
# Changing it is how the Pi can appear to be a different device.

# Print one random byte as two hex digits (00..ff).
rand_byte() { printf '%02x' "$(( RANDOM % 256 ))"; }

# Build a fully random, private MAC address (not tied to any real maker).
# The first byte is forced to be a "locally administered, unicast" value,
# which is the correct, well-behaved form for a made-up address.
random_mac() {
  local first
  first=$(( (RANDOM % 256 & 0xFE) | 0x02 ))
  printf '%02x:%s:%s:%s:%s:%s' \
    "$first" "$(rand_byte)" "$(rand_byte)" "$(rand_byte)" "$(rand_byte)" "$(rand_byte)"
}

# Build a MAC that starts with a chosen maker's prefix (so the Pi looks like
# that kind of device) and ends in three random bytes.
preset_mac() {
  printf '%s:%s:%s:%s' "$MAC_OUI" "$(rand_byte)" "$(rand_byte)" "$(rand_byte)"
}

# ----------------------------------------------------------------------------
# 3. Apply the chosen MAC to each managed interface.
# ----------------------------------------------------------------------------
set_mac_on() {
  local iface="$1" newmac="$2"
  # The radio must be switched off for a moment to change its address.
  ip link set dev "$iface" down 2>/dev/null || return 0
  ip link set dev "$iface" address "$newmac" 2>/dev/null || true
  ip link set dev "$iface" up 2>/dev/null || true
  echo "Interface $iface is now using MAC $newmac"
}

case "${MAC_MODE:-keep}" in
  keep)
    echo "Leaving every MAC address unchanged (as configured)."
    ;;
  random|preset)
    for iface in ${MANAGED_INTERFACES:-}; do
      if [ "$MAC_MODE" = "random" ]; then
        set_mac_on "$iface" "$(random_mac)"
      else
        set_mac_on "$iface" "$(preset_mac)"
      fi
    done
    ;;
  *)
    echo "Unknown MAC_MODE '${MAC_MODE:-}'. Leaving MAC addresses unchanged." >&2
    ;;
esac

echo "Identity applied."
