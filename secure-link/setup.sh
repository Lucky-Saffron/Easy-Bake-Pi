#!/usr/bin/env bash
#
# setup.sh — Easy-Bake-Pi "secure-link" one-time setup.
#
# Run this ONCE on a fresh Raspberry Pi. It asks you a few simple questions,
# then gets the Pi ready to accept a secure, private connection from your
# phone (using Termux on Android or Terminus on iOS). It can also make the Pi
# host its own WiFi hotspot (so you can connect out in the field, where there
# is no WiFi to join), change the name and the MAC "license plate" the Pi shows
# to the world, and turn on a set of privacy protections so the Pi keeps a
# quiet footprint.
#
# Everything it sets up comes back automatically every time the Pi powers on,
# so you only run this script the first time.
#
# Safe to run more than once — running it again just lets you change answers.
#
set -euo pipefail

# ----------------------------------------------------------------------------
# Basic checks before we start.
# ----------------------------------------------------------------------------

# This only makes sense on the Raspberry Pi (Linux).
if [ "$(uname -s)" != "Linux" ]; then
  echo "This setup only works on the Raspberry Pi (Linux)." >&2
  exit 1
fi

# We need administrator ("root") powers to change system settings. If the
# script was not started with sudo, restart it with sudo automatically.
if [ "$(id -u)" -ne 0 ]; then
  echo "Asking for administrator access (you may be prompted for your password)..."
  exec sudo -E bash "$0" "$@"
fi

# Work out the normal (non-root) account, so we can set up that user's phone
# login and tmux session. $SUDO_USER is the person who typed "sudo".
TARGET_USER="${SUDO_USER:-${USER:-root}}"
TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[ -n "$TARGET_HOME" ] || TARGET_HOME="/root"

# The folder this download lives in, and where we copy the boot worker to.
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="/opt/secure-link"
CONFIG_DIR="/etc/secure-link"
CONFIG_FILE="$CONFIG_DIR/config"

echo
echo "======================================================================"
echo " Easy-Bake-Pi  ·  Secure Link setup"
echo "======================================================================"
echo "This will prepare the Pi for a private phone connection and let you"
echo "choose how the Pi appears on the network. It takes a few minutes."
echo

# ----------------------------------------------------------------------------
# A tiny helper for yes/no questions. Default answer shown in CAPITALS.
# ----------------------------------------------------------------------------
ask_yes_no() {
  local prompt="$1" default="$2" reply
  read -r -p "$prompt " reply || reply=""
  reply="${reply:-$default}"
  case "$reply" in
    [Yy]*) return 0 ;;
    *)     return 1 ;;
  esac
}

# ----------------------------------------------------------------------------
# Step 1 of 6 — Install the small set of tools we rely on.
# ----------------------------------------------------------------------------
echo "[1/8] Installing the tools secure-link needs..."
echo "      (openssh-server = the phone login; tmux = keeps your session alive;"
echo "       ufw = a simple firewall; fail2ban = blocks password guessers)"
apt-get update
apt-get install -y openssh-server tmux ufw fail2ban
echo "      Done."
echo

# ----------------------------------------------------------------------------
# Step 2 of 8 — Choose the name the Pi presents.
# ----------------------------------------------------------------------------
echo "[2/8] What should the Pi appear as?"
echo "      This is the name it answers to. A plain, unremarkable name draws"
echo "      the least attention (for example: study-lamp, printer-2, kitchen)."
CURRENT_NAME="$(hostname)"
read -r -p "      Enter a name [keep '$CURRENT_NAME']: " DEVICE_NAME || DEVICE_NAME=""
DEVICE_NAME="${DEVICE_NAME:-$CURRENT_NAME}"
# Keep only safe characters so the name is always valid.
DEVICE_NAME="$(echo "$DEVICE_NAME" | tr -cd 'A-Za-z0-9-' )"
[ -n "$DEVICE_NAME" ] || DEVICE_NAME="$CURRENT_NAME"
echo "      The Pi will appear as: $DEVICE_NAME"
echo

