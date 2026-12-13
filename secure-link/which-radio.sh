#!/usr/bin/env bash
#
# which-radio.sh — show, in plain words, which WiFi radio is which.
#
# A Raspberry Pi field rig usually has two WiFi radios:
#   * the Pi's BUILT-IN WiFi, and
#   * one or more USB adapters you plugged in (such as an Alfa card).
#
# Linux gives these radios short names like "wlan0" and "wlan1", but it does
# NOT always use the same name for the same radio every time the Pi starts.
# That makes it easy to point a tool at the wrong radio by accident.
#
# This little command removes the guesswork. It looks at each WiFi radio and
# tells you, in plain language, whether it is the built-in one or a USB adapter,
# what name it has right now, and its hardware address. Run it any time you are
# about to tell a tool which radio to use.
#
# How to run it:
#   secure-link-radios            (if secure-link's setup installed this command)
#   sudo bash which-radio.sh      (from inside the secure-link folder)
#
# It only reads information; it changes nothing. You can run it as often as you
# like. (Running it with "sudo" lets it also show each radio's permanent,
# factory address; without sudo it still shows everything else.)

set -euo pipefail

echo
echo "WiFi radios on this Pi"
echo "======================"
echo

# Find every WiFi radio. Their folders in the system all start with "wl".
found=0
for path in /sys/class/net/wl*; do
  # If there are no WiFi radios at all, the loop variable stays literal; skip it.
  [ -e "$path" ] || continue
  found=1

  name="$(basename "$path")"

  # Work out where this radio physically connects. A USB adapter's path
  # contains "/usb"; the built-in radio's does not.
  devpath="$(readlink -f "$path/device" 2>/dev/null || true)"
  case "$devpath" in
    *"/usb"*) kind="USB adapter (for example an Alfa card)" ;;
    *)        kind="the Pi's built-in WiFi" ;;
  esac

  # The address the radio is using right now (may be a privacy-disguised one).
  current="$(cat "$path/address" 2>/dev/null || echo "unknown")"

  # The permanent, factory address (needs ethtool and usually root to read).
  permanent=""
  if command -v ethtool >/dev/null 2>&1; then
    permanent="$(ethtool -P "$name" 2>/dev/null | awk '{print $NF}')"
  fi

  echo "  $name  ->  $kind"
  echo "        address now       : $current"
  if [ -n "$permanent" ] && [ "$permanent" != "00:00:00:00:00:00" ]; then
    echo "        permanent address : $permanent"
  fi
  echo
done

if [ "$found" -eq 0 ]; then
  echo "  No WiFi radios were found."
  echo "  If you expected an Alfa card, make sure it is plugged in firmly."
  echo
  exit 0
fi

echo "Tip: when a tool asks which interface to use, give it the name"
echo "     (like wlan0 or wlan1) shown above for the radio you mean."
echo
