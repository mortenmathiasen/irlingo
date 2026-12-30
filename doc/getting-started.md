# Getting started

irlingo sends infrared codes like a remote control does: to TVs, receivers,
air conditioners, heat pumps and anything else with an IR receiver. It comes
with more than 3400 remotes, 303 of them for air conditioners and heat pumps,
and builds the code for any key or setting of a remote, e.g. *heat, 21 °C, fan
auto*. Search the remotes on the [irlingo website](https://mortenmathiasen.github.io/irlingo/).

The same remotes and the same encoder run in three places:

| | What it is | Runs on |
|-|------------|---------|
| **The `irlingo` command** | a command line tool, for scripts, cron, Node-RED and other software | a Raspberry Pi with an IR LED |
| **The ESPHome component** | the remotes built into a microcontroller's firmware, as climate entities, buttons and automations | an ESP32, ESP32-S2, -S3, -C2, -C3, -C5, -C6, -C61, -H2 or -P4, an ESP8266, an RP2040 with an IR LED, or a Tuya IR blaster (BK7231N), see [Supported chips](esphome.md#supported-chips) |
| **The Home Assistant integration** | the remotes in Home Assistant, sent through an infrared emitter | Home Assistant, with a common microcontroller, a Broadlink or other emitter |

All of them send the same code for the same remote and setting. Choose in two
steps: the hardware that sends, then what controls it.

- [Step 1: the hardware](#step-1-the-hardware)
- [Step 2: what controls it](#step-2-what-controls-it)
- [Step 3: install](#step-3-install)

## Step 1: the hardware

Something with an IR LED has to be within sight of the device, usually in the
same room.

| Choose | When |
|--------|------|
| **A common microcontroller** | the usual choice: a board for a few euros with an IR LED, on Wi-Fi, placed anywhere with a USB supply; with or without Home Assistant. An ESP32 (tested), ESP32-S2, -S3, -C2, -C3, -C5, -C6, -C61, -H2 or -P4, an ESP8266 (tested on a NodeMCU; room for one remote) or an RP2040, see [Supported chips](esphome.md#supported-chips) |
| **A Tuya IR blaster** | a finished Wi-Fi IR blaster in a case ("AI Universal remote"), flashed with ESPHome over Wi-Fi, no soldering, then used like the other microcontrollers, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md) |
| **An infrared emitter you already have** | Home Assistant already has one, e.g. a Broadlink remote: only the integration is needed, no soldering |
| **A Raspberry Pi** | you want the `irlingo` command: scripts, cron, Node-RED, or a Pi that is already near the device, e.g. with the [ANAVI Infrared pHAT](https://anavi.technology/) |

A microcontroller board and a Raspberry Pi both need an IR LED circuit, see
[Connecting an IR LED](hardware.md): an IR LED, a transistor and three
resistors, or a ready-made board.

## Step 2: what controls it

| Choose | Hardware | When |
|--------|----------|------|
| **Home Assistant with the integration** | a common microcontroller, or any emitter Home Assistant has | the quickest setup with Home Assistant: remotes are added from the user interface, all of them available, no firmware install per remote |
| **Home Assistant with the ESPHome component** | a common microcontroller | the microcontroller must also work on its own, e.g. timers on the device, or when Home Assistant or the network is down |
| **openHAB** | a common microcontroller | you use openHAB: the ESPHome component's thermostats and buttons in openHAB, without Home Assistant, see [irlingo with openHAB](openhab.md) |
| **The microcontroller on its own** | a common microcontroller | no Home Assistant: a web page on the microcontroller, schedules, push buttons, or MQTT |
| **The `irlingo` command** | a Raspberry Pi | scripts, cron, Node-RED, other home automation software, or Home Assistant through `shell_command` |

The integration and the ESPHome component can share one microcontroller; see
[The ESPHome component or the integration?](home-assistant.md#the-esphome-component-or-the-integration)
for a detailed comparison.

## Step 3: install

**Home Assistant with the integration**

1. A common microcontroller with an IR LED, see [Connecting an IR LED](hardware.md#common-microcontrollers),
   set up as an emitter, see [Setting up an infrared emitter](home-assistant.md#setting-up-an-infrared-emitter);
   a Tuya IR blaster flashed with ESPHome, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md);
   or an emitter you already have.
2. Install the integration and add your remotes, see
   [Installing](home-assistant.md#installing) and
   [Adding a remote](home-assistant.md#adding-a-remote).

**The ESPHome component, with or without Home Assistant**

1. A common microcontroller with an IR LED, see [Connecting an IR LED](hardware.md#common-microcontrollers),
   or a Tuya IR blaster flashed with ESPHome, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md).
2. Add irlingo and your remotes to its YAML, see
   [irlingo on ESPHome](esphome.md#configuration).
3. With Home Assistant, the device's climate entities and buttons show up
   there through ESPHome; without it, see
   [Without Home Assistant](esphome.md#without-home-assistant).

**openHAB**

1. A common microcontroller with an IR LED, or a Tuya IR blaster, as for the
   ESPHome component.
2. Install its firmware with your remotes, and add the device to openHAB with
   the ESPHome binding, see [irlingo with openHAB](openhab.md).

**The `irlingo` command on a Raspberry Pi**

1. An IR LED on the Pi, see [Connecting an IR LED](hardware.md#raspberry-pi).
2. Install the package and enable the transmitter, see
   [Installation](installation.md).
3. Find your remote and send, see [Usage](usage.md); for scripts, cron, Home
   Assistant and Node-RED see [Integration](integration.md).

**The `irlingo` command on Windows, macOS or Linux**, through a Pi with
irlingo or an ESPHome device on the network: `pipx install irlingo`, then
`irlingo --discover` and `irlingo --add-device`, see
[The irlingo command on Windows, macOS and Linux](cli-remote-devices.md).

**The device is in another place**, e.g. a summer house, and Home Assistant at
home: a common microcontroller there connects home through WireGuard, see
[A microcontroller in another place](remote-location.md).

**Your remote is not included:** convert a LIRC file or record your remote,
see [Managing remotes](remotes.md).