# ----------------------------------------------------------------------------
# Step 3 of 8 — Choose the MAC "license plate".
# ----------------------------------------------------------------------------
echo "[3/8] How should the Pi's network address (its MAC) appear?"
echo "      A MAC address is the unique license plate on every WiFi radio."
echo "      Changing it means the Pi does not show its real factory address,"
echo "      and can even look like a common household gadget."
echo
echo "      Which network radio should this apply to?"
# List the real network interfaces (skip the internal 'lo' loopback).
mapfile -t IFACES < <(ls /sys/class/net | grep -v '^lo$')
if [ "${#IFACES[@]}" -eq 0 ]; then
  echo "      No network interfaces found; skipping MAC changes."
  MANAGED_INTERFACES=""
  MAC_MODE="keep"
  MAC_OUI=""
else
  for i in "${!IFACES[@]}"; do
    printf "        %d) %s\n" "$((i+1))" "${IFACES[$i]}"
  done
  read -r -p "      Pick a number [1]: " ifnum || ifnum=""
  ifnum="${ifnum:-1}"
  MANAGED_INTERFACES="${IFACES[$((ifnum-1))]:-${IFACES[0]}}"
  echo "      Chosen radio: $MANAGED_INTERFACES"
  echo
  echo "      Now pick how its address should look:"
  echo "        1) Keep the real address (no change)"
  echo "        2) Random address, fresh every boot (recommended for privacy)"
  echo "        3) Look like an Apple phone/tablet"
  echo "        4) Look like a Samsung phone"
  echo "        5) Look like a home printer (HP)"
  echo "        6) Look like a smart-home / IoT gadget (Amazon)"
  echo "        7) Look like a laptop/PC network card (Intel)"
  echo "        8) Look like a Bluetooth headphone/speaker (Bose)"
  read -r -p "      Pick a number [2]: " macnum || macnum=""
  macnum="${macnum:-2}"
  MAC_OUI=""
  case "$macnum" in
    1) MAC_MODE="keep" ;;
    2) MAC_MODE="random" ;;
    3) MAC_MODE="preset"; MAC_OUI="a4:83:e7" ;;  # Apple
    4) MAC_MODE="preset"; MAC_OUI="5c:0a:5b" ;;  # Samsung
    5) MAC_MODE="preset"; MAC_OUI="3c:d9:2b" ;;  # Hewlett Packard
    6) MAC_MODE="preset"; MAC_OUI="44:65:0d" ;;  # Amazon Technologies
    7) MAC_MODE="preset"; MAC_OUI="a4:c3:f0" ;;  # Intel
    8) MAC_MODE="preset"; MAC_OUI="04:52:c7" ;;  # Bose
    *) MAC_MODE="random" ;;
  esac
  echo "      MAC choice saved (mode: $MAC_MODE)."
fi
echo

# Save every choice so the boot service can re-apply it each time.
mkdir -p "$CONFIG_DIR"
cat > "$CONFIG_FILE" <<EOF
# secure-link saved choices. Written by setup.sh. Safe to edit by hand.
DEVICE_NAME="$DEVICE_NAME"
MANAGED_INTERFACES="$MANAGED_INTERFACES"
MAC_MODE="$MAC_MODE"
MAC_OUI="$MAC_OUI"
EOF
chmod 644 "$CONFIG_FILE"

# ----------------------------------------------------------------------------
# Step 4 of 8 — Set up the secure phone login (SSH).
# ----------------------------------------------------------------------------
echo "[4/8] Setting up the secure phone login..."

# Decide which port the login listens on. 22 is standard; a different number
# is a little quieter because automated scanners look at 22 first.
read -r -p "      Login port number [22]: " SSH_PORT || SSH_PORT=""
SSH_PORT="${SSH_PORT:-22}"
# Keep only digits so the port is always valid.
SSH_PORT="$(echo "$SSH_PORT" | tr -cd '0-9')"
[ -n "$SSH_PORT" ] || SSH_PORT=22

# Check whether this account already has an SSH key installed. Key logins are
# far safer than passwords, but we must never lock you out, so we only turn
# off password logins when a key is actually present.
AUTH_KEYS="$TARGET_HOME/.ssh/authorized_keys"
PASSWORD_AUTH="yes"
if [ -s "$AUTH_KEYS" ]; then
  echo "      Found an SSH key for '$TARGET_USER'."
  if ask_yes_no "      Turn OFF password logins and require that key? [Y/n]:" "Y"; then
    PASSWORD_AUTH="no"
  fi
else
  echo "      No SSH key is installed for '$TARGET_USER' yet, so password login"
  echo "      will stay ON (otherwise you could not get in). You can add a key"
  echo "      later and re-run this script to switch to key-only."
fi

