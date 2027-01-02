# irlingo

[![CI](https://github.com/mortenmathiasen/irlingo/actions/workflows/ci.yml/badge.svg)](https://github.com/mortenmathiasen/irlingo/actions/workflows/ci.yml) [![Remotes](https://img.shields.io/endpoint?url=https%3A%2F%2Fmortenmathiasen.github.io%2Firlingo%2Fbadge.json)](https://mortenmathiasen.github.io/irlingo/) [![Release](https://img.shields.io/github/v/release/mortenmathiasen/irlingo?label=release&color=41BDF5)](https://github.com/mortenmathiasen/irlingo/releases/latest) [![PyPI](https://img.shields.io/pypi/v/irlingo?label=pypi&color=41BDF5)](https://pypi.org/project/irlingo/) [![Downloads](https://img.shields.io/github/downloads/mortenmathiasen/irlingo/total?label=downloads&color=41BDF5)](https://github.com/mortenmathiasen/irlingo/releases) [![Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-ff5e5b?logo=kofi&logoColor=white)](https://ko-fi.com/mortenmathiasen)

irlingo sends infrared signals the way remote controls do: to TVs, receivers, air conditioners, heat pumps, candles and anything else with an IR receiver. It comes with more than 3500 remotes, 353 of them for air conditioners and heat pumps, and builds the code for any key or setting, e.g. *heat, 21 °C, fan auto*, including the long codes of air conditioners. The same remotes and the same encoder run in four places, and send the same code in each:

- **[Home Assistant](#home-assistant-install-from-the-marketplace)**: an integration from the Marketplace. Air conditioners become thermostats, other remotes get a button per key, sent through any infrared emitter Home Assistant has.
- **[ESPHome](#esphome-remotes-on-the-microcontroller-itself)**: a component that puts the remotes on the microcontroller itself, which then works on its own, with Home Assistant or with openHAB.
- **[openHAB](#openhab-through-esphome)**: through openHAB's ESPHome binding, straight to the microcontroller, without Home Assistant.
- **[The irlingo CLI](#the-irlingo-cli-on-a-raspberry-pi)**: a command-line interface (CLI) for scripts, cron and Node-RED: on a Raspberry Pi with its own IR LED and receivers, or on [Windows, macOS and Linux](doc/cli-remote-devices.md) through a Pi or an ESPHome device on the network.

**Is your remote there?** Search the remotes by manufacturer, model or type of device on the [irlingo website](https://mortenmathiasen.github.io/irlingo/), where each remote has a page with its keys and how to send it.

![A living room where an IR emitter on the coffee table controls the TV, stereo, streaming box, candles, light, curtains, fan and air conditioner, all from a tablet](https://github.com/mortenmathiasen/irlingo/blob/master/doc/irlingo-home.png?raw=true)

## What's new in 4.3

- **IRremoteESP8266's air conditioners in irlingo**: 51 remotes derived from [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) 2.9.0, the library Tasmota and many Arduino sketches use, 11 of them for brands irlingo had no remote of: Airwell, Amcor, Bosch, Ecoclim, Eurom, Goodweather, Mirage, Neoclima, Rhoss, Transcold and Truma. 25 more of its protocols send what another irlingo remote sends. Find yours by the library's protocol name, the `Vendor` of Tasmota's `IRhvac`, in [IRremoteESP8266's air conditioners in irlingo](doc/irremoteesp8266-codes.md).
- **Toggle buttons in Home Assistant**: an air conditioner's button that switches a setting on or off, e.g. Coolix's swing or Toshiba's turbo, is a button entity that sends the thermostat's settings and the button, as the real remote does. See [Toggle buttons](doc/home-assistant.md#toggle-buttons).
- **Tasmota as an emitter**: a Tasmota device with an IR LED can send irlingo's codes through Home Assistant's MQTT infrared emitter; not tested yet, see [Tasmota](doc/home-assistant.md#tasmota).
- **ir2irlingo derives more remotes**: codes selected by several settings together, e.g. a button sent after the settings, and more checksums (counts of set bits, sums of nibbles in a byte).
- 4.3.1: upgrading the Raspberry Pi package restarts a running `irlingo-serve`, so Home Assistant's Pi gets the new version without a reboot.
- **Upgrading from 4.2**: nothing to change.

All releases and their changes: [releases](https://github.com/mortenmathiasen/irlingo/releases).

## Getting started

Something with an IR LED has to be within sight of the device, usually in the same room. Choose the hardware first, then the software that drives it; [Getting started](doc/getting-started.md) compares them in detail.

### 1. Hardware

| Hardware | What it is | Emits | Records | Software |
|----------|------------|-------|---------|----------|
| **A microcontroller with ESPHome** | A board for a few euros with an IR LED, on Wi-Fi, placed anywhere with a USB supply: an ESP32 or ESP8266 (both tested), an ESP32-S2, -S3, -C2, -C3, -C5, -C6, -C61, -H2 or -P4, or an RP2040, see [Supported chips](doc/esphome.md#supported-chips) and [Connecting an IR LED](doc/hardware.md#common-microcontrollers).<br>**No soldering:** a cheap Tuya Wi-Fi IR blaster ("AI Universal remote", "Smart IR", BK7231N) has its IR LEDs and USB supply in a finished case, and is flashed with ESPHome over Wi-Fi, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md). | yes | yes, with an IR receiver module (built into the Tuya IR blaster), see [Recording a remote](doc/recording.md) | ESPHome, Home Assistant, openHAB, the irlingo CLI on any computer |
| **A Raspberry Pi** | An IR LED on a GPIO pin, sent by the kernel's IR transmitter, see [Connecting an IR LED](doc/hardware.md#raspberry-pi); or a Pi that is already near the device.<br>**No soldering:** the [ANAVI Infrared pHAT](https://anavi.technology/) plugs onto the Pi's header with its IR LEDs, on GPIO 17 as irlingo expects, and an IR receiver for recording, see [Connecting an IR LED](doc/hardware.md#parts). | yes | yes, with an IR receiver and `irlingo --record`, and the carrier too with a TSMP receiver, see [Recording on a Raspberry Pi](doc/recording.md#path-2-raspberry-pi) | the irlingo CLI |
| **An emitter Home Assistant already has** | E.g. a Broadlink: Home Assistant sends through it, with no new hardware, see [Other emitters](doc/home-assistant.md#other-emitters). | yes | no: a Broadlink learns codes only for itself, not for irlingo | Home Assistant |

### 2. Software

| Software | Runs on | Best when |
|----------|---------|-----------|
| [The irlingo CLI](#the-irlingo-cli-on-a-raspberry-pi) | a Raspberry Pi with an IR LED; or [Windows, macOS or Linux](doc/cli-remote-devices.md), through a Pi or an ESPHome device on the network | scripts, cron, Node-RED and other software call it to send, receive and record remotes |
| [ESPHome](#esphome-remotes-on-the-microcontroller-itself) | a microcontroller | the device must also work on its own: schedules, push buttons, a web page, MQTT, or when the network is down |
| [Home Assistant](#home-assistant-install-from-the-marketplace) | Home Assistant, with a microcontroller, a Broadlink or any emitter Home Assistant has | you use Home Assistant: the quickest setup, every remote added from the user interface, thermostat and remote cards on the dashboard |
| [openHAB](#openhab-through-esphome) | openHAB, with a microcontroller running ESPHome | you use openHAB: air conditioners as thermostats and keys as switches, without Home Assistant or an MQTT broker |

### The irlingo CLI on a Raspberry Pi

1. **An IR LED on the Pi**, see [Connecting an IR LED](doc/hardware.md#raspberry-pi).
2. **Install the package** for your Pi from the [latest release](https://github.com/mortenmathiasen/irlingo/releases/latest), e.g. on a 64-bit Pi (see [Installation](doc/installation.md) for which one):

   ```
   sudo apt install ./irlingo_4.3.1_aarch64.deb
   ```

3. **Enable the kernel IR transmitter** for the GPIO pin of the LED, and for recording the kernel IR receiver for each receiver's pin (e.g. a VS1838B on GPIO 18 and a TSMP on GPIO 27), then reboot:

   ```
   echo 'dtoverlay=gpio-ir-tx,gpio_pin=17' | sudo tee -a /boot/firmware/config.txt
   echo 'dtoverlay=gpio-ir,gpio_pin=18' | sudo tee -a /boot/firmware/config.txt   # IR receiver, optional
   echo 'dtoverlay=gpio-ir,gpio_pin=27' | sudo tee -a /boot/firmware/config.txt   # TSMP receiver, optional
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

### ESPHome: remotes on the microcontroller itself

1. **A common microcontroller with an IR LED**, see [Connecting an IR LED](doc/hardware.md#common-microcontrollers), or a Tuya IR blaster flashed with ESPHome, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md) (its IR LEDs are on `P7`, not `GPIO4`).
2. **Add irlingo and your remotes to its YAML**, e.g. an air conditioner as a climate entity:

   ```yaml
   external_components:
     - source: github://mortenmathiasen/irlingo@v4.3.1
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

   For recording remotes in Home Assistant, add an IR receiver module (e.g. a VS1838B on `GPIO27`) and make it Home Assistant's infrared receiver, optional, see [A receiver](doc/home-assistant.md#a-receiver):

   ```yaml
   remote_receiver:
     id: ir_rx
     pin:
       number: GPIO27
       inverted: true
       mode:
         input: true
         pullup: true

   infrared:
     - platform: ir_rf_proxy
       name: IR receiver
       receiver_frequency: 38kHz
       remote_receiver_id: ir_rx
   ```

3. **Install the firmware.** With Home Assistant, the climate entities and buttons show up through ESPHome; without it, see [Without Home Assistant](doc/esphome.md#without-home-assistant).

More in [irlingo on ESPHome](doc/esphome.md): buttons, automations and the supported chips.

### Home Assistant: install from the Marketplace

[![Open your Home Assistant instance and open irlingo in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mortenmathiasen&repository=irlingo&category=integration)

irlingo is in the default catalog of the Marketplace, which Home Assistant 2026.11 and newer have built in (formerly [HACS](https://hacs.xyz/), the Home Assistant Community Store).

1. **An infrared emitter.** Install irlingo's [ready-made firmware](https://mortenmathiasen.github.io/irlingo/install.html) on a Tuya IR blaster or an ESP32, with no configuration to write; use one Home Assistant already has, e.g. a Broadlink; flash a Tuya IR blaster with ESPHome, no soldering, see [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md); or set up a common microcontroller with an IR LED: [Connecting an IR LED](doc/hardware.md#common-microcontrollers), then [Setting up an infrared emitter](doc/home-assistant.md#setting-up-an-infrared-emitter).
2. **Install irlingo.** Click the *Open in the Marketplace* button above, or search for *irlingo* in the Marketplace; then *Download*, and restart Home Assistant.
3. **Add your remotes.** Click the button below, or go to Settings → Devices & services → Add integration → *irlingo*; then choose *Add a remote*, the manufacturer, the remote and the emitter. Air conditioners become climate entities, other remotes get a button per key.

   [![Open your Home Assistant instance and add irlingo.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=irlingo)

The buttons open your own Home Assistant; the first time, they ask for its address. More in [irlingo in Home Assistant](doc/home-assistant.md).

In Home Assistant, a heat pump becomes a thermostat and a TV a remote on the dashboard, both made by the integration's [dashboard card](doc/home-assistant.md#a-dashboard-card) and sent through a Tuya IR blaster:

![A thermostat card for a heat pump, set to heat at 10 °C, and a TV card with power, volume, input, home, channel and arrow buttons, on a Home Assistant dashboard](https://github.com/mortenmathiasen/irlingo/blob/master/doc/home-assistant-cards.png?raw=true)

### openHAB: through ESPHome

1. **Put irlingo and your remotes on a common microcontroller** with ESPHome, as above; [examples/esphome-openhab.yaml](doc/examples/esphome-openhab.yaml) is ready to change and install.
2. **Install the ESPHome binding** from openHAB's community marketplace. It connects directly to the device, without Home Assistant or an MQTT broker.
3. **Accept the device in the inbox.** Air conditioners get channels for mode, temperature and fan speed, other remotes a switch per key.

More in [irlingo with openHAB](doc/openhab.md): items, a sitemap, a rule, and MQTT as the alternative.

### And also

- **The device is in another place**, e.g. a summer house: a common microcontroller there connects home through WireGuard, see [A microcontroller in another place](doc/remote-location.md).
- **Your remote is not included**: convert a LIRC file or record your remote, see [Managing remotes](doc/remotes.md) and [Recording a remote](doc/recording.md), and [share it](doc/recording.md#sharing-a-recorded-remote) so that others can use it too.

## Documentation

The [documentation](doc/README.md) has a guide for each step:

* [Getting started](doc/getting-started.md): choosing the hardware (a common microcontroller or a Raspberry Pi) and what controls it (Home Assistant or not), then where to install
* [Installation](doc/installation.md): the CLI on a Raspberry Pi: packages, enabling the IR transmitter, building from source, cross compiling, upgrading
* [Connecting an IR LED](doc/hardware.md): circuits, parts and pins for a Raspberry Pi or a common microcontroller
* [irlingo on ESPHome](doc/esphome.md): sending irlingo remotes from an ESP32, ESP32-S2, -S3, -C2, -C3, -C5, -C6, -C61, -H2 or -P4, an ESP8266, an RP2040, or a Tuya IR blaster (BK7231N)
* [irlingo in Home Assistant](doc/home-assistant.md): the Home Assistant integration, through any infrared emitter, and which to choose
* [irlingo compared with SmartIR](doc/smartir.md): built codes or recorded ones, and which suits you
* [SmartIR's code files in irlingo](doc/smartir-codes.md): the irlingo remote of each SmartIR code file
* [ESPHome's air conditioners in irlingo](doc/esphome-codes.md): the irlingo remote of each of ESPHome's IR climate platforms and heatpumpir protocols
* [IRremoteESP8266's air conditioners in irlingo](doc/irremoteesp8266-codes.md): the irlingo remote of each of IRremoteESP8266's air conditioner protocols, as Tasmota's IRhvac names them
* [irlingo with openHAB](doc/openhab.md): irlingo's remotes in openHAB, through ESPHome, without Home Assistant
* [A Tuya IR blaster as emitter](doc/tuya-ir-blaster.md): a Tuya "AI Universal remote" flashed with ESPHome over Wi-Fi, no soldering
* [A microcontroller in another place](doc/remote-location.md): a microcontroller on another network, e.g. a summer house, through WireGuard
* [Usage](doc/usage.md): finding a remote, sending keys and air conditioner settings
* [The irlingo command on Windows, macOS and Linux](doc/cli-remote-devices.md): `pipx install irlingo`, and sending, receiving and recording through a Pi or an ESPHome device on the network
* [Managing remotes](doc/remotes.md): adding remotes, converting LIRC files, deriving remotes from recordings
* [Recording a remote](doc/recording.md): recording a remote's buttons, carrier frequency and duty cycle with an ESP32 and two IR receivers
* [Remote file format](doc/remote-format.md): every setting of a remote, with a worked example
* [Integration](doc/integration.md): scripts, cron, Home Assistant, Node-RED
* [Troubleshooting](doc/troubleshooting.md): error messages and what to do
* [Development](doc/development.md): building, tests, coverage and releases
* [API reference](https://mortenmathiasen.github.io/irlingo/api/): the C and C++ code, generated by Doxygen

## Contributing

Contributions are welcome: remotes, confirmed devices, more transmitters and fixes. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report problems and submit pull requests, and [Development](doc/development.md) for how to build and test irlingo. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md); report security issues as described in [SECURITY.md](SECURITY.md).

## Support irlingo

irlingo is free and made in my spare time. If it saved you a remote or some soldering, you can buy me a coffee by card on Ko-fi. It helps pay for IR hardware to test with.

[![Support irlingo on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-ff5e5b?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/mortenmathiasen)

Just as welcome: star the repository, or [contribute a recording](doc/recording.md) of a remote that is missing.

## Versioning

We use [SemVer](http://semver.org/) for versioning. For the versions available, see the [tags on this repository](https://github.com/mortenmathiasen/irlingo/tags).

## Authors

* **Morten Mathiasen** - *Initial work* - [repositories](https://github.com/mortenmathiasen)

See also the list of [contributors](https://github.com/mortenmathiasen/irlingo/graphs/contributors) who participated in this project.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details

## Acknowledgments

* Thanks to Leon (https://anavi.technology/) for hardware and encouragement
* The remotes converted from [SmartIR](https://github.com/smartHomeHub/SmartIR)'s code files (MIT license, see [conf/remotes/LICENSE-SmartIR.txt](conf/remotes/LICENSE-SmartIR.txt)), by its many contributors
