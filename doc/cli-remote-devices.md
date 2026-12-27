# The irlingo command on Windows, macOS and Linux

The `irlingo` command runs on any computer with Python 3.11 or newer and uses
an infrared emitter and receiver on the network:

- **a Raspberry Pi with irlingo**, through `irlingo --serve` (HTTPS) or SSH;
- **an ESPHome device** with an infrared emitter or receiver, e.g. a
  [Tuya IR blaster](tuya-ir-blaster.md) or an [ESP32](esphome.md), through
  ESPHome's native API, encrypted with the device's key.

From your computer you then send the keys and settings of irlingo's remotes,
receive codes, find the remote of a key pressed and record a remote of your
own, as you would on a Pi. The command doesn't need the device's own remotes:
the computer knows every remote and sends the codes.

## Install

```
pipx install irlingo
```

[pipx](https://pipx.pypa.io/) installs the command in a Python environment of
its own (`pip install irlingo` works too). On Windows you can instead download
`irlingo-VERSION-windows-x64.exe` from the
[latest release](https://github.com/mortenmathiasen/irlingo/releases/latest),
a single program that needs no Python; rename it `irlingo.exe` and run it from
a terminal.

On a Raspberry Pi with the irlingo package, `irlingo` is already there and
takes `--device` too; to use other devices from it, install the network
libraries: `sudo apt install python3-aiohttp python3-asyncssh python3-zeroconf`.

## Add a device

`irlingo --discover` lists the Pis running `irlingo --serve` and the ESPHome
devices on your network:

```
$ irlingo --discover
esphome://ir-blaster.local  ir-blaster, ESPHome device
serve://irlingo-pi4.local  irlingo on irlingo-pi4, irlingo --serve on a Raspberry Pi
```

Add a device once, with a name of your choice. irlingo asks for its token or
key, which is never given on the command line, connects, and keeps what the
first connection showed:

| Device | Add it with | irlingo asks for |
|--------|-------------|------------------|
| A Pi with `irlingo --serve` | `irlingo --add-device stue serve://irlingo-pi4.local` | the token: `sudo cat /etc/irlingo/token` on the Pi |
| A Pi over SSH | `irlingo --add-device stue ssh://pi@irlingo-pi4.local` | nothing: it makes a key of its own, and prints the line to add to `~/.ssh/authorized_keys` on the Pi |
| An ESPHome device | `irlingo --add-device blaster esphome://ir-blaster.local` | the encryption key: `api: encryption: key:` in the device's ESPHome configuration |

- **The Pi's certificate** (with `serve://`) or **SSH host key** is kept at
  the first connection, as Home Assistant keeps it, and every later connection
  is refused if it changes. `irlingo --add-device` prints the certificate's
  fingerprint: compare it with `sudo irlingo --fingerprint` on the Pi.
- **The SSH key** irlingo makes may only run irlingo's send and receive
  commands on the Pi (`command="irlingo --ssh"`), like Home Assistant's.
- **An ESPHome device with several emitters or receivers**: name the one to
  use after the host, e.g. `esphome://ir-blaster.local/ir_emitter_strong`.
  `irlingo --add-device` lists them. A device without an encryption key is
  added only with `--insecure`, since everything then crosses the network in
  clear text.
- **Ports** other than the defaults (8237 for `irlingo --serve`, 22 for SSH,
  6053 for ESPHome) go after the host: `serve://192.168.1.20:8300`.

`irlingo --devices` lists the devices added, and `irlingo --remove-device NAME`
forgets one and its key.

### Where irlingo keeps them

The devices are in `devices.json` in irlingo's folder: `~/.config/irlingo/` on
Linux and macOS (or `$XDG_CONFIG_HOME/irlingo/`), `%APPDATA%\irlingo\` on
Windows. The tokens and keys go in the system's keyring (macOS Keychain,
Windows Credential Manager, the Secret Service of GNOME or KDE) when there is
one; otherwise into `devices.json`, which only your user can read. Your
recorded remotes are in `remotes/` in the same folder.

## Use it

Give the device with `--device` (or `-d`), by its name or its URL:

```
irlingo --list | grep -i sony
irlingo --remote sony/RM-ED011 --help
irlingo --device stue --remote sony/RM-ED011 --feature key=KEY_POWER
irlingo --device stue --remote hvac_panasonic --feature mode=COOL --feature temperature=22
irlingo --device stue --send-raw 38000 9000,-4500,560,-560,560
irlingo --device stue --receive
irlingo --device blaster --identify
irlingo --device blaster --record generic/my_tv --feature key=KEY_POWER,KEY_MUTE
irlingo --share generic/my_tv
```

An ESPHome device without a key can be given by its URL alone, with
`--device esphome://HOST`; a Pi needs `--add-device` first, for its token or
key.

- **`--receive`** prints every code received, one JSON line each, with the
  carrier when the device measures it: a Pi with a TSMP receiver, or irlingo's
  [ESP32 firmware](recording.md) with its carrier sensors.
- **`--identify`** and **`--record`** work as on the Pi, see
  [Recording a remote](recording.md#path-2-raspberry-pi): `--record` offers to
  send a key through the device at the end, to try the remote.
- **Without `--device`**, `--remote`, `--send-raw` and `--receive` use this
  computer's own infrared devices, which only a Linux computer with irlingo's
  package has; elsewhere irlingo asks for a device.

## Troubleshooting

| Message | What to do |
|---------|------------|
| `this needs the Python package aiohttp` (or asyncssh, aioesphomeapi, zeroconf) | install irlingo with pipx, which brings them, or install the package named |
| `the certificate ... is not the one kept at the first connection` | the Pi made a new certificate, or another computer answers: if you deleted `/etc/irlingo/serve.crt` on the Pi, remove the device and add it again |
| `cannot connect to the ESPHome device ...: Connection requires encryption` | add the device with its encryption key |
| `has no infrared emitter named ...` | the message lists the device's emitters; give one of them after the host |
| `no device named ...` | `irlingo --devices` lists the names; add the device with `--add-device` |
| `.local` names aren't found | give the device's IP address instead, e.g. `serve://192.168.1.20` |