# Write our own small, clearly-labelled settings file. Using a drop-in file
# leaves the Pi's original SSH config untouched and easy to restore.
install -d -m 755 /etc/ssh/sshd_config.d
cat > /etc/ssh/sshd_config.d/secure-link.conf <<EOF
# Settings added by Easy-Bake-Pi secure-link. Delete this file to undo them.
Port $SSH_PORT
PasswordAuthentication $PASSWORD_AUTH
PermitRootLogin no
EOF

systemctl enable --now ssh 2>/dev/null || systemctl enable --now sshd 2>/dev/null || true
systemctl restart ssh 2>/dev/null || systemctl restart sshd 2>/dev/null || true
echo "      Phone login is ready on port $SSH_PORT (password login: $PASSWORD_AUTH)."
echo

# ----------------------------------------------------------------------------
# Step 5 of 8 — Firewall, guard against guessers, and a lasting session.
# ----------------------------------------------------------------------------
echo "[5/8] Locking things down..."

# Firewall: block everything coming in except the phone login.
ufw --force reset >/dev/null 2>&1 || true
ufw default deny incoming >/dev/null 2>&1 || true
ufw default allow outgoing >/dev/null 2>&1 || true
ufw allow "$SSH_PORT"/tcp >/dev/null 2>&1 || true
ufw --force enable >/dev/null 2>&1 || true
echo "      Firewall on: only the phone login ($SSH_PORT) is allowed in."

# fail2ban watches for repeated bad passwords and blocks that source.
systemctl enable --now fail2ban >/dev/null 2>&1 || true
echo "      Password-guessing protection on."

# A lasting tmux session: if your phone's signal drops, your work keeps
# running and you simply reconnect to find it exactly where you left off.
PROFILE="$TARGET_HOME/.bashrc"
MARK="# >>> Easy-Bake-Pi secure-link tmux >>>"
if [ -f "$PROFILE" ] && ! grep -qF "$MARK" "$PROFILE"; then
  cat >> "$PROFILE" <<'EOF'

# >>> Easy-Bake-Pi secure-link tmux >>>
# When you log in from your phone, drop straight into a session named "link"
# that survives dropped connections. Reconnect and your work is still there.
if [ -n "$SSH_CONNECTION" ] && [ -z "$TMUX" ] && command -v tmux >/dev/null; then
  tmux attach -t link 2>/dev/null || tmux new -s link
fi
# <<< Easy-Bake-Pi secure-link tmux <<<
EOF
  echo "      Your phone will reconnect to a session that survives dropouts."
fi
echo

