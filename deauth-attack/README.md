# Deauthentication Scripts (offensive)

Scripts that send 802.11 **deauthentication** frames at chosen targets, kicking
them off a WiFi network. They are designed to run on boot so the Pi can act as a
standalone deauthentication device.

← Back to the [project catalog](../README.md).

> **Use responsibly.** These scripts transmit attack frames. Only run them
> against networks and devices you own or have explicit, written permission to
> test. Deauthenticating networks you do not control is illegal in many places.

## What you need

- A Raspberry Pi running **Kali Linux**.
- An **Alfa USB WiFi antenna** (monitor-mode capable). The scripts put this card
  into monitor mode and send the frames through it.
- The **aircrack-ng** suite (`airmon-ng` and `aireplay-ng`), which is
  pre-installed on Kali Linux — so there is nothing extra to install.

## Get the scripts onto the Pi

On the Pi, with it connected to the internet, open a Terminal and paste these
two commands, pressing Enter after each.

**1. Download the project:**

```
git clone https://github.com/Lucky-Saffron/Easy-Bake-Pi.git
```

**2. Go into the deauth-attack folder:**

```
cd Easy-Bake-Pi/deauth-attack
```

The two scripts described below are now in this folder.

## What is in this folder

| File | Status | Use it for |
| --- | --- | --- |
| `DeauthScript.sh` | Tested | Deauthenticating a **single** target. Simple and proven. |
| `DeauthScript2-UNTESTED.sh` | **Untested** | Deauthenticating **multiple** targets in a rotating loop. More features, but not yet verified on hardware — try it only if you can test it yourself. |

Both scripts put the Alfa card into monitor mode with `airmon-ng`, then use
`aireplay-ng` to send the deauth frames. They need the **aircrack-ng** suite,
which is pre-installed on Kali Linux.

## Arm the script before it will do anything

Each script ships **disarmed** on purpose — the target addresses are commented
out, so it does nothing until you fill them in. Open the script and:

1. Set `AP_MAC` to the MAC address of the target's access point.
2. Set the target MAC address(es) to the device(s) you are deauthenticating.
3. Delete the `#` in front of those lines to "arm" the script.

`DeauthScript2-UNTESTED.sh` also lets you tune `BURST` (frames per target before
moving on) and `DELAY` (seconds between targets) near the top of the file.

**Do not forget to edit in the target MAC addresses recovered from your
survey** — the script will not run until it is armed.

## Run a script on boot (systemd)

Setting one of these scripts to run at boot takes a few steps.

1. Note the script's full path. If you followed the download steps above as the
   `kali` user, the single-target script is at
   `/home/kali/Easy-Bake-Pi/deauth-attack/DeauthScript.sh` (replace `kali` with
   your username if it is different).
2. Give the script permission to run:
   ```
   sudo chmod +x DeauthScript.sh
   ```
3. Create a service file in the system directory:
   ```
   sudo nano /etc/systemd/system/DeauthScript.service
   ```
4. Put this inside it (replace `[PATH/TO/SCRIPT]` with the folder from step 1):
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
5. Reload systemd and enable the service:
   ```
   sudo systemctl daemon-reload
   ```
   ```
   sudo systemctl enable DeauthScript.service
   ```

**If you need to boot the Pi while the script is still armed, you can
TEMPORARILY stop it** so it does not fire:

```
sudo systemctl stop DeauthScript.service
```

## Disable the Pi's onboard WiFi while deauthenticating

When deauthenticating it is important to disable the Pi's **onboard** WiFi
(a Broadcom chip on most Pis). This lowers the chance the Pi itself gets
targeted while it works, and stops the software from accidentally picking the
wrong `wlan` interface on boot.

```
sudo nano /etc/modprobe.d/blacklist-internal-wifi.conf
```

Then add these two lines inside the file:

```
blacklist brcmfmac
blacklist brcmutil
```

**Note:** while these lines are in place the Pi's built-in WiFi is off, so the
device cannot use it for surveying. Remove them (and reboot) to get it back.

## Make sure the script points at your Alfa card

The scripts here use the WiFi interface named `wlan0`. With the Pi's onboard
WiFi turned off (the step just above), your Alfa card is the only WiFi left, so
it becomes `wlan0` and the scripts are correct as written.

If you did **not** turn the onboard WiFi off, the names can be the other way
round — and Linux does not always use the same name for the same card every
boot — so check before you run. The quickest way to see which is which:

```
for d in /sys/class/net/wl*; do n=$(basename "$d"); \
  case "$(readlink -f "$d/device")" in *"/usb"*) echo "$n = USB adapter (your Alfa)";; \
  *) echo "$n = the Pi's built-in WiFi";; esac; done
```

Whatever name that prints for your Alfa is the one the script should use. (If
you also installed the `secure-link` tool, the command `secure-link-radios`
shows the same thing in plainer words.)
