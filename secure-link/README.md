# Secure Link

Get your Raspberry Pi ready to accept a private, encrypted connection from
your phone — and let the Pi keep a quiet, low-profile presence on the network
while it does.

You run **one script, one time**. It asks you a handful of simple questions,
sets everything up, and then brings it all back automatically every time the
Pi powers on. From then on you just open a terminal app on your phone and
you are connected.

---

## What this tool does, in plain words

When you finish the setup, your Pi will:

1. **Accept a secure login from your phone.** You will be able to control the
   Pi by typing commands from your phone, over an encrypted connection that
   nobody nearby can read. On Android you use the free **Termux** app; on
   iPhone/iPad you use the **Terminus** app.
2. **Keep your work alive if your phone drops the signal.** If you walk out of
   range or your phone sleeps, whatever you were running keeps running. You
   reconnect and it is exactly where you left it. (This is done with a tool
   called *tmux*.)
3. **Appear under a name you choose.** Instead of the default "raspberrypi",
   the Pi can answer to any plain name you pick, such as `study-lamp`.
4. **Hide its real hardware address (its "MAC").** Every WiFi radio has a
   unique factory "license plate" called a MAC address. This tool can replace
   it with a random one, or make the Pi look like a common gadget such as a
   phone, a printer, or a smart-home device.
5. **Keep a quiet footprint.** It turns on a firewall, blocks password
   guessers, stops the Pi from announcing its name around the network, and
   turns off Bluetooth — so the Pi draws as little attention as possible.

### A quick word on terms

- **SSH** — the standard, encrypted way to log in to another computer by
  typing commands. It is what your phone uses to reach the Pi.
- **MAC address** — the unique "license plate" built into every network
  radio. Changing it is a normal privacy step (your phone does it too).
- **tmux** — a tool that keeps a session running on the Pi even if your
  connection drops, so you never lose your place.

---

## Please use this responsibly

This tool is for securing and controlling **a Pi that you own**, and for
connecting it to networks you own or have clear, written permission to use.
Changing a device's name or MAC address to disguise it on a network you do
**not** control may break that network's rules or the law where you live. Only
use it where you are allowed to.

---

## What you will need

- A **Raspberry Pi** running Linux (Kali Linux, as used elsewhere in
  Easy-Bake-Pi, works well).
- A way to type commands on the Pi for this one-time setup: either a keyboard
  and screen plugged into the Pi, or an existing login.
- An internet connection on the Pi for the setup (it downloads a few small
  tools).
- Your **phone**, with one free app installed:
  - **Android:** install **Termux** from F-Droid or the Play Store.
  - **iPhone/iPad:** install **Terminus** from the App Store.

---

## Step-by-step setup

Type each command exactly as shown and press Enter. Lines are shown one
command at a time.

### Step 1 — Download Easy-Bake-Pi onto the Pi

This copies all the tools, including this one, onto the Pi. Skip this step if
you already downloaded Easy-Bake-Pi.

```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi.git
```

You should see it download and finish without errors.

### Step 2 — Go into the Secure Link folder

```
cd Easy-Bake-Pi/secure-link
```

### Step 3 — Run the setup

```
sudo bash setup.sh
```

`sudo` means "do this as the administrator"; you may be asked for your
password. The script will now walk you through six short steps and ask you
some questions. The next section explains each one.

---

## What the setup will ask you

You can press Enter at any question to accept the suggested answer shown in
brackets.

1. **Installing tools.** It downloads the small set of programs it needs. Just
   wait for it to finish; you are not asked anything here.
2. **"What should the Pi appear as?"** Type a plain name (for example
   `study-lamp`) and press Enter, or press Enter to keep the current name.
3. **"How should the Pi's network address appear?"** First pick which WiFi
   radio this applies to (usually `wlan0`). Then choose from a menu:
   - *Keep the real address* — no change.
   - *Random address* — a fresh made-up address every boot (good for privacy).
   - *Look like an Apple / Samsung / printer / smart-home / laptop device* —
     the Pi's address will start with that maker's prefix so it blends in.
4. **Secure phone login.** It asks for a **port number** (press Enter for the
   normal `22`). If you have already added an SSH key, it offers to turn off
   password logins for extra safety; if you have not, it keeps password login
   on so you are never locked out.
5. **Locking down.** It turns on the firewall, the password-guess blocker, and
   the "keep my session alive" feature. You are not asked anything here.
6. **"Apply these privacy protections now?"** Press Enter for Yes. This stops
   the Pi announcing its name on the network and turns off Bluetooth.

When it finishes, it prints exactly how to connect from your phone, including
the Pi's current network address. **Write that address down.**

---

## Connecting from your phone

You need the Pi's network address (its IP), which the setup printed at the
end. If you need it again later, run this on the Pi:

```
hostname -I
```

The first number group (for example `192.168.1.42`) is the Pi's address.
Your phone must be on the **same WiFi network** as the Pi.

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
connect again — your session is waiting for you exactly where you left it.

---

## Everyday use

- **Connect:** open Termux/Terminus and connect as above.
- **Disconnect but keep working:** just close the app. Whatever is running on
  the Pi keeps going. Reconnect any time to find it still there.
- **See the Pi's current address:** `hostname -I` on the Pi.
- **See the current MAC address:** `ip link show wlan0` on the Pi (look for
  the number after `link/ether`).

---

## Changing your choices later

Run the setup again and give different answers:

```
cd Easy-Bake-Pi/secure-link
sudo bash setup.sh
```

Your saved choices live in the file `/etc/secure-link/config`. Advanced users
can edit that file directly; the comments inside explain each line, and
`config.example` in this folder shows a full example.

---

## Undoing everything

To return the Pi to normal:

```
sudo systemctl disable --now secure-link.service
sudo rm -f /etc/systemd/system/secure-link.service
sudo rm -f /etc/ssh/sshd_config.d/secure-link.conf
sudo rm -f /etc/NetworkManager/conf.d/00-secure-link.conf
sudo rm -rf /etc/secure-link /opt/secure-link
sudo systemctl daemon-reload
sudo reboot
```

After the reboot the Pi uses its original name and MAC address again. (The
installed apps — SSH, tmux, the firewall — stay, since they are harmless to
keep; remove them with `sudo apt-get remove` if you wish.)

---

## Troubleshooting

- **My phone cannot connect.**
  - Make sure the phone and the Pi are on the **same WiFi network**.
  - Re-check the Pi's address with `hostname -I` — it can change when the Pi
    reconnects to WiFi.
  - If you chose a port other than 22, use that number in the app.

- **"Connection refused."** The login service may not be running. On the Pi:
  `sudo systemctl restart ssh`.

- **I changed the MAC and now WiFi will not connect.** Some networks only
  allow known devices. Re-run `sudo bash setup.sh` and choose *Keep the real
  address* (option 1) for the MAC.

- **I got locked out / forgot my choices.** Plug a keyboard and screen into
  the Pi, log in there, and run `sudo bash setup.sh` again.

- **Did my settings survive a reboot?** They should. To confirm the boot
  worker ran: `systemctl status secure-link.service` on the Pi.