# ----------------------------------------------------------------------------
# Step 6 of 8 — Optional: the Pi hosts its own WiFi hotspot.
# ----------------------------------------------------------------------------
# This lets you connect to the Pi out in the field, where there is no WiFi to
# join and no screen or keyboard on the Pi. With the hotspot on, the Pi makes
# its own private WiFi network at boot. You join it from your phone, then log
# in exactly as you would at home. You choose the network name, a password,
# and whether the name is VISIBLE in your phone's WiFi list or HIDDEN.
#
# We build the hotspot with NetworkManager (the network manager that both Kali
# and current Raspberry Pi OS already use). NetworkManager brings the hotspot
# back automatically on every boot and hands your phone an address to use, so
# there is no extra service to install or maintain.
echo "[6/8] Optional: the Pi's own WiFi hotspot (for connecting in the field)."
echo "      With this ON, the Pi makes its OWN private WiFi network when it"
echo "      powers on. Out in the field you simply turn the Pi on, join its"
echo "      hotspot from your phone, and log in — no router, screen, or"
echo "      keyboard needed. You pick the network name and password, and"
echo "      whether the name shows in the WiFi list (visible) or not (hidden)."
echo
echo "      The hotspot uses the Pi's BUILT-IN WiFi. Any Alfa or other USB WiFi"
echo "      adapter is left completely free for the scanning and monitoring"
echo "      tools, so the hotspot can never take the radio those tools need."
echo
echo "      Note: while the hotspot is on, the built-in radio is busy HOSTING"
echo "      the network, so the Pi will not also join another WiFi on that same"
echo "      radio at the same time. That is exactly what you want in the field."
echo "      At home you can still reach it over this hotspot, or turn the hotspot"
echo "      off to let the Pi join your normal WiFi again (see the README)."
echo
HOTSPOT_ENABLED="no"
HOTSPOT_SSID=""
HOTSPOT_HIDDEN="no"
HOTSPOT_INTERFACE=""
HOTSPOT_RADIO_MAC=""
if ask_yes_no "      Set up the Pi's WiFi hotspot now? [y/N]:" "N"; then
  # The hotspot relies on NetworkManager. If it is not running (some older
  # setups use a different network system), we skip rather than risk breaking
  # the Pi's networking.
  if ! command -v nmcli >/dev/null 2>&1 || ! systemctl is-active --quiet NetworkManager; then
    echo
    echo "      NetworkManager is not running on this Pi, so the hotspot cannot"
    echo "      be set up this way. (Kali and current Raspberry Pi OS use it.)"
    echo "      Skipping the hotspot. Everything else will still be set up."
    echo
  else
    # dnsmasq-base lets NetworkManager hand your phone an address on the
    # hotspot. ethtool lets us read a radio's permanent (factory) address.
    # Both are tiny and install in a second.
    apt-get install -y dnsmasq-base ethtool >/dev/null 2>&1 || true

    echo
    echo "      Finding the Pi's built-in WiFi to host the hotspot..."
    # Sort every WiFi radio into "built-in" (wired onto the Pi) and "USB" (a
    # plug-in adapter such as an Alfa card). We tell them apart by WHERE the
    # radio sits on the Pi: a USB adapter's device path contains "/usb". This is
    # reliable even when Linux renames the radios (wlan0, wlan1, ...) differently
    # from one boot to the next — which is the whole problem we are avoiding, so
    # the hotspot never grabs the card the scanning tools need.
    BUILTIN_WIFIS=(); USB_WIFIS=()
    for dev in $(ls /sys/class/net 2>/dev/null | grep -E '^wl' || true); do
      devpath="$(readlink -f "/sys/class/net/$dev/device" 2>/dev/null || true)"
      case "$devpath" in
        *"/usb"*) USB_WIFIS+=("$dev") ;;
        *)        BUILTIN_WIFIS+=("$dev") ;;
      esac
    done

    HOTSPOT_INTERFACE=""
    if [ "${#BUILTIN_WIFIS[@]}" -ge 1 ]; then
      HOTSPOT_INTERFACE="${BUILTIN_WIFIS[0]}"
      echo "      Using the Pi's built-in WiFi: $HOTSPOT_INTERFACE"
      if [ "${#USB_WIFIS[@]}" -ge 1 ]; then
        echo "      Leaving your USB WiFi adapter(s) free for scanning: ${USB_WIFIS[*]}"
      fi
    elif [ "${#USB_WIFIS[@]}" -ge 1 ]; then
      echo "      No built-in WiFi was found — only a USB adapter (${USB_WIFIS[*]})."
      echo "      Warning: hosting the hotspot on a USB adapter can clash with the"
      echo "      scanning and monitoring tools, which also use the USB adapter."
      if ask_yes_no "      Use ${USB_WIFIS[0]} for the hotspot anyway? [y/N]:" "N"; then
        HOTSPOT_INTERFACE="${USB_WIFIS[0]}"
      fi
    else
      echo "      No WiFi radio was found, so the hotspot cannot be set up."
    fi
    echo

    if [ -z "$HOTSPOT_INTERFACE" ]; then
      echo "      Skipping the hotspot. Everything else will still be set up."
      echo
    else
      # The network name (SSID). Any text is allowed; a plain name draws less
      # attention. If hidden, the name is not shown but you still type it on the
      # phone to connect, so pick something you will remember.
      read -r -p "      Network name for the hotspot [field-link]: " HOTSPOT_SSID || HOTSPOT_SSID=""
      HOTSPOT_SSID="${HOTSPOT_SSID:-field-link}"

      # Hidden or visible.
      if ask_yes_no "      HIDE the network name from the WiFi list? [y/N]:" "N"; then
        HOTSPOT_HIDDEN="yes"
        echo "      The hotspot name will be HIDDEN. On your phone you add the"
        echo "      network by hand and type the exact name '$HOTSPOT_SSID'."
      else
        HOTSPOT_HIDDEN="no"
        echo "      The hotspot name '$HOTSPOT_SSID' will be VISIBLE in the WiFi list."
      fi
      echo

      # A password protects the hotspot so only you can join. WiFi passwords
      # must be at least 8 characters. Blank = we make a strong one and show it.
      HOTSPOT_PASS=""
      while :; do
        read -r -p "      Hotspot password (8+ characters, blank = make one for me): " HOTSPOT_PASS || HOTSPOT_PASS=""
        if [ -z "$HOTSPOT_PASS" ]; then
          HOTSPOT_PASS="$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 12)"
          echo "      No password typed, so we made one for you: $HOTSPOT_PASS"
          echo "      Write it down — you need it to join the hotspot."
          break
        elif [ "${#HOTSPOT_PASS}" -lt 8 ]; then
          echo "      That is too short. A WiFi password needs at least 8 characters."
        else
          break
        fi
      done
      echo

      # Read the radio's PERMANENT (factory) address. We pin the hotspot to this
      # exact radio, so it always lands on the chosen built-in WiFi and never on
      # the Alfa, no matter how Linux numbers the radios at boot. ethtool reports
      # the permanent address even when the live address has been changed for
      # privacy by the MAC step above.
      HOTSPOT_RADIO_MAC="$(ethtool -P "$HOTSPOT_INTERFACE" 2>/dev/null | awk '{print $NF}')"
      case "$HOTSPOT_RADIO_MAC" in
        ""|*00:00:00:00:00:00)
          # ethtool could not give a usable permanent address; fall back to the
          # radio's current address.
          HOTSPOT_RADIO_MAC="$(cat "/sys/class/net/$HOTSPOT_INTERFACE/address" 2>/dev/null || true)"
          ;;
      esac

      # Build the hotspot as a saved NetworkManager connection. "autoconnect yes"
      # is what brings it back on every boot. "ipv4.method shared" makes the Pi
      # hand your phone an address automatically. "mode ap" means the Pi HOSTS
      # the network. "hidden" controls whether the name is broadcast.
      HS_CON="secure-link-hotspot"
      HS_HIDDEN_FLAG="no"; [ "$HOTSPOT_HIDDEN" = "yes" ] && HS_HIDDEN_FLAG="yes"
      nmcli connection delete "$HS_CON" >/dev/null 2>&1 || true
      if [ -n "$HOTSPOT_RADIO_MAC" ]; then
        # "ifname *" = not tied to a radio NAME (wlan0/wlan1); the mac-address
        # below ties it to the exact physical radio instead.
        nmcli connection add type wifi ifname '*' con-name "$HS_CON" \
          autoconnect yes ssid "$HOTSPOT_SSID" >/dev/null 2>&1 || true
        nmcli connection modify "$HS_CON" \
          802-11-wireless.mac-address "$HOTSPOT_RADIO_MAC" >/dev/null 2>&1 || true
      else
        # No address to pin to; fall back to pinning by the radio's name.
        nmcli connection add type wifi ifname "$HOTSPOT_INTERFACE" con-name "$HS_CON" \
          autoconnect yes ssid "$HOTSPOT_SSID" >/dev/null 2>&1 || true
      fi
      nmcli connection modify "$HS_CON" \
        802-11-wireless.mode ap \
        802-11-wireless.band bg \
        802-11-wireless.hidden "$HS_HIDDEN_FLAG" \
        802-11-wireless.cloned-mac-address preserve \
        ipv4.method shared \
        wifi-sec.key-mgmt wpa-psk \
        wifi-sec.psk "$HOTSPOT_PASS" >/dev/null 2>&1 || true

      # Let traffic from the hotspot in (so your phone can get an address and log
      # in). The firewall still only allows the login itself; this just lets the
      # phone reach it over the Pi's own network.
      ufw allow in on "$HOTSPOT_INTERFACE" >/dev/null 2>&1 || true

      # Turn the hotspot on now so you can see it work without rebooting.
      nmcli connection up "$HS_CON" >/dev/null 2>&1 || true

      # Find the address the Pi gave itself on the hotspot (your phone logs in to
      # this). NetworkManager's shared mode normally uses 10.42.0.1.
      sleep 2
      HOTSPOT_IP="$(ip -4 addr show "$HOTSPOT_INTERFACE" 2>/dev/null \
        | awk '/inet /{print $2}' | cut -d/ -f1 | head -n1)"
      [ -n "$HOTSPOT_IP" ] || HOTSPOT_IP="10.42.0.1"

      HOTSPOT_ENABLED="yes"
      echo "      Hotspot is ready:"
      echo "        Network name : $HOTSPOT_SSID  ($([ "$HOTSPOT_HIDDEN" = yes ] && echo HIDDEN || echo visible))"
      echo "        Password     : $HOTSPOT_PASS"
      echo "        Radio        : $HOTSPOT_INTERFACE  (pinned, so it stays on this one radio)"
      echo "        Pi's address : $HOTSPOT_IP   (log in to this once you have joined)"
    fi
  fi
