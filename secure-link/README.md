# Secure Link — Operator Manual

Turn a freshly-flashed Raspberry Pi into a ready-to-use field device that you
control privately from your phone — in one sitting, with one script.

You run **one script, one time** (`setup.sh`). It asks you a handful of simple
questions, sets everything up, and brings it all back automatically every time
the Pi powers on. After that, you just open a terminal app on your phone and
you are connected.

This manual is written for someone who is **not** a networking or Raspberry Pi
expert. You do not need to understand how any of it works — just follow the
numbered steps and type the commands shown.

---

## Contents

1. [What this tool does](#what-this-tool-does-in-plain-words)
2. [A few terms, explained once](#a-few-terms-explained-once)
3. [Please use this responsibly](#please-use-this-responsibly)
4. [What you will need](#what-you-will-need)
5. [Quick start (from a fresh install)](#quick-start-from-a-fresh-install)
6. [What the setup asks you, step by step](#what-the-setup-asks-you-step-by-step)
7. [Connecting from your phone](#connecting-from-your-phone)
8. [The field hotspot: connecting with no WiFi](#the-field-hotspot-connecting-with-no-wifi)
9. [Knowing which radio is which](#knowing-which-radio-is-which)
10. [The VPN: reaching the Pi from anywhere](#the-vpn-reaching-the-pi-from-anywhere)
11. [Everyday use](#everyday-use)
12. [Changing your choices later](#changing-your-choices-later)
13. [Operator's field notes: staying quiet](#operators-field-notes-staying-quiet)
14. [Undoing everything](#undoing-everything)
15. [Troubleshooting](#troubleshooting)

---

## What this tool does, in plain words

When the setup finishes, your Pi will:

1. **Accept a secure login from your phone.** You control the Pi by typing
   commands from your phone over an encrypted connection nobody nearby can
   read. On Android you use the free **Termux** app; on iPhone/iPad the
   **Terminus** app.
2. **Host its own WiFi hotspot, for the field (optional).** Out in the field
   there is often no WiFi to join and no screen on the Pi. With the hotspot on,
   the Pi makes its *own* private WiFi network the moment it powers on. You join
   it from your phone and log in — no router, screen, or keyboard needed. You
   choose the network name, a password, and whether the name is **visible** in
   your phone's WiFi list or **hidden**.
3. **Keep your work alive if your phone drops the signal.** Walk out of range
   or let your phone sleep, and whatever you were running keeps running. You
   reconnect and it is exactly where you left it. (This uses a tool called
   *tmux*.)
4. **Offer a private VPN tunnel (optional).** One locked, encrypted tunnel your
   phone can use even over public WiFi or from across the internet. You set it
   up by scanning a QR code with the free WireGuard app — no typing.
5. **Appear under a name you choose.** Instead of "raspberrypi", the Pi answers
   to any plain name you pick, such as `study-lamp`.
6. **Hide its real hardware address (its "MAC").** It can use a random address,
   or make the Pi look like a common gadget — a phone, printer, smart-home
   device, laptop, or Bluetooth headphone.
7. **Keep a quiet footprint.** It turns on a firewall, blocks password
   guessers, stops the Pi announcing its name on the network, turns off
   Bluetooth, and leaves any plug-in USB WiFi adapter (like your Alfa card)
   free for the scanning tools — so the Pi draws as little attention as
   possible.
8. **Tell you which radio is which.** It installs a simple command,
   `secure-link-radios`, that shows in plain words which WiFi radio is the Pi's
   built-in one and which is your Alfa/USB adapter, so you never point a tool at
   the wrong one.

---

## A few terms, explained once

- **SSH** — the standard, encrypted way to log in to another computer by
  typing commands. It is what your phone uses to reach the Pi.
- **MAC address** — the unique "license plate" built into every network radio.
  Changing it is a normal privacy step (your phone does it too).
- **tmux** — keeps a session running on the Pi even if your connection drops,
  so you never lose your place.
- **VPN** — a private, encrypted tunnel between two devices. Here, between your
  phone and the Pi.
- **Firewall** — a guard that blocks unwanted connections coming in.

---

## Please use this responsibly

This tool is for securing and controlling **a Pi that you own**, and for
connecting it to networks you own or have clear, written permission to use.
Changing a device's name or MAC address to disguise it on a network you do
**not** control may break that network's rules or the law where you live. Only
use it where you are allowed to. The rest of Easy-Bake-Pi carries the same
rule — see the top-level README.

---

## What you will need

- A **Raspberry Pi** running Linux (Kali Linux, as used elsewhere in
  Easy-Bake-Pi, works well).
- A way to type commands on the Pi for this one-time setup: either a keyboard
  and screen plugged into the Pi, or an existing login.
- An internet connection on the Pi for the setup (it downloads a few small
  tools).
- Your **phone**, with one or two free apps:
  - **Android:** install **Termux** (from F-Droid or the Play Store).
  - **iPhone/iPad:** install **Terminus** (from the App Store).
  - **Optional, for the VPN:** install **WireGuard** (both app stores).

---

## Quick start (from a fresh install)

If you just flashed the SD card and want the short version, here it is. Each
box is one command — type it, press Enter, wait for it to finish, then do the
next.

**1. Download Easy-Bake-Pi onto the Pi:**

```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi.git
```

**2. Go into the Secure Link folder:**

```
cd Easy-Bake-Pi/secure-link
```

**3. Run the setup and answer its questions:**

```
sudo bash setup.sh
```

That is the whole install. The next section explains each question in case you
want detail; otherwise pressing Enter at each one accepts a sensible default.

---

## What the setup asks you, step by step

You can press Enter at any question to accept the suggested answer shown in
brackets.

1. **Installing tools.** It downloads the small set of programs it needs. Just
   wait; you are not asked anything here.
2. **"What should the Pi appear as?"** Type a plain name (for example
   `study-lamp`) and press Enter, or press Enter to keep the current name.
3. **"How should the Pi's network address appear?"** First pick which WiFi
   radio this applies to (usually `wlan0`). Then choose from the menu:
   - *Keep the real address* — no change.
   - *Random address* — a fresh made-up address every boot (good for privacy).
   - *Look like an Apple / Samsung / HP printer / Amazon smart-home / Intel
     laptop / Bose Bluetooth headphone device* — the Pi's address starts with
     that maker's prefix so it blends in with everyday gadgets.
4. **Secure phone login.** It asks for a **port number** (press Enter for the
   normal `22`). If you have already added an SSH key, it offers to turn off
   password logins for extra safety; if you have not, it keeps password login
   on so you are never locked out.
5. **Locking down.** It turns on the firewall, the password-guess blocker, and
   the "keep my session alive" feature. You are not asked anything here.
6. **"Set up the Pi's WiFi hotspot now?"** Optional. Say yes to make the Pi host
   its own WiFi network for field use. It automatically uses the Pi's **built-in
   WiFi** (leaving any Alfa/USB adapter free for the scanning tools), then asks
   for a **network name**, whether to **hide** that name, and a **password**
   (leave it blank and it makes a strong one and shows it to you). See
   [The field hotspot](#the-field-hotspot-connecting-with-no-wifi) below.
7. **"Set up the WireGuard VPN now?"** Optional. Say yes to create a private
   tunnel and get a QR code to scan with the WireGuard phone app. See
   [The VPN](#the-vpn-reaching-the-pi-from-anywhere) below.
8. **"Apply these privacy protections now?"** Press Enter for Yes. This stops
   the Pi announcing its name on the network, turns off Bluetooth, and leaves
   any plug-in USB WiFi adapter (like your Alfa card) free and untouched so the
   scanning tools keep full use of it.

When it finishes, it prints exactly how to connect from your phone, including
the Pi's current address. **Write that address down.**

---

## Connecting from your phone

You need the Pi's network address (its IP), which the setup printed at the end.
To see it again later, run this on the Pi:

```
hostname -I
```

The first number group (for example `192.168.1.42`) is the Pi's address. Your
phone must be on the **same WiFi network** as the Pi (unless you are using the
VPN, below).

### On Android (Termux)

1. Open **Termux**.
2. Type this, replacing `192.168.1.42` with your Pi's address and `pi` with
   your Pi login name:

   ```
   ssh -p 22 pi@192.168.1.42
   ```

3. The first time, it asks if you trust the Pi — type `yes`. Then enter your
   password (or it uses your key). You are now controlling the Pi.

### On iPhone/iPad (Terminus)

1. Open **Terminus** and tap **New Host**.
2. Fill in:
   - **Hostname / Address:** your Pi's address (for example `192.168.1.42`)
   - **Port:** `22`
   - **Username:** your Pi login name (for example `pi`)
3. Save it, then tap the host to connect. Enter your password if asked.

Once connected, your commands run on the Pi. If your phone loses signal, just
connect again — your session is waiting exactly where you left it.

---

## The field hotspot: connecting with no WiFi

This is for using the Pi **away from home** — in a building, a car, or anywhere
there is no WiFi network to join and no screen or keyboard on the Pi.

When you turn the hotspot on during setup, the Pi makes its **own** private WiFi
network every time it powers on. You join that network from your phone, then log
in exactly as you would at home. Nothing else is needed — no router, no screen.

### It uses the built-in WiFi, so your Alfa card stays free

The hotspot always runs on the Pi's **built-in** WiFi. Any **Alfa** (or other
USB) WiFi adapter is left completely free for the scanning and monitoring tools
in this kit, so the hotspot can never take the card those tools need.

To make this rock-solid, the setup does **not** rely on the radio names (like
`wlan0` and `wlan1`), because Linux can hand those out in a different order from
one start-up to the next. Instead it locks the hotspot to the built-in radio by
that radio's own permanent hardware address. So even on a day when the Alfa
happens to come up as `wlan0`, the hotspot still lands on the built-in radio and
leaves the Alfa alone.

### What you chose during setup

- **A network name** (for example `field-link`). This is what you join on your
  phone.
- **Visible or hidden.** *Visible* means the name shows in your phone's WiFi
  list like any other network. *Hidden* means the name is not broadcast; you add
  the network by hand on the phone and type the exact name yourself. Hidden draws
  less attention, but is a little more work to join and is **not** a substitute
  for the password — the password is what keeps others out.
- **A password.** You need this to join. If you left it blank, the setup made a
  strong one and printed it; write it down.

### Connecting to it in the field

1. Power on the Pi and wait about a minute for it to start its hotspot.
2. On your phone, open **WiFi settings**.
   - **If visible:** tap the network with the name you chose.
   - **If hidden:** tap **Add network** (Android) or **Other…** (iPhone) and
     type the exact name you chose.
3. Enter the hotspot password. Your phone joins the Pi's network.
4. Open **Termux** (Android) or **Terminus** (iPhone) and log in to the Pi's
   hotspot address, which the setup printed (normally **`10.42.0.1`**):

   ```
   ssh -p 22 pi@10.42.0.1
   ```

   (Replace `22` with your login port if you chose a different one, and `pi`
   with your Pi login name.)

To confirm the Pi's hotspot address later, run this on the Pi:

```
nmcli -g IP4.ADDRESS connection show secure-link-hotspot
```

### Important: the built-in radio hosts, one job at a time

While the hotspot is on, the Pi's **built-in** radio is busy **hosting** your
network, so the Pi will **not** also join another WiFi network on that same
radio at the same time. In the field that is exactly what you want. (Your Alfa
USB adapter is untouched and stays free for the scanning tools.)

At home, you can still reach the Pi over its hotspot. If instead you want the Pi
to join your normal home WiFi again, turn the hotspot off first:

```
sudo nmcli connection down secure-link-hotspot
sudo nmcli connection modify secure-link-hotspot autoconnect no
```

To turn it back on for the field:

```
sudo nmcli connection modify secure-link-hotspot autoconnect yes
sudo nmcli connection up secure-link-hotspot
```

(If you also use the Pi over an Ethernet cable, that always works alongside the
hotspot and is unaffected.)

---

## Knowing which radio is which

A field Pi usually has **two** WiFi radios: the Pi's **built-in** one, and a
**USB adapter** you plug in (such as an Alfa card). Linux labels them with short
names like `wlan0` and `wlan1` — but it does **not** always give the same radio
the same name every time the Pi starts. That makes it easy to point a tool at
the wrong radio by mistake.

The setup installs a simple command that removes the guesswork. Run it any time:

```
secure-link-radios
```

It prints something like this, in plain words:

```
  wlan0  ->  the Pi's built-in WiFi
        address now       : d8:3a:dd:11:22:33
  wlan1  ->  USB adapter (for example an Alfa card)
        address now       : 00:c0:ca:aa:bb:cc
```

Now you know which name to give a tool when it asks which interface to use. (The
hotspot does not need this — it already locks itself to the built-in radio for
you. This is mainly for the scanning and monitoring tools, which you point at
the radio by hand.) The command only reads information; it changes nothing.

> Why the hotspot is safe regardless: the hotspot is tied to the built-in
> radio's own permanent address, not to a name like `wlan0`, so it always runs
> on the built-in WiFi and leaves your Alfa card free — even on a boot where the
> names come out swapped.

---

## The VPN: reaching the Pi from anywhere

If you chose the WireGuard VPN during setup, the Pi created a QR code and a
file for your phone. The VPN gives you one private, encrypted tunnel to the Pi.

### Turning it on for the phone (one time)

1. Install the free **WireGuard** app on your phone.
2. In the app, tap **+** and choose **Create from QR code**.
3. Scan the QR code the setup printed on the Pi's screen. (If you could not
   scan it, the same settings are saved on the Pi in your home folder as
   `wireguard-phone.conf` — copy that file to your phone and import it.)
4. Give it a name and save. Flip the switch to connect.

### Using it

Once the WireGuard switch is **on**, your phone can reach the Pi at the tunnel
address **`10.9.0.1`**. Connect exactly as before, but use that address:

```
ssh -p 22 pi@10.9.0.1
```

### Reaching the Pi from outside your home

On your own WiFi, the VPN works right away. To connect from somewhere else
(mobile data, another building), two things must be true:

1. **The phone must dial your home's public address**, not the local one. When
   setup asked "Address the phone will connect to", you would type your home's
   public address or a **dynamic-DNS name** there. (A dynamic-DNS name is a
   free, fixed nickname for your ever-changing home address — services like
   DuckDNS or No-IP give you one. Set the name in the `wireguard-phone.conf`
   file's `Endpoint =` line and re-import it on the phone.)
2. **Your home router must forward the VPN port to the Pi.** In your router's
   settings, add a "port forward" rule sending the VPN port (UDP, the number
   you chose — `51820` by default) to the Pi's local address. Router menus
   differ; search "<your router model> port forwarding".

If that sounds involved, you do not need it — the VPN still protects you fully
whenever your phone and Pi share the same WiFi.

---

## Everyday use

- **Connect:** open Termux/Terminus (and the WireGuard app first, if using the
  VPN) and connect as above.
- **Disconnect but keep working:** just close the app. Whatever is running on
  the Pi keeps going. Reconnect any time to find it still there.
- **See the Pi's current address:** `hostname -I` on the Pi.
- **See the current MAC address:** `ip link show wlan0` on the Pi (look for the
  number after `link/ether`).
- **See which radio is which:** `secure-link-radios` on the Pi — tells you which
  WiFi radio is the built-in one and which is your Alfa/USB adapter.
- **Check the hotspot is running:** `nmcli connection show --active` on the Pi
  (look for `secure-link-hotspot`).
- **Check the VPN is running:** `sudo systemctl status wg-quick@wg0` on the Pi.

---

## Operator's field notes: staying quiet

The setup already applies the big privacy wins. These extra habits and
optional tweaks reduce the Pi's footprint even further. None are required;
pick what fits how you use the Pi.

### Before you go anywhere

- **Prefer the random MAC.** A fresh random address each boot is the single
  best habit: there is no fixed "license plate" to recognize or log over time.
  Use a brand-lookalike (phone, printer, headphone) only when blending in with
  a *specific* kind of device is the goal.
- **Pick a boring name.** A Pi called `study-lamp` or `printer-2` invites far
  less curiosity than `kali` or `raspberrypi`. Match the name to the MAC
  disguise — a "printer" MAC with the name `printer-2` is consistent.
- **Turn off radios you are not using.** Bluetooth is disabled by the privacy
  step. If you are not using the Pi's built-in WiFi (for example you work over
  Ethernet or a separate adapter), turn its radio off too:

  ```
  sudo rfkill block wifi
  ```

### Keep transmissions to a minimum

- **The quietest device is a listening one.** Every time the Pi connects to a
  network it transmits and can be seen. If your task only needs to *listen*
  (as the survey and mapper tools in this repo do), you do not need to join any
  network at all.
- **Do not auto-connect to open WiFi.** Joining networks on sight is noisy and
  risky. Connect deliberately, to networks you intend to use.
- **Use the VPN on untrusted WiFi.** On any network you do not control, the
  WireGuard tunnel keeps your login private and unreadable.

### Shrink what the Pi reveals about itself

- **Hostname broadcast is already off** (mDNS/Avahi disabled by the privacy
  step), so the Pi stops shouting its name on the local network.
- **The router no longer learns the Pi's name** (DHCP hostname disabled), so it
  is less distinctive in the router's device list.
- **Turn off IPv6 if you do not use it.** Fewer addresses means a smaller
  fingerprint. Optional:

  ```
  echo 'net.ipv6.conf.all.disable_ipv6 = 1' | sudo tee /etc/sysctl.d/99-no-ipv6.conf
  sudo sysctl --system
  ```

- **Move the login off port 22.** During setup you can pick a different port
  number. Automated scanners check 22 first, so a different port means fewer
  log entries and less noise aimed at you.

### Lock down the login itself

- **Switch to key-only login.** A key is a long secret file that replaces your
  password and cannot be guessed. Create one on your phone's app (Termux:
  `ssh-keygen`; Terminus has a Keys screen), copy the **public** key into the
  Pi's `~/.ssh/authorized_keys`, then re-run `setup.sh` — it will offer to turn
  passwords off. This is the biggest single security upgrade.
- **The password-guess blocker (fail2ban) is already on**, so repeated bad
  logins get that source blocked automatically.

### Leave no trail on the Pi

- **Trim the logs.** The Pi keeps system logs that record its activity. To keep
  only a little and store it in memory (so less is written to the card):

  ```
  sudo sed -i 's/^#\?Storage=.*/Storage=volatile/' /etc/systemd/journald.conf
  sudo sed -i 's/^#\?RuntimeMaxUse=.*/RuntimeMaxUse=16M/' /etc/systemd/journald.conf
  sudo systemctl restart systemd-journald
  ```

- **Clear your command history when you finish a session:**

  ```
  history -c && rm -f ~/.bash_history
  ```

- **Power down cleanly** when you are done, so nothing is left half-written:

  ```
  sudo poweroff
  ```

### A consistency checklist

The fastest way to stand out is a mismatch. Before relying on a disguise, make
sure the pieces agree:

- Name matches the MAC disguise (a "printer" MAC with a printer-like name).
- You are only connected to networks you mean to be on.
- Bluetooth and any unused radios are off.
- The login is key-only, on a non-standard port, behind the firewall.

---

## Changing your choices later

Run the setup again and give different answers:

```
cd Easy-Bake-Pi/secure-link
sudo bash setup.sh
```

Your saved choices live in `/etc/secure-link/config`. Advanced users can edit
that file directly; the comments inside explain each line, and `config.example`
in this folder shows a full example.

---

## Undoing everything

To return the Pi to normal:

```
sudo systemctl disable --now secure-link.service
sudo systemctl disable --now wg-quick@wg0
sudo nmcli connection delete secure-link-hotspot
sudo rm -f /etc/systemd/system/secure-link.service
sudo rm -f /etc/ssh/sshd_config.d/secure-link.conf
sudo rm -f /etc/NetworkManager/conf.d/00-secure-link.conf
sudo rm -f /etc/NetworkManager/conf.d/01-secure-link-unmanage-usb-wifi.conf
sudo rm -f /usr/local/bin/secure-link-radios
sudo rm -rf /etc/secure-link /opt/secure-link /etc/wireguard
sudo systemctl daemon-reload
sudo reboot
```

(If you never set up the hotspot, the `nmcli connection delete` line will simply
say there is nothing to delete — that is fine. The same goes for any file above
that was never created.)

After the reboot the Pi uses its original name and MAC address again. (The
installed apps — SSH, tmux, the firewall, WireGuard — stay, since they are
harmless to keep; remove them with `sudo apt-get remove` if you wish.)

---

## Troubleshooting

- **My phone cannot connect.**
  - Make sure the phone and the Pi are on the **same WiFi network** (or the VPN
    is switched on).
  - Re-check the Pi's address with `hostname -I` — it can change when the Pi
    reconnects to WiFi.
  - If you chose a port other than 22, use that number in the app.

- **"Connection refused."** The login service may not be running. On the Pi:
  `sudo systemctl restart ssh`.

- **The Pi's hotspot does not appear on my phone.**
  - If you chose **hidden**, it will not appear in the list by design — add it by
    hand (**Add network** / **Other…**) and type the exact name you chose.
  - Give the Pi a full minute after power-on to start the hotspot.
  - Check it is running on the Pi: `nmcli connection show --active` should list
    `secure-link-hotspot`. If not, start it with
    `sudo nmcli connection up secure-link-hotspot`.
  - Make sure nothing else is using that WiFi radio (the Pi cannot host the
    hotspot and join another WiFi on the same radio at once).

- **I joined the hotspot but cannot log in.**
  - Use the hotspot address, not your home address. It is normally `10.42.0.1`;
    confirm with `nmcli -g IP4.ADDRESS connection show secure-link-hotspot` on the Pi.
  - Use the login port you chose (normally `22`).

- **The hotspot is on but now the Pi will not join my home WiFi.** That is
  expected — one WiFi radio can only do one job at a time. Turn the hotspot off
  to free the radio: `sudo nmcli connection down secure-link-hotspot` and
  `sudo nmcli connection modify secure-link-hotspot autoconnect no`.

- **My Alfa / USB WiFi adapter will not connect to a normal network.** That is
  on purpose: the privacy step leaves USB WiFi adapters free for the scanning
  tools, so the Pi does not auto-connect them. If you actually want the Pi to
  use a USB adapter to join a network, remove that rule and reload:

  ```
  sudo rm -f /etc/NetworkManager/conf.d/01-secure-link-unmanage-usb-wifi.conf
  sudo systemctl reload NetworkManager
  ```

- **`secure-link-radios` says "command not found".** Run the setup script once
  (it installs the command), or run it straight from the folder instead:
  `sudo bash which-radio.sh`.

- **The VPN will not connect.**
  - On your home WiFi, make sure the phone's config `Endpoint` is the Pi's
    local address and the WireGuard switch is on.
  - From outside your home, you also need router port forwarding and a public
    address or dynamic-DNS name — see
    [the VPN section](#the-vpn-reaching-the-pi-from-anywhere).
  - Check the tunnel on the Pi: `sudo systemctl status wg-quick@wg0`.

- **I changed the MAC and now WiFi will not connect.** Some networks only allow
  known devices. Re-run `sudo bash setup.sh` and choose *Keep the real address*
  (option 1) for the MAC.

- **I got locked out / forgot my choices.** Plug a keyboard and screen into the
  Pi, log in there, and run `sudo bash setup.sh` again.

- **Did my settings survive a reboot?** They should. To confirm the boot worker
  ran: `systemctl status secure-link.service` on the Pi.
