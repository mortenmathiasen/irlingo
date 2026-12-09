# irlingo

[![CI](https://github.com/mortenmathiasen/irlingo/actions/workflows/ci.yml/badge.svg)](https://github.com/mortenmathiasen/irlingo/actions/workflows/ci.yml)

irlingo (formerly PIIR) sends infrared signals like remote controls do, to TVs, receivers, air conditioners, heat pumps and anything else with an IR receiver. It comes with more than 3000 remotes, 47 of them for air conditioners and heat pumps, and supports any signal, including long air conditioner codes. The same remotes and encoder run as:

- **a Home Assistant integration**, installed from HACS, sending through an ESP32, a Broadlink or any other infrared emitter Home Assistant has,
- **an ESPHome component** on an ESP32 or a Tuya IR blaster, with or without Home Assistant,
- **a command line tool** on a Raspberry Pi, for scripts, cron and other software.

![A living room where an IR emitter on the coffee table controls the TV, stereo, streaming box, candles, light, curtains, fan and air conditioner, all from a tablet](https://github.com/mortenmathiasen/irlingo/blob/master/doc/irlingo-home.png?raw=true)

## What's new in 3.9.1

- **Photos of remotes**: a remote can have a photo of the remote control next to it, e.g. `conf/remotes/generic/led_candles_4.jpg`, to compare with your own before trying the buttons, see [Photos of remotes](doc/remotes.md#photos-of-remotes).
- **Share the remotes you record**: paste what `tools/ircapture.py` recorded into the *Share a recorded remote* issue form, no git needed, or open a pull request, see [Sharing a recorded remote](doc/recording.md#sharing-a-recorded-remote) and [CONTRIBUTING.md](CONTRIBUTING.md).

3.9.0 added:

- **A remote for an LED calendar candle**, `generic/led_calendar_candle`, recorded with `tools/ircapture.py`: on, off, +, − and timer. Its + and − send the same codes as OFF 2 and OFF 3 of `generic/led_candles_4`, see [Recording a remote](doc/recording.md#making-the-remote).
- **Remotes confirmed on devices**: which remote works for a device whose model is not in a remote's name, e.g. `sony/RM-ED011` for the Sony TV KDL-55W805B, `sony/RM-AAU014` for the Sony receiver STR-DH510, and both LED candle remotes, see [Remotes confirmed on devices](doc/remotes.md#remotes-confirmed-on-devices).

3.8.0 added recording:

- **Record your own remote**: an ESP32 with two IR receivers, a VS1838B for the code and a TSMP58000 (or TSMP98000) for the carrier, records a remote's buttons with `tools/ircapture.py`, including the carrier frequency and duty cycle; ir2irlingo turns the recording into a remote, see [Recording a remote](doc/recording.md).
- **A remote for LED candles**, `generic/led_candles_4`, recorded this way: on and off for each of four candles, for all of them, and a timer.

3.7.0 made the transmitter part of the installation:

- **The transmitter belongs to the installation**: the new option `--transmitter`, or `IRLINGO_TRANSMITTER`, says where to send, e.g. `/dev/lirc1` when an IR receiver overlay took `/dev/lirc0`, or another GPIO pin for the `gpiod` and `pigpio` backends, see [Choosing the transmitter](doc/usage.md#choosing-the-transmitter). The remotes no longer carry `"transmitter": {"outpin": 17}`; one in a remote file of your own still works, with a warning, see [Upgrading to 3.7.0](doc/installation.md#upgrading-to-370).

3.6.0 removed the `plugin` setting: your own Panasonic remote files from PIIR 1.x need a [`checksums`](doc/remote-format.md#checksums) entry, see [Upgrading to 3.6.0, 3.6.1 and 3.6.2](doc/installation.md#upgrading-to-360-361-and-362).

Earlier releases and all changes: [releases](https://github.com/mortenmathiasen/irlingo/releases).

## Getting started

Choose how to send. Each way needs something with an IR LED within sight of the device, usually in the same room; [Getting started](doc/getting-started.md) compares them in detail.

> **The easy emitter, no soldering:** a cheap Tuya Wi-Fi IR blaster, sold as "AI Universal remote" or "Smart IR", comes in a finished case with its IR LEDs and USB supply. It can be flashed with ESPHome over Wi-Fi and then works like an ESP32 for both Home Assistant and ESPHome, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md).

| Way | Hardware | Best when |
|-----|----------|-----------|
| [Home Assistant, from HACS](#home-assistant-install-from-hacs) | an ESP32, a Tuya IR blaster, a Broadlink or any emitter Home Assistant has | you use Home Assistant: the quickest setup, every remote available from the user interface |
| [ESPHome](#esphome-remotes-on-the-esp32-itself) | an ESP32 or a Tuya IR blaster | the ESP32 must also work on its own, with or without Home Assistant |
| [Raspberry Pi](#raspberry-pi-the-irlingo-command) | a Raspberry Pi | scripts, cron, Node-RED and other software |

### Home Assistant: install from HACS

[![Open your Home Assistant instance and open irlingo in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mortenmathiasen&repository=irlingo&category=integration)

irlingo is in the default catalog of [HACS](https://hacs.xyz/), which Home Assistant 2026.11 and newer have built in as the Marketplace.

1. **An infrared emitter.** Use one Home Assistant already has, e.g. a Broadlink; flash a Tuya IR blaster with ESPHome, no soldering, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md); or set up an ESP32 with an IR LED: [Connecting an IR LED](doc/hardware.md#esp32-and-other-esphome-chips), then [Setting up an infrared emitter](doc/home-assistant.md#setting-up-an-infrared-emitter).
2. **Install irlingo.** Search for *irlingo* in HACS, download it and restart Home Assistant.
3. **Add your remotes.** Settings → Devices & services → Add integration → *irlingo*, then choose the manufacturer, the remote and the emitter. Air conditioners become climate entities, other remotes get a button per key.

More in [irlingo in Home Assistant](doc/home-assistant.md).

### ESPHome: remotes on the ESP32 itself

1. **An ESP32 with an IR LED**, see [Connecting an IR LED](doc/hardware.md#esp32-and-other-esphome-chips), or a Tuya IR blaster flashed with ESPHome, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md) (its IR LEDs are on `P7`, not `GPIO4`).
2. **Add irlingo and your remotes to its YAML**, e.g. an air conditioner as a climate entity:

   ```yaml
   external_components:
     - source: github://mortenmathiasen/irlingo@v3.9.1
       components: [irlingo]

   remote_transmitter:
     id: ir_tx
     pin: GPIO4
     carrier_duty_percent: 50%

   irlingo:
     - id: aircon
       remote: panasonic/hvac_panasonic

   climate:
     - platform: irlingo
       remote_id: aircon
       name: Living room air conditioner
   ```

3. **Install the firmware.** With Home Assistant, the climate entities and buttons show up through ESPHome; without it, see [Without Home Assistant](doc/esphome.md#without-home-assistant).

More in [irlingo on ESPHome](doc/esphome.md): buttons, automations and the supported chips.

### Raspberry Pi: the irlingo command

1. **An IR LED on the Pi**, see [Connecting an IR LED](doc/hardware.md#raspberry-pi).
2. **Install the package** for your Pi from the [latest release](https://github.com/mortenmathiasen/irlingo/releases/latest), e.g. on a 64-bit Pi (see [Installation](doc/installation.md) for which one):

   ```
   sudo apt install ./irlingo_3.9.1_aarch64.deb
   ```

3. **Enable the kernel IR transmitter** for the GPIO pin of the LED and reboot:

   ```
   echo 'dtoverlay=gpio-ir-tx,gpio_pin=17' | sudo tee -a /boot/firmware/config.txt
   sudo reboot
   ```

4. **Find your remote and send:**

   ```
   irlingo --list | grep -i sony
   irlingo --remote sony/RM-ED011 --help
   sudo irlingo --remote sony/RM-ED011 --feature key=KEY_POWER
   sudo irlingo --remote hvac_panasonic --feature temperature=21 --feature mode=HEAT
   ```

More in [Usage](doc/usage.md) and [Integration](doc/integration.md) (scripts, cron, Node-RED). To build irlingo yourself or cross compile it, see [Building from source](doc/installation.md#building-from-source).

### And also

- **The device is in another place**, e.g. a summer house: an ESP32 there connects home through WireGuard, see [An ESP32 in another place](doc/remote-location.md).
- **Your remote is not included**: convert a LIRC file or record your remote, see [Managing remotes](doc/remotes.md) and [Recording a remote](doc/recording.md), and [share it](doc/recording.md#sharing-a-recorded-remote) so that others can use it too.

## Documentation

The [documentation](doc/README.md) has a guide for each step:

* [Getting started](doc/getting-started.md): choosing the hardware (ESP32, Tuya IR blaster or Raspberry Pi) and what controls it (Home Assistant or not), then where to install
* [Installation](doc/installation.md): the command line tool on a Raspberry Pi: packages, enabling the IR transmitter, building from source, cross compiling, upgrading
* [Connecting an IR LED](doc/hardware.md): circuits, parts and pins for a Raspberry Pi, an ESP32 or another ESPHome chip
* [irlingo on ESPHome](doc/esphome.md): sending irlingo remotes from an ESP32, ESP8266, RP2040 or a Tuya IR blaster (BK7231N)
* [irlingo in Home Assistant](doc/home-assistant.md): the Home Assistant integration, through any infrared emitter, and which to choose
* [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md): a Tuya "AI Universal remote" flashed with ESPHome over Wi-Fi, no soldering
* [An ESP32 in another place](doc/remote-location.md): an ESP32 on another network, e.g. a summer house, through WireGuard
* [Usage](doc/usage.md): finding a remote, sending keys and air conditioner settings
* [Managing remotes](doc/remotes.md): adding remotes, converting LIRC files, deriving remotes from recordings
* [Recording a remote](doc/recording.md): recording a remote's buttons, carrier frequency and duty cycle with an ESP32 and two IR receivers
* [Remote file format](doc/remote-format.md): every setting of a remote, with a worked example
* [Integration](doc/integration.md): scripts, cron, Home Assistant, Node-RED
* [Troubleshooting](doc/troubleshooting.md): error messages and what to do
* [Development](doc/development.md): building, tests, coverage and releases
* [API reference](https://mortenmathiasen.github.io/irlingo/): the C and C++ code, generated by Doxygen

## Contributing

Contributions are welcome: remotes, confirmed devices, more transmitters and fixes. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report problems and submit pull requests, and [Development](doc/development.md) for how to build and test irlingo. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md); report security issues as described in [SECURITY.md](SECURITY.md).

## Versioning

We use [SemVer](http://semver.org/) for versioning. For the versions available, see the [tags on this repository](https://github.com/mortenmathiasen/irlingo/tags).

## Authors

* **Morten Mathiasen** - *Initial work* - [repositories](https://github.com/mortenmathiasen)

See also the list of [contributors](https://github.com/mortenmathiasen/irlingo/graphs/contributors) who participated in this project.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details

## Acknowledgments

* Thanks to Leon (https://anavi.technology/) for hardware and encouragement