else
  echo "      Skipped. You can run this script again any time to add the hotspot."
fi
echo

# Save the hotspot choices to the record file too, so running setup again shows
# them and so the config stays a complete picture of your setup.
cat >> "$CONFIG_FILE" <<EOF
# --- WiFi hotspot (the Pi's own network, for field use) ---
# Managed as a NetworkManager connection named "secure-link-hotspot".
# HOTSPOT_ENABLED : yes if the Pi hosts a hotspot, no otherwise
# HOTSPOT_SSID    : the network name
# HOTSPOT_HIDDEN  : yes = name is not broadcast, no = name shows in WiFi list
# HOTSPOT_INTERFACE : which WiFi radio hosted it at setup time (name only)
# HOTSPOT_RADIO_MAC : the radio's permanent address; the hotspot is pinned to
#                     THIS exact radio, so it never moves onto the Alfa card
# (The password is stored securely by NetworkManager, not in this file.)
HOTSPOT_ENABLED="$HOTSPOT_ENABLED"
HOTSPOT_SSID="$HOTSPOT_SSID"
HOTSPOT_HIDDEN="$HOTSPOT_HIDDEN"
HOTSPOT_INTERFACE="$HOTSPOT_INTERFACE"
HOTSPOT_RADIO_MAC="$HOTSPOT_RADIO_MAC"
EOF

