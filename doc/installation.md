# Installation

This guide installs the `irlingo` command on a Raspberry Pi. On Windows, macOS
or another Linux computer, through a Pi or an ESPHome device on the network,
`pipx install irlingo` installs it, see
[The irlingo command on Windows, macOS and Linux](cli-remote-devices.md). For a common microcontroller see
[irlingo on ESPHome](esphome.md), for Home Assistant
[irlingo in Home Assistant](home-assistant.md), and to choose between them
[Getting started](getting-started.md).

- [Hardware](#hardware)
- [How irlingo sends](#how-irlingo-sends)
- [Installing a release package](#installing-a-release-package)
- [Enabling the kernel IR transmitter](#enabling-the-kernel-ir-transmitter)
- [Checking the installation](#checking-the-installation)
- [Building from source](#building-from-source)
- [Cross compiling](#cross-compiling)
- [Where things are installed](#where-things-are-installed)
- [Uninstalling](#uninstalling)
- [Upgrading to 4.0](#upgrading-to-40)
- [Upgrading to 3.7.0](#upgrading-to-370)
- [Upgrading to 3.6.0, 3.6.1 and 3.6.2](#upgrading-to-360-361-and-362)
- [Upgrading to 3.4.0 and 3.5.0](#upgrading-to-340-and-350)
- [Upgrading to 3.3.0 and 3.3.1](#upgrading-to-330-and-331)
- [Upgrading from PIIR 2.x](#upgrading-from-piir-2x)
- [Upgrading from PIIR 1.x](#upgrading-from-piir-1x)

## Hardware

irlingo runs on every Raspberry Pi model, from the Pi 1 and Zero to the Pi 5 and 500. Besides the Pi you need an IR LED connected to a GPIO pin. Either:

- use a ready-made board, e.g. the [ANAVI Infrared pHAT](https://anavi.technology/), which has its transmitter on GPIO 17, or
- build a small circuit yourself: an IR LED for 940 nm switched by a transistor, with three resistors. [Connecting an IR LED](hardware.md) has the circuit, the part values and the pins.

A GPIO pin cannot drive an IR LED brightly enough for more than about a metre, so a home-made circuit normally switches the LED with a transistor, powered from the 5 V pin.

The examples in this documentation use GPIO 17 (physical pin 11). Any free GPIO pin works; use its number wherever 17 appears.

## How irlingo sends

irlingo sends through the Linux kernel's IR transmitter driver, `gpio-ir-tx`, which appears as a LIRC device such as `/dev/lirc0`. The kernel times the carrier and the pulses itself, so the timing is accurate on every Pi model, the Pi 5 included, with no extra library. The GPIO pin of the LED is set by the overlay, see [Enabling the kernel IR transmitter](#enabling-the-kernel-ir-transmitter).

Until 3.x irlingo could also be built to switch the pin itself with libgpiod or pigpio; irlingo 4.0 removed both, see [Upgrading to 4.0](#upgrading-to-40).

## Installing a release package

Every [release](https://github.com/mortenmathiasen/irlingo/releases) has packages for the Raspberry Pi. The binaries are statically linked, so they run on any Raspberry Pi OS release.

| Package | Raspberry Pi models | Raspberry Pi OS |
|---------|---------------------|-----------------|
| `armv6` | Pi 1, Zero, Zero W, and every other model | 32-bit |
| `armv7` | Pi 2, 3, 4, 400, Zero 2 W | 32-bit |
| `aarch64` | Pi 3, 4, 400, 5, 500, Zero 2 W | 64-bit |

If you are unsure, run `dpkg --print-architecture` on the Pi: `arm64` needs the `aarch64` package, `armhf` needs `armv6` or `armv7` (`armv6` works on every model).

Download the package from the release page and install it, e.g. on a 64-bit Pi:
```
sudo apt install ./irlingo_4.2.0_aarch64.deb
```
Or, without `apt`, extract the tarball into `/`:
```
sudo tar -xzf irlingo-4.2.0-aarch64.tar.gz -C / --strip-components=1
```

The packages install `irlingo`, `irlingo-remotes` and irlingo's own remotes: the 303 air conditioner remotes, e.g. `panasonic/hvac_panasonic` or `daikin/hvac_daikin`. The more than 3000 other remotes, converted from the LIRC database and SmartIR's TVs, fans and lights, are not included; add the ones you need with `irlingo-remotes`, see [Managing remotes](remotes.md#adding-remotes-to-an-installation).

`apt` also installs Python 3, which `irlingo --record`, `--identify` and `--share` need; sending works without it. With the tarball, install it yourself if you record: `sudo apt install python3`.

Then enable the kernel IR transmitter.

## Enabling the kernel IR transmitter

irlingo needs the kernel's `gpio-ir-tx` driver. Add this line to `/boot/firmware/config.txt` (`/boot/config.txt` on Raspberry Pi OS releases before Bookworm), with the GPIO pin of your LED, and reboot:
```
dtoverlay=gpio-ir-tx,gpio_pin=17
```

After the reboot the transmitter is `/dev/lirc0`:
```
$ ls -l /dev/lirc*
crw-rw---- 1 root video 251, 0 Nov 21 10:00 /dev/lirc0
```

The pin is set by the overlay only; irlingo sends to the device, see [Choosing the transmitter](usage.md#choosing-the-transmitter).

**Permissions.** The user running irlingo must be allowed to write to the device. Either run irlingo with `sudo`, or add your user to the group owning the device (shown by `ls -l`, often `video`) and log in again:
```
sudo usermod -aG video $USER
```

**More than one IR device.** If an IR receiver overlay (`gpio-ir`) is enabled too, the transmitter may be `/dev/lirc1` instead. The numbering depends on which driver registers first, so it can differ from what a HAT's manual says. Check which device is the transmitter with `ir-ctl --features --device=/dev/lirc0` and `--device=/dev/lirc1` from the `v4l-utils` package: the transmitter lists sending. Give it to irlingo for every remote:
```
irlingo --transmitter /dev/lirc1 --remote sony/RM-ED011 --feature key=KEY_POWER
```
or set `IRLINGO_TRANSMITTER=/dev/lirc1`, see [Choosing the transmitter](usage.md#choosing-the-transmitter).

## Checking the installation

```
irlingo --help                                  # shows the usage and how many remotes are installed
irlingo --remote hvac_panasonic --help          # lists the features of a remote
sudo irlingo --remote hvac_panasonic --feature temperature=21 --verbose=DEBUG
```

A successful transmission prints nothing (add `--verbose=INFO` or `DEBUG` to see what is sent) and exits with status 0. To see that the LED actually lights, look at it through a phone camera while sending: most phone cameras show IR light as a faint purple flash. See [Troubleshooting](troubleshooting.md) if nothing happens.

## Building from source

Install the compiler and CMake:
```
sudo apt update
sudo apt install -y cmake build-essential
```

Get the source, either the latest release:
```
curl -s https://api.github.com/repos/mortenmathiasen/irlingo/releases/latest | sed -n 's/.*tarball_url":\s"\(.*\)".*/\1 -O irlingo.tar/p' | xargs wget
mkdir irlingo
tar xf irlingo.tar -C ./irlingo
mv ./irlingo/*/* ./irlingo
cd irlingo
```
or the development version:
```
git clone https://github.com/mortenmathiasen/irlingo.git
cd irlingo
```

Compile and install:
```
cmake -B build
cmake --build build
sudo cmake --install build
```

### Build options

Give options to the first `cmake` command, e.g. `cmake -B build -DIRLINGO_REMOTES=native`.

| Option | Values | Default |
|--------|--------|---------|
| `IRLINGO_LIRC_DEVICE` | the LIRC device irlingo sends through when `--transmitter` is not given | `/dev/lirc0` |
| `IRLINGO_REMOTES` | remotes `cmake --install` installs: `all`, `native` (irlingo's own), `none`, or manufacturers, remotes and patterns separated by semicolons, e.g. `"native;sony;lg/AKB*"` | `all` |
| `CMAKE_INSTALL_PREFIX` | installation directory | `/usr/local` |
| `IRLINGO_STATIC` | `ON` links statically, so the binary does not depend on the C library version of the target | `OFF` |
| `IRLINGO_COVERAGE` | `ON` builds with coverage measurement, see [Development](development.md) | `OFF` |

## Cross compiling

You can build irlingo on a faster Linux machine and copy it to the Pi. Toolchain files are in `cmake/`:

| Target | Toolchain file | Compiler package |
|--------|----------------|------------------|
| 64-bit Raspberry Pi OS | `cmake/toolchain-rpi-aarch64.cmake` | `gcc-aarch64-linux-gnu` |
| 32-bit, Pi 2 and newer (ARMv7) | `cmake/toolchain-rpi-armhf.cmake` | `gcc-arm-linux-gnueabihf` |
| 32-bit, every Pi including Pi 1 and Zero (ARMv6) | `cmake/toolchain-rpi-armv6.cmake` | `gcc-arm-linux-gnueabi` |

For example, for 64-bit:
```
sudo apt install -y gcc-aarch64-linux-gnu
cmake -B build-rpi -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-rpi-aarch64.cmake
cmake --build build-rpi
```

irlingo needs nothing besides the compiler; the ARMv6 toolchain links statically, as Raspberry Pi OS has no libraries for it.

Copy `build-rpi/irlingo` to the Pi, and the remotes you need from `conf/remotes/` to `/usr/local/share/irlingo/conf/remotes/`. Or build packages: configure with `-DCMAKE_INSTALL_PREFIX=/usr -DIRLINGO_STATIC=ON`, build, and run `cpack` in the build directory to get a `.deb` and a `.tar.gz`.

## Where things are installed

With the default prefix `/usr/local` (the packages use `/usr`):

| Path | Contents |
|------|----------|
| `/usr/local/bin/irlingo` | the command |
| `/usr/local/bin/irlingo-remotes` | adds and removes remotes, see [Managing remotes](remotes.md) |
| `/usr/local/share/irlingo/python/` | the Python code of `--record`, `--identify` and `--share` |
| `~/.config/irlingo/remotes/` | the remotes you recorded with `irlingo --record` |
| `/usr/local/share/irlingo/conf/remotes/` | the installed remotes, one directory per manufacturer |
| `/usr/local/share/doc/irlingo/` | the README, the license and this documentation (`doc/`) |
| `/var/lib/irlingo/toggle-state` or `~/.local/state/irlingo/toggle-state` | toggle state of RC5/RC6 style remotes, see [Usage](usage.md#remotes-with-a-toggle-bit) |

## Uninstalling

A package: `sudo apt remove irlingo`. A build from source: `cmake --install` writes the list of installed files to `build/install_manifest.txt`, so
```
xargs sudo rm -f < build/install_manifest.txt
```
removes them. Remove the overlay line from `/boot/firmware/config.txt` if you no longer need the transmitter.

## Upgrading to 4.0

Release packages already sent through the kernel IR driver, so with them nothing changes. What changed:

- **gpiod and pigpio are gone.** irlingo sends only through the kernel's `gpio-ir-tx` driver. If you built irlingo with `-DIRLINGO_GPIO_BACKEND=gpiod` or `pigpio`, add the overlay once, with your LED's pin, as in [Enabling the kernel IR transmitter](#enabling-the-kernel-ir-transmitter), reboot, and build without the option. `--transmitter` now takes only a LIRC device such as `/dev/lirc1`; a pin number stops irlingo with a message pointing to the overlay.
- **`"transmitter"` in remote files is ignored**, with a warning, as 3.7.0 announced. Give the device with `--transmitter` or `IRLINGO_TRANSMITTER` instead.

## Upgrading to 3.7.0

Install the new package as above, over the old one. The remotes send the same
codes as before, but no longer say which transmitter to use: the new option
`--transmitter`, or `IRLINGO_TRANSMITTER`, sets it for the installation, see
[Choosing the transmitter](usage.md#choosing-the-transmitter).

- With the default, `/dev/lirc0`, nothing changes.
- If you set `"transmitter"` in remote files of your own, e.g.
  `{"device": "/dev/lirc1"}` or another `outpin`, 3.7.0 still uses it, with a
  warning. Give the value with `--transmitter` or `IRLINGO_TRANSMITTER` instead
  and delete `"transmitter"` from the files: irlingo 4.0 ignores it.
- `tools/ir2irlingo.py` no longer has the `--outpin` option.

## Upgrading to 3.6.0, 3.6.1 and 3.6.2

Install the new package as above, over the old one. The `irlingo` command and
its options are unchanged, and the remotes in the package send the same codes
as before. 3.6.1 and 3.6.2 change only the documentation; upgrading from
3.6.0 to them changes nothing on the Pi.

irlingo has no plugins any more. A remote file of your own that names
`"plugin": "hvac_panasonic"`, or a copy of `hvac_panasonic.json` from PIIR 1.x
without a `checksums` setting, now sends a wrong checksum. Use the shipped
`panasonic/hvac_panasonic` instead, or copy its `checksums` into your file (see
[checksums](remote-format.md#checksums)).

## Upgrading to 3.4.0 and 3.5.0

Install the new package as above, over the old one. It installs every remote,
so remotes you added with `irlingo-remotes add` are now part of the package,
and you need not add any again. The `irlingo` command, its options and the
remote file format are unchanged, and nothing needs to be configured again.
3.5.0 adds the [Home Assistant integration](home-assistant.md); upgrading from
3.4.0 to it changes nothing on the Pi.

## Upgrading to 3.3.0 and 3.3.1

Install the new package as above, over the old one. It adds the 44 new air
conditioner remotes, so 47 `hvac_*` remotes are installed, e.g.
`daikin/hvac_daikin` (see [Usage](usage.md#setting-an-air-conditioner)).
The `irlingo` command, its options and the remote file format are unchanged,
and nothing needs to be configured again. 3.3.1 changes only the
documentation; upgrading from 3.3.0 to it changes nothing on the Pi.

## Upgrading from PIIR 2.x

irlingo 3.0.0 is PIIR under a new name. Remote files and command line options are unchanged; the names of everything else changed, without aliases for the old ones:

| PIIR 2.x | irlingo 3.0 |
|----------|-------------|
| `piir`, `piir-remotes` | `irlingo`, `irlingo-remotes` |
| package `piir` | package `irlingo`; installing the `.deb` removes the `piir` package |
| `/usr/share/piir/conf/remotes/` (`/usr/local/...` when built from source) | `/usr/share/irlingo/conf/remotes/` |
| `/var/lib/piir/toggle-state`, `~/.local/state/piir/toggle-state` | `/var/lib/irlingo/toggle-state`, `~/.local/state/irlingo/toggle-state` |
| `PIIR_STATE_DIR` | `IRLINGO_STATE_DIR` |
| `~/.cache/piir` | `~/.cache/irlingo` |
| build options `PIIR_GPIO_BACKEND`, `PIIR_REMOTES`, `PIIR_STATIC`, `PIIR_COVERAGE` | `IRLINGO_GPIO_BACKEND`, `IRLINGO_REMOTES`, `IRLINGO_STATIC`, `IRLINGO_COVERAGE` |
| `tools/lirc2piir.py`, `tools/ir2piir.py` | `tools/lirc2irlingo.py`, `tools/ir2irlingo.py` |
| `github.com/mortenmathiasen/piir` | `github.com/mortenmathiasen/irlingo` (the old address redirects) |

To upgrade:

1. Install the irlingo package as described above. With the tarball, also delete `/usr/bin/piir`, `/usr/bin/piir-remotes` and `/usr/share/piir` (`/usr/local/...` when built from source).
2. Add the LIRC remotes you used again, e.g. `sudo irlingo-remotes add sony`, and copy remotes of your own from the old remote directory to the new one. Remotes added with `piir-remotes` stay in the old directory after the `piir` package is removed; delete it afterwards.
3. Keep the toggle state of RC5/RC6 style remotes, if you like: `sudo mv /var/lib/piir /var/lib/irlingo`, and `mv ~/.local/state/piir ~/.local/state/irlingo` for each user. Without it, those remotes simply start from the first press again.
4. Replace `piir` with `irlingo`, and `PIIR_STATE_DIR` with `IRLINGO_STATE_DIR`, in your scripts, crontabs, systemd units, Home Assistant or Node-RED configuration and sudoers rules.

## Upgrading from PIIR 1.x

The command line options of PIIR 1.x still work, and so do its remote files, except for Panasonic air conditioners (see Plugins below). What changed:

- **Build system.** CMake instead of autotools: `./autogen.sh && ./configure && make && sudo make install` becomes `cmake -B build && cmake --build build && sudo cmake --install build`. The default prefix is still `/usr/local`.
- **Transmitter.** PIIR 1.x always used pigpio. PIIR 2 uses the kernel IR driver, which needs the `dtoverlay=gpio-ir-tx,gpio_pin=17` line (see [above](#enabling-the-kernel-ir-transmitter)) and does not use a pin number. Without the overlay irlingo stops with `Cannot open /dev/lirc0`. irlingo 4.0 no longer supports pigpio.
- **Exit codes and output.** After errors and `--help`, PIIR 1.x aborted (exit status 134); PIIR 2 exits with 1. The `gpioWaveTxSend OK` line is gone.
- **Remote locations.** Remotes are in manufacturer directories, e.g. `conf/remotes/panasonic/hvac_panasonic.json`. Your own remotes directly in `conf/remotes/` are still found, and `--remote hvac_panasonic` still works.
- **Plugins.** irlingo has no plugins. PIIR 1.x added the Panasonic checksum to remote files whose name contained `hvac_panasonic`; irlingo computes it with a [`checksums`](remote-format.md#checksums) entry in the remote file. Use the shipped `panasonic/hvac_panasonic`, or copy its `checksums` into your own file.
- **Codes sent.** PIIR 1.x applied only the last `--feature`; PIIR 2 applies all of them, in the order of the remote file. For `hvac_panasonic`, `mode=FAN` now sends the fixed 27 degrees, and `option=QUIET`, `option=8` and `option=10` override the fan speed and mode, as the original remote does.