# ----------------------------------------------------------------------------
# Step 7 of 8 — Optional private VPN tunnel (WireGuard).
# ----------------------------------------------------------------------------
echo "[7/8] Optional: a private VPN tunnel (WireGuard)."
echo "      A VPN gives your phone one locked, encrypted tunnel to the Pi, even"
echo "      over public WiFi or from across the internet. You set it up once by"
echo "      scanning a QR code with the free 'WireGuard' phone app."
echo
if ask_yes_no "      Set up the WireGuard VPN now? [y/N]:" "N"; then
  apt-get install -y wireguard qrencode
  WG_DIR="/etc/wireguard"
  install -d -m 700 "$WG_DIR"

  # The VPN uses a UDP port. 51820 is the WireGuard default.
  read -r -p "      VPN port number [51820]: " WG_PORT || WG_PORT=""
  WG_PORT="$(echo "${WG_PORT:-51820}" | tr -cd '0-9')"
  [ -n "$WG_PORT" ] || WG_PORT=51820

  # The address the phone dials to find the Pi. On your own WiFi this is the
  # Pi's local address (filled in for you). To connect from OUTSIDE your home,
  # type your home's public address or a dynamic-DNS name instead, and set up
  # port forwarding on your router — the README explains both in plain steps.
  DEFAULT_EP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  read -r -p "      Address the phone will connect to [${DEFAULT_EP:-your-pi-address}]: " WG_ENDPOINT || WG_ENDPOINT=""
  WG_ENDPOINT="${WG_ENDPOINT:-${DEFAULT_EP:-CHANGE-ME}}"

  # Create the secret keys: one pair for the Pi, one pair for the phone.
  umask 077
  SERVER_PRIV="$(wg genkey)"; SERVER_PUB="$(printf '%s' "$SERVER_PRIV" | wg pubkey)"
  CLIENT_PRIV="$(wg genkey)"; CLIENT_PUB="$(printf '%s' "$CLIENT_PRIV" | wg pubkey)"

  # The Pi's side of the tunnel. Inside the tunnel the Pi is 10.9.0.1 and the
  # phone is 10.9.0.2 — private addresses used only within the VPN.
  cat > "$WG_DIR/wg0.conf" <<EOF
[Interface]
Address = 10.9.0.1/24
ListenPort = $WG_PORT
PrivateKey = $SERVER_PRIV

[Peer]
# Your phone
PublicKey = $CLIENT_PUB
AllowedIPs = 10.9.0.2/32
EOF
  chmod 600 "$WG_DIR/wg0.conf"

  # The phone's side of the tunnel. You load this by scanning the QR code.
  CLIENT_CONF="$TARGET_HOME/wireguard-phone.conf"
  cat > "$CLIENT_CONF" <<EOF
[Interface]
PrivateKey = $CLIENT_PRIV
Address = 10.9.0.2/24

[Peer]
PublicKey = $SERVER_PUB
Endpoint = $WG_ENDPOINT:$WG_PORT
# Send only traffic for the Pi through the tunnel (a "split tunnel").
AllowedIPs = 10.9.0.1/32
PersistentKeepalive = 25
EOF
  chown "$TARGET_USER:$TARGET_USER" "$CLIENT_CONF" 2>/dev/null || true
  chmod 600 "$CLIENT_CONF"

  # Open the VPN port in the firewall and start the tunnel now and at boot.
  ufw allow "$WG_PORT"/udp >/dev/null 2>&1 || true
  systemctl enable --now "wg-quick@wg0" >/dev/null 2>&1 || true

  echo
  echo "      VPN is on. On your phone: install the free 'WireGuard' app, tap +,"
  echo "      choose 'Create from QR code', and scan this:"
  echo
  qrencode -t ansiutf8 < "$CLIENT_CONF" 2>/dev/null \
    || echo "      (Could not draw the QR code; copy $CLIENT_CONF to your phone instead.)"
  echo
  echo "      The phone's config is also saved at: $CLIENT_CONF"
  echo "      Once the VPN is connected, your phone reaches the Pi at 10.9.0.1,"
  echo "      so you log in with:  ssh -p $SSH_PORT $TARGET_USER@10.9.0.1"
  WG_ENABLED="yes"
else
  echo "      Skipped. You can run this script again any time to add the VPN."
  WG_ENABLED="no"
fi
echo

# ----------------------------------------------------------------------------
# Step 8 of 8 — Optional extra privacy ("quiet footprint").
# ----------------------------------------------------------------------------
echo "[8/8] Extra privacy (optional but recommended)."
echo "      This stops the Pi from announcing itself around the network:"
echo "        - stop broadcasting its name over the local network (mDNS)"
echo "        - stop telling the router its name when it connects (DHCP)"
echo "        - keep the MAC you chose (stop the system re-randomizing it)"
echo "        - turn off Bluetooth (one fewer signal in the air)"
echo "        - leave any plug-in USB WiFi adapter (like an Alfa card) free, so"
echo "          the Pi never auto-connects it anywhere and the scanning tools"
echo "          keep full use of it"
echo
if ask_yes_no "      Apply these privacy protections now? [Y/n]:" "Y"; then
  # Stop the service that advertises the Pi's name on the local network.
  systemctl disable --now avahi-daemon.service avahi-daemon.socket >/dev/null 2>&1 || true

  # Tell NetworkManager (used by Kali) not to leak the name to the router and
  # not to override the MAC address we set at boot.
  if [ -d /etc/NetworkManager ]; then
    install -d -m 755 /etc/NetworkManager/conf.d
    cat > /etc/NetworkManager/conf.d/00-secure-link.conf <<EOF
# Added by Easy-Bake-Pi secure-link. Delete this file to undo.
[connection]
ipv4.dhcp-send-hostname=false
ipv6.dhcp-send-hostname=false
# "preserve" = keep whatever MAC is already set (the one we chose), do not change it.
wifi.cloned-mac-address=preserve
ethernet.cloned-mac-address=preserve
EOF

    # Leave every plug-in USB WiFi adapter (such as an Alfa card) UNMANAGED, so
    # NetworkManager never connects it to a network on its own and the scanning
    # and monitoring tools keep full, exclusive use of it. We match each adapter
    # by its permanent hardware address, so the Pi's built-in WiFi is untouched
    # and the login and hotspot keep working. ethtool reads that address.
    command -v ethtool >/dev/null 2>&1 || apt-get install -y ethtool >/dev/null 2>&1 || true
    UNMANAGE_FILE="/etc/NetworkManager/conf.d/01-secure-link-unmanage-usb-wifi.conf"
    USB_WIFI_MACS=""
    for dev in $(ls /sys/class/net 2>/dev/null | grep -E '^wl' || true); do
      devpath="$(readlink -f "/sys/class/net/$dev/device" 2>/dev/null || true)"
      case "$devpath" in
        *"/usb"*)
          mac="$(ethtool -P "$dev" 2>/dev/null | awk '{print $NF}')"
          case "$mac" in
            ""|*00:00:00:00:00:00) mac="$(cat "/sys/class/net/$dev/address" 2>/dev/null || true)" ;;
          esac
          [ -n "$mac" ] && USB_WIFI_MACS="${USB_WIFI_MACS:+$USB_WIFI_MACS;}mac:$mac"
          ;;
      esac
    done
    if [ -n "$USB_WIFI_MACS" ]; then
      cat > "$UNMANAGE_FILE" <<EOF
# Added by Easy-Bake-Pi secure-link. Keeps USB WiFi adapters (e.g. an Alfa card)
# unmanaged by NetworkManager, so the scanning/monitoring tools fully own them.
# Delete this file to undo. Re-run setup.sh after swapping adapters to refresh.
[keyfile]
unmanaged-devices=$USB_WIFI_MACS
EOF
      echo "      USB WiFi adapter(s) left free for the scanning tools."
    else
      # No USB WiFi present now: make sure no old rule is left behind.
      rm -f "$UNMANAGE_FILE" 2>/dev/null || true
    fi

    systemctl reload NetworkManager >/dev/null 2>&1 || true
  fi

  # Turn off Bluetooth so the Pi is not broadcasting on that radio too.
  systemctl disable --now bluetooth.service >/dev/null 2>&1 || true
  rfkill block bluetooth >/dev/null 2>&1 || true

  echo "      Privacy protections applied."
else
  echo "      Skipped. You can run this script again any time to turn them on."
fi
echo

# ----------------------------------------------------------------------------
# Install the boot worker and the service that runs it every power-on.
# ----------------------------------------------------------------------------
install -d -m 755 "$APP"
install -m 755 "$SRC/apply-identity.sh" "$APP/apply-identity.sh"
install -m 644 "$SRC/systemd/secure-link.service" /etc/systemd/system/secure-link.service
systemctl daemon-reload
systemctl enable secure-link.service >/dev/null 2>&1 || true

# Install the little "which radio is which" helper and make it a command you can
# run from anywhere, just by typing:  secure-link-radios
if [ -f "$SRC/which-radio.sh" ]; then
  install -m 755 "$SRC/which-radio.sh" "$APP/which-radio.sh"
  ln -sf "$APP/which-radio.sh" /usr/local/bin/secure-link-radios
fi

# Apply the name/MAC right now so you do not have to reboot to see it work.
"$APP/apply-identity.sh" || true

# ----------------------------------------------------------------------------
# Final instructions: how to connect from the phone.
# ----------------------------------------------------------------------------
PI_IPS="$(hostname -I 2>/dev/null || true)"
echo "======================================================================"
echo " All set. The Pi is ready for a secure phone connection."
echo "======================================================================"
echo
echo "Connect from your phone like this:"
echo
echo "  Android (Termux app):   type   ssh -p $SSH_PORT $TARGET_USER@<Pi-IP>"
echo "  iPhone/iPad (Terminus): new host, address <Pi-IP>, port $SSH_PORT,"
echo "                          username $TARGET_USER"
echo
if [ -n "$PI_IPS" ]; then
  echo "  <Pi-IP> right now is one of:  $PI_IPS"
else
  echo "  Find <Pi-IP> by running:  hostname -I"
fi
echo
if [ "${HOTSPOT_ENABLED:-no}" = "yes" ]; then
  echo "HOTSPOT is set up (great for the field, where there is no WiFi to join):"
  echo "  1. On your phone, open WiFi settings."
  if [ "${HOTSPOT_HIDDEN:-no}" = "yes" ]; then
    echo "     The name is HIDDEN, so tap 'Add network' / 'Other' and type the"
    echo "     name exactly:  $HOTSPOT_SSID"
  else
    echo "     Find and tap the network named:  $HOTSPOT_SSID"
  fi
  echo "  2. Enter the hotspot password you chose during setup."
  echo "  3. Once joined, log in using <Pi-IP> = ${HOTSPOT_IP:-10.42.0.1}:"
  echo "        ssh -p $SSH_PORT $TARGET_USER@${HOTSPOT_IP:-10.42.0.1}"
  echo
fi
if [ "${WG_ENABLED:-no}" = "yes" ]; then
  echo "VPN is set up: after connecting the WireGuard app on your phone, use"
  echo "<Pi-IP> = 10.9.0.1 in the steps above to reach the Pi through the tunnel."
  echo
fi
echo "Tip: to see which WiFi radio is the built-in one and which is your Alfa"
echo "     (handy before using the scanning tools), run:  secure-link-radios"
echo
echo "Your choices are saved in $CONFIG_FILE and re-applied on every boot."
echo "To change anything, just run this setup script again."
echo
