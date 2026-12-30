# Recording a remote

This guide takes you from a remote that irlingo does not have to a remote
that works, in your own setup and, once shared, for everyone with the same
remote. Follow the tour: look for the remote, choose your path, then follow that
path's steps from the hardware to using the remote. Each step says how you
know you are ready for the next.

> **Maybe you need not record at all.** irlingo has more than 3400 remotes:
> search them on the [irlingo website](https://mortenmathiasen.github.io/irlingo/),
> or see [Finding your remote](remotes.md#finding-your-remote). In Home
> Assistant, adding a remote lists them by manufacturer and type of device,
> and with a receiver, irlingo can
> [find your remote from a key you press](home-assistant.md#finding-the-remote).

**The tour**

1. [Look for the remote](#1-look-for-the-remote)
2. [Choose your path](#2-choose-your-path)
3. Follow your path, step by step: get the hardware, install the firmware,
   record the keys, check the carrier and try the remote, share it, use it.
   - [Path 1: Home Assistant](#path-1-home-assistant)
   - [Path 2: Raspberry Pi](#path-2-raspberry-pi)
   - [Path 3: ESPHome and a PC](#path-3-esphome-and-a-pc)

**Reference:** [A self-built recorder with ircapture](#a-self-built-recorder-with-ircapture),
[Sharing a recorded remote](#sharing-a-recorded-remote),
[What next](#what-next).

## 1. Look for the remote

Recording takes from ten minutes to an hour, so check first that irlingo
does not already have the remote:

- Search the manufacturer and the model printed on the remote on the
  [irlingo website](https://mortenmathiasen.github.io/irlingo/).
- With a receiver in Home Assistant, let irlingo
  [find the remote](home-assistant.md#finding-the-remote) from a key you press.
- A `lircd.conf` file for the remote, e.g. from the
  [LIRC remote database](https://sourceforge.net/p/lirc-remotes/code/ci/master/tree/remotes),
  needs no recording: [convert it](remotes.md#converting-a-lirc-configuration).

**Ready for the next step** when none of these has your remote, or one has
it but lacks keys: then record the missing keys, see
[Improving one of irlingo's remotes](home-assistant.md#improving-one-of-irlingos-remotes).

## 2. Choose your path

Two questions choose the path: whether you want a graphical user
interface, and if not, which controller records on the command line. Each
path then works with or without wiring.

```mermaid
flowchart TD
  G{Graphical user interface?}
  G -->|yes| P1([Path 1<br>Home Assistant])
  G -->|no| C{Raspberry Pi or ESPHome?}
  C -->|Raspberry Pi| P2([Path 2<br>Raspberry Pi])
  C -->|ESPHome| P3([Path 3<br>ESPHome and a PC])
```

1. **Do you want a graphical user interface?** Yes: [**path 1**](#path-1-home-assistant), Home
   Assistant. It records with a few clicks, tests keys as you go, records
   air conditioners and improves irlingo's remotes, and the device that
   records then sends the remote too. No: go to 2.
2. **On the command line: a Raspberry Pi or ESPHome?**
   - **Raspberry Pi:** [**path 2**](#path-2-raspberry-pi), recording on the Pi itself with
     `irlingo --record`, through the kernel's IR driver.
   - **ESPHome:** [**path 3**](#path-3-esphome-and-a-pc), without Home Assistant: an ESPHome device
     receives, and ircapture on a PC writes down the keys.

## Path 1: Home Assistant

- **Interface:** Home Assistant, in a browser or the Home Assistant app; no
  PC and no command line.
- **Software:** irlingo's Home Assistant integration, *Record a remote with
  an infrared receiver*: each key pressed twice, toggle bits, testing a key
  as you go, [air conditioners](home-assistant.md#recording-an-air-conditioner),
  [improving irlingo's remotes](home-assistant.md#improving-one-of-irlingos-remotes),
  and *Share the remote*. It needs a receiver entity of Home Assistant's
  [Infrared](https://www.home-assistant.io/integrations/infrared/) platform.
- **Without wiring:** a [ready-made receiver](#ready-made-receivers), e.g. a
  Tuya IR blaster ("AI Universal remote", BK7231N): a finished case for a
  few euros, IR LEDs and receiver (on P8) built in, flashed over Wi-Fi
  without opening it with irlingo's
  [ready-made firmware](tuya-ir-blaster.md#ready-made-firmware), which gives
  Home Assistant its emitter and receiver.
- **With wiring:** an ESP32, a dev board for a few euros, USB powered, with
  a demodulating [TSOP receiver](#tsop-receiver) module, e.g. a VS1838B or
  TSOP38238, on jumper wires, no soldering. irlingo's ready-made ESP32
  firmware is installed from the browser on
  [Install an IR blaster or an ESP32](https://mortenmathiasen.github.io/irlingo/install.html).
  With an IR LED it sends too, see
  [Connecting an IR LED](hardware.md#common-microcontrollers). The
  classic ESP32 records codes of up to about 600 marks and spaces, an
  ESP32-S3 more. An ESPHome device of your own works the same way, with
  [remote_receiver](https://esphome.io/components/remote_receiver/) and the
  [IR/RF proxy](https://esphome.io/components/ir_rf_proxy/) receiver, see
  [A receiver](home-assistant.md#a-receiver).
- **Carrier:** measured by a [TSMP receiver](#tsmp-receiver), Vishay's
  [TSMP98000](https://www.vishay.com/docs/82908/tsmp98000.pdf), added on
  GPIO14 of the ESP32 with its supply filter and pull-up, see
  [Wiring](#wiring): the firmware then has two carrier sensors, see
  [Measuring the carrier](home-assistant.md#measuring-the-carrier). With your
  own configuration, copy the `ir_carrier` receiver and its sensors from
  [firmware/esp32-ir.yaml](../firmware/esp32-ir.yaml). Worth it for a
  `generic` remote, a brand that does not use 38 kHz (Sony 40 kHz, Philips
  36 kHz), or a remote you will share. Without it, irlingo uses the
  manufacturer's carrier, see [The carrier](home-assistant.md#the-carrier).
- **Example:** the [LG soundbar](#example-an-lg-soundbar),
  recorded with an ESP32 and a TSMP receiver.

### Ready-made receivers

Recording in Home Assistant works with any device that Home Assistant has as
an infrared **receiver** entity, a part of its
[Infrared](https://www.home-assistant.io/integrations/infrared/) platform:

| Device | Integration | Notes |
|--------|-------------|-------|
| Tuya IR blaster with irlingo's firmware | [ESPHome](https://www.home-assistant.io/integrations/esphome/) | emitter and receiver, see [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware); tested with irlingo |
| ESP32 with irlingo's firmware | ESPHome | emitter, receiver and, with a TSMP receiver, the carrier; tested with irlingo |
| Raspberry Pi with irlingo | irlingo | emitter and receiver over `irlingo --serve` or SSH, see [A Raspberry Pi](home-assistant.md#a-raspberry-pi); an ordinary receiver for the timings, and a TSMP beside it for the carrier (a TSMP alone loses long marks); tested with irlingo |
| Other ready-made ESPHome IR devices | ESPHome | devices with ESPHome's [IR/RF proxy](https://esphome.io/components/ir_rf_proxy/) receiver, see ESPHome's [IR/RF projects](https://esphome.io/projects/?type=irrf) |
| SMLIGHT SLZB-Ultima | [SMLIGHT SLZB](https://www.home-assistant.io/integrations/smlight/) | a Zigbee coordinator with an infrared emitter and receiver |

A Broadlink remote is an emitter in Home Assistant, but not a receiver: it
learns codes through its own `remote` entity, which irlingo does not record
from. Only the ESPHome devices and the Raspberry Pi are tested with irlingo. Any receiver that
does not measure the carrier gets the manufacturer's frequency, see
[The carrier](home-assistant.md#the-carrier).

### Get the hardware

- **Without wiring:** a Tuya Wi-Fi IR blaster, e.g. the one in
  [The tested device](tuya-ir-blaster.md#the-tested-device); check first
  that it can be flashed, see
  [1. Check that the device can be flashed](tuya-ir-blaster.md#1-check-that-the-device-can-be-flashed).
  Or another of the [ready-made receivers](#ready-made-receivers).
- **With wiring:** an ESP32 board and an IR receiver module: OUT on GPIO27,
  VS on 3.3 V, GND to GND. To send as well, an IR LED circuit on GPIO4, see
  [Connecting an IR LED](hardware.md#common-microcontrollers). For the
  carrier, a TSMP receiver on GPIO14, wired as in [Wiring](#wiring). With an
  ESPHome device of your own, a receiver module on a free input pin.

**Ready for the next step** when the receiver is in place, its dome
unobstructed, within sight of where you will hold the remote.

### Install the firmware

- **Without wiring:** flash irlingo's firmware on the Tuya IR blaster with
  [tuya-cloudcutter](https://github.com/tuya-cloudcutter/tuya-cloudcutter)
  or from ESPHome Kickstart, give it your Wi-Fi, and add it in Home
  Assistant, see [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware).
  Another ready-made receiver: set it up with its own integration.
- **With wiring:** connect the ESP32 over USB and use the install button on
  [Install an IR blaster or an ESP32](https://mortenmathiasen.github.io/irlingo/install.html);
  it asks for your Wi-Fi. Then add the device in Home Assistant: Settings →
  Devices & services → *Add*, see
  [Ready-made firmware: no configuration](home-assistant.md#ready-made-firmware-no-configuration).
  With an ESPHome device of your own, add the receiver to its configuration
  and install it, see [A receiver](home-assistant.md#a-receiver).
- Install the irlingo integration too, if you have not, see
  [Installing](home-assistant.md#installing).

**Ready for the next step** when the device's *IR receiver* entity changes
its state, the time of the last code, as you press a key at it (Developer
tools → States). With a TSMP receiver, *IR carrier frequency* shows the
frequency too.

### Record the keys

Settings → Devices & services → *Add integration* → *irlingo* → *Record a
remote with an infrared receiver*:

1. Choose the receiver, and name the remote: the manufacturer (`generic`
   without a brand), the model printed on the remote, and the type of device.
   Choose an emitter pointed at the device too, to test keys as you go.
2. Point the remote at the receiver from 10 to 30 cm. Press a key, press it
   again, and name it as the remote labels it, in capitals, e.g. `POWER`,
   `VOLUME_UP`, `ON`. *Record another key* for the next.
3. *Test a key* sends one to the device, as the remote will.
4. *Done: make the remote* when every key is recorded.

All the details are in [Recording a remote](home-assistant.md#recording-a-remote);
an air conditioner is recorded setting by setting, see
[Recording an air conditioner](home-assistant.md#recording-an-air-conditioner).

**Ready for the next step** when every key you want is recorded.

### Check the carrier and try the remote

*Done: make the remote* shows the carrier frequency and duty cycle, measured
by the TSMP receiver or the manufacturer's; change them if you know better,
see [The carrier](home-assistant.md#the-carrier). irlingo then makes the
remote, checks that it sends every key recorded, and saves it in
`config/irlingo/remotes`. Choose the emitter: each key becomes a button.
Press a few.

**Ready for the next step** when the device reacts to every key. If a key
does not work: record it again, move the emitter closer, or record the
remote again at another carrier frequency, e.g. 36, 38 or 40 kHz.

### Share the remote

The recorded remote's *Configure* → *Share the remote* opens the
[Share a recorded remote](#the-easy-way-an-issue) form, filled in for you,
the capture file included. Submit it: a GitHub Action makes the remote from
your recording and adds it to irlingo, and the next release has it for
everyone. Keys added to one of irlingo's remotes are shared from *Configure*
→ *Share the improvements*.

### Use it

The remote is already a device in Home Assistant, its keys buttons:

- put them on a dashboard with the
  [dashboard card](home-assistant.md#a-dashboard-card), laid out as on the
  remote;
- send them from automations and scripts, see
  [Sending from automations](home-assistant.md#sending-from-automations);
- an air conditioner becomes a climate entity, see
  [Air conditioners](home-assistant.md#air-conditioners).

### Example: an LG soundbar

[conf/remotes/lg/NS77TY.json](../conf/remotes/lg/NS77TY.json), for an LG
soundbar, was recorded on this path with wiring: an ESP32 with irlingo's
ready-made firmware and a TSMP receiver, which measured the carrier at
37.8 kHz. Its 15 keys, from `POWER`, `PLUS`, `MINUS` and `MUTE` to `INPUT`,
`BLUETOOTH` and `SUBWOOFER`, were recorded one by one with *Record another
key*, then shared with *Configure* → *Share the remote*
([issue #86](https://github.com/mortenmathiasen/irlingo/issues/86)): a GitHub
Action made the remote from the [captures](../tests/ircapture/NS77TY.jsonl)
and added it. No PC, no git and no configuration were needed.

## Path 2: Raspberry Pi

- **Interface:** a shell on the Pi; or your own computer, Windows, macOS or
  Linux, with `irlingo --device` and the Pi, or an ESPHome device with a
  receiver, on the network (see
  [The irlingo command on Windows, macOS and Linux](cli-remote-devices.md)).
- **Software:** `irlingo --record`, which asks for each key or setting,
  checks the presses, finds the remote's code layout and checksums, and
  writes the remote, as Home Assistant's *Record a remote* does. `irlingo
  --identify` first tells whether irlingo has the remote already.
- **Firmware:** Raspberry Pi OS with the
  [`gpio-ir` overlay](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README),
  the kernel's IR receiver driver, on any Pi model; the codes come from the
  `/dev/lirc` device.
- **Without wiring:** the [ANAVI Infrared pHAT](https://anavi.technology/),
  a board with an IR receiver that plugs onto the Pi's header.
- **With wiring:** a TSOP receiver module, e.g. a VS1838B, on jumper wires:
  OUT on a free GPIO pin, VS on 3.3 V, GND to GND, no soldering.
- **Carrier:** measured with a [TSMP learning receiver](#tsmp-receiver) on
  the Pi's header, next to the ordinary receiver or on its own; without
  one the remote gets 38 kHz, or the frequency you give.

### Get the hardware

- **Without wiring:** the ANAVI Infrared pHAT on the Pi's header.
- **With wiring:** an IR receiver module, e.g. a VS1838B: OUT on a free GPIO
  pin, VS on 3.3 V, GND to GND, see
  [Finding the right pins](hardware.md#on-a-raspberry-pi).
- **For the carrier:** a TSMP58000 or TSMP98000 the same way, on another
  free pin, e.g. GPIO 27. It records the code too, so it can be the only
  receiver.

**Ready for the next step** when the receivers are on the Pi, their domes
unobstructed.

### Install the firmware

Enable the kernel's IR receiver driver: add a `gpio-ir` overlay for each
receiver's pin to the boot configuration, `/boot/firmware/config.txt`
(`/boot/config.txt` before Bookworm), e.g. for GPIO 18 and a TSMP on
GPIO 27:

```
dtoverlay=gpio-ir,gpio_pin=18
dtoverlay=gpio-ir,gpio_pin=27
```

and reboot. Install irlingo from a [release package](installation.md#installing-a-release-package)
and Python 3 (`sudo apt install python3`), which recording needs. With a
transmitter enabled too, the receivers are other `/dev/lircN` than the
transmitter; irlingo finds them by itself.

**Ready for the next step** when `sudo irlingo --receive` prints a line of
marks and spaces as you press a key at the receiver, with
`measured_frequency` when a TSMP is connected; stop it with Ctrl+C.

**Use an ordinary receiver and a TSMP together.** The ordinary receiver
(e.g. a pHAT's, or a VS1838B) gives the timings, the TSMP the carrier:

- **A TSMP alone loses long marks.** It passes the carrier on, about 76,000
  edges a second, and the kernel's IR driver keeps only 512 of them before
  it reads them: a mark longer than about 6.7 ms is cut short, and what
  follows it lost, e.g. the 9 ms header of NEC remotes, and with it their
  first bits. `sudo dmesg` then shows `IR event FIFO is full!`. Remotes with
  shorter marks, e.g. Sony's, are received whole.
- **The TSMP filters the ordinary receiver's noise.** Some receivers, e.g. a
  pHAT's, pick up short bursts while no key is pressed. With several
  receivers, irlingo drops every code only one of them got, since a remote
  reaches them all; and a code must begin as the TSMP's does, so a burst
  during a press is cut off or dropped. Point the remote at both receivers, within the TSMP's
  range of about a metre. To use one receiver alone, give it with
  `--receiver`. irlingo counts a receiver for each `gpio-ir` overlay in
  `config.txt`, wired or not: remove the overlay of a receiver you take off,
  or every code is dropped (irlingo then logs which receiver got them).

### Record the keys

First check whether irlingo knows the remote: `sudo irlingo --identify`,
then press different keys, a few seconds apart. It lists the remotes that
sent every key so far, best first, fewer with each key; try one with
`irlingo --remote`.

Otherwise record it. Point the remote at the receiver from 10 to 30 cm, and
name the keys to record with `--feature key=`:

```
$ sudo irlingo --record mybrand/my_tv --type tv --feature key=KEY_POWER,KEY_VOLUMEUP,KEY_VOLUMEDOWN,KEY_MUTE
Point the remote at the receiver from 10 to 30 cm, and press each key twice.
Press KEY_POWER (1 of 4)
  and KEY_POWER once more
...
Carrier measured: 38000 Hz, duty cycle 33 %
Saved mybrand/my_tv in /root/.config/irlingo/remotes/mybrand/my_tv.json
```

Each key is pressed twice, and the two presses must agree. When they
differ, a third press tells a remote with a toggle bit (RC5, RC6), which
sends two codes in turn, from a press received only in part. Key names are
free; `KEY_POWER`, `KEY_VOLUMEUP` and the other
[LIRC names](https://www.lirc.org/api-docs/html/input__map_8inc_source.html)
make the remote's buttons show in Home Assistant with the right icons.

A remote that sends all its settings with every press, such as an air
conditioner's, has several features instead, each with its values, e.g.
`--feature mode=HEAT,COOL,FAN --feature temperature=16-30 --feature
fan=AUTO,SLOW,FAST`. irlingo asks for one state after another: every
feature at its first value, then each other value of each feature on its
own. Set the remote to the state shown and press a button that sends it,
e.g. temperature up and down again. Any device of that kind works, not only
air conditioners.

The remote goes to `~/.config/irlingo/remotes/` of the user running irlingo
(`/root/...` with `sudo`), where irlingo finds it, with its recorded codes
next to it (`my_tv.jsonl`). `--replace` records a remote again, and
`--receiver` and `--carrier` name the receivers if irlingo should not use
every one it finds.

**Ready for the next step** when irlingo says it saved the remote.

### Check the carrier and try the remote

With a TSMP receiver, irlingo measured the carrier and the remote uses it.
Without one the remote gets 38 kHz, the most common carrier; give another
with `--frequency 36000` when you know better, e.g. from the manufacturer.

At the end irlingo offers to send a key: say yes, with the IR LED of the Pi
pointing at the device. Or send any key yourself:

```
sudo irlingo --remote mybrand/my_tv --feature key=KEY_MUTE
```

**Ready for the next step** when the device reacts to every key. If a key
does not work: record the remote again with `--replace`, or try another
carrier frequency, e.g. 36 or 40 kHz.

### Share the remote

`sudo irlingo --share mybrand/my_tv` prints a link to the
[Share a recorded remote](#the-easy-way-an-issue) form, filled in with the
remote's name, type, keys and recorded codes. Open it in a browser on any
computer or phone, check the form and submit it: a GitHub Action makes the
remote from it and adds it to irlingo. When the codes are too long for the
link, irlingo says which file to attach to the form.

### Use it

Send it with the `irlingo` command, from scripts, cron or Node-RED, see
[Usage](usage.md); or copy the file to Home Assistant or a microcontroller, see
[What next](#what-next).

### Without irlingo --record

ir-ctl and LIRC's irrecord work too: `ir-ctl --receive --device=/dev/lirc0`
prints the marks and spaces of a press, for a capture file for
[ir2irlingo](remotes.md#deriving-a-remote-from-recorded-codes), and
[irrecord](https://www.lirc.org/html/irrecord.html) writes a `lircd.conf`
for [lirc2irlingo](remotes.md#converting-a-lirc-configuration).

## Path 3: ESPHome and a PC

- **Interface:** the command line on a PC, Linux, macOS or Windows, with
  Python 3 and [ESPHome](https://esphome.io/guides/installing_esphome/).
- **Software:** [ircapture](../tools/ircapture.py), which records each
  button twice, then [ir2irlingo](remotes.md#deriving-a-remote-from-recorded-codes),
  which derives the remote and checks it.
- **Firmware:** an ircapture configuration, which writes every code into the
  device's log.
- **Without wiring:** a Tuya IR blaster with ESPHome and
  [doc/examples/ircapture-tuya.yaml](examples/ircapture-tuya.yaml), using
  its built-in receiver, see [A Tuya IR blaster instead](#a-tuya-ir-blaster-instead).
- **With wiring:** the [self-built recorder](#a-self-built-recorder-with-ircapture),
  an ESP32 with a TSOP module and a TSMP receiver on a breadboard, with
  [doc/examples/ircapture-esphome.yaml](examples/ircapture-esphome.yaml).
- **Carrier:** the self-built recorder measures the frequency and duty
  cycle; from a Tuya blaster, ir2irlingo assumes 38 kHz.
- **Example:** the [LED candles](#example-led-candles),
  recorded with the self-built recorder.

**Ready for the next step** with a path chosen.

### Get the hardware

- **Without wiring:** a Tuya Wi-Fi IR blaster, see
  [The tested device](tuya-ir-blaster.md#the-tested-device).
- **With wiring:** the [parts](#parts) of the self-built recorder, wired as
  in [Wiring](#wiring).
- On the PC: Python 3, ESPHome (`pip install esphome`) and irlingo itself,
  see [Software](#software).

**Ready for the next step** when the receivers are in place, their domes
unobstructed.

### Install the firmware

- **Without wiring:** flash the blaster with ESPHome, see
  [A Tuya IR blaster as emitter](tuya-ir-blaster.md), then install
  [doc/examples/ircapture-tuya.yaml](examples/ircapture-tuya.yaml) over
  Wi-Fi, see [A Tuya IR blaster instead](#a-tuya-ir-blaster-instead).
- **With wiring:** flash
  [doc/examples/ircapture-esphome.yaml](examples/ircapture-esphome.yaml) over
  USB, see [Flashing the ESP32](#flashing-the-esp32).

**Ready for the next step** when `esphome logs` shows `ircapture` lines as
you press a key, see [Checking the receivers](#checking-the-receivers): a
`code` line, and on the self-built recorder a `carrier` line too.

### Record the keys

```
tools/ircapture.py --config doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0 -o candles.jsonl
```

With the blaster, give `doc/examples/ircapture-tuya.yaml` and leave out
`--device`. ircapture asks for each button's name, then for two presses of
it, from 10 to 30 cm; an empty name ends the recording. See
[Recording](#recording) for the options. An air conditioner is recorded with
its settings as the features, see [Record](remotes.md#1-record).

**Ready for the next step** when every button is in the capture file.

### Check the carrier and try the remote

ircapture prints the carrier measured by the self-built recorder, and the
ir2irlingo command to make the remote with it; from the blaster, ir2irlingo
assumes 38 kHz. Make the remote and try it, see
[Making the remote](#making-the-remote).

**Ready for the next step** when the device reacts to every key. If a key
does not work: record it again, or move the emitter closer; see also
[Troubleshooting](#troubleshooting).

### Share the remote

Share the capture file with the
[Share a recorded remote](#the-easy-way-an-issue) form, or as a pull
request, see [Sharing a recorded remote](#sharing-a-recorded-remote).

### Use it

Send it from Home Assistant, an ESP32 with the irlingo component, or a
Raspberry Pi, see [What next](#what-next).

### Example: LED candles

[conf/remotes/generic/led_candles_4.json](../conf/remotes/generic/led_candles_4.json) was recorded with the self-built recorder, from [these captures](../tests/ircapture/led_candles_4.jsonl): a remote for four LED candles, with on and off for each candle, for all of them, and a timer.

![The LED candle remote](recording-candle-remote.jpg)

*The candle remote: ON, OFF and Timer for all candles on the left, ON and OFF for each of the candles 1 to 4. It sends NEC codes, address 0x00, at 37.8 kHz.*

[conf/remotes/generic/led_calendar_candle.json](../conf/remotes/generic/led_calendar_candle.json), for an LED calendar candle with ON, OFF, +, − and TIMER, was recorded the same way ([captures](../tests/ircapture/led_calendar_candle.jsonl)). Its keys are `ON`, `OFF`, `PLUS`, `MINUS` and `TIMER`. Cheap LED remotes often share the NEC address 0x00 and some commands: its + and − send the same codes as OFF 2 and OFF 3 of the four-candle remote, so with both kinds of candles in one room, one button can reach both.

## A self-built recorder with ircapture

[tools/ircapture.py](../tools/ircapture.py) records the buttons of a remote with an ESP32 and two IR receivers, and writes them as captures for [ir2irlingo](remotes.md#deriving-a-remote-from-recorded-codes), which turns them into an irlingo remote. One recording gives everything a remote needs: the marks and spaces of each code, the carrier frequency and the duty cycle. It needs a PC, but no Home Assistant.

It is made for remotes with buttons, e.g. LED candles, a TV or a fan, where each button sends its own code. For air conditioners, which send all settings in every code, write the captures with the settings each code was sent for, see [Deriving a remote from recorded codes](remotes.md#1-record), or record them in [Home Assistant](home-assistant.md#recording-an-air-conditioner).

1. Get the [parts](#parts) and install the [software](#software) on your computer.
2. [Wire](#wiring) the two receivers to the ESP32.
3. [Flash](#flashing-the-esp32) the ESP32 with the ESPHome configuration.
4. [Check](#checking-the-receivers) that a button press reaches both receivers.
5. [Record](#recording) the buttons of the remote.
6. [Make the remote](#making-the-remote) and try it.
7. [Share it](#sharing-a-recorded-remote), so that others can use it.

Background and help: [Why two receivers](#why-two-receivers), [Limits](#limits), [Troubleshooting](#troubleshooting).

The wiring is that of irlingo's ready-made ESP32 firmware, so the same board also serves as an emitter and receiver in Home Assistant, flashed with that firmware instead.

### Parts

- a classic ESP32 board, e.g. Joy-IT SBC-NodeMCU-ESP32 or ESP32-DevKitC
- a [TSOP receiver](#tsop-receiver), e.g. a VS1838B
- a [TSMP receiver](#tsmp-receiver), a TSMP58000 or TSMP98000
- a 100 Ω resistor and a 4.7 µF (or larger) capacitor, which filter the supply of both receivers
- a 4.7 kΩ resistor, the pull-up on the TSMP receiver's output; the TSOP receiver needs none, it has its own and the ESP32's internal pull-up
- a breadboard and jumper wires

#### Software

- Python 3; [tools/ircapture.py](../tools/ircapture.py) and [tools/ir2irlingo.py](../tools/ir2irlingo.py) need nothing else
- ESPHome on the computer: `pip install esphome`
- irlingo itself: `git clone https://github.com/mortenmathiasen/irlingo`; run the commands below from its folder
- a USB cable for the ESP32 board; on Linux, your user must be in the `dialout` group to use its serial port

#### TSOP receiver

A demodulating IR receiver for one carrier, usually 38 kHz, e.g. the VS1838B or Vishay's TSOP38238; the name comes from Vishay's TSOP series. It removes the carrier and gives the marks and spaces of the whole code, but not the carrier frequency.

#### TSMP receiver

An IR receiver for code learning, without demodulator, from Vishay's TSMP series: the TSMP58000 (20 to 60 kHz) or the TSMP98000 (30 to 60 kHz). It passes the carrier on, one pulse per carrier cycle, so it measures the carrier frequency and duty cycle, but gives too much data for a whole code.

The TSMP58000 can be hard to buy. The [TSMP98000](https://www.vishay.com/docs/82908/tsmp98000.pdf) replaces it directly: also leaded, with the same pin order (OUT, GND, VS), wiring, supply filter and pull-up. It covers carriers from 30 to 60 kHz, enough for the remotes of TVs, audio, LED lights and air conditioners, and runs on 2.0 to 5.5 V.

### Wiring

The [TSOP receiver](#tsop-receiver) and the [TSMP receiver](#tsmp-receiver) have the same pin order. With the dome facing you and the legs down:

```
      ┌─────┐
      │ ( ) │
      └┬─┬─┬┘
       │ │ │
      OUT GND VS
```

A [TSOP receiver](#tsop-receiver) on a small board with its own pins has them labelled; follow the labels.

| From | To |
|------|----|
| ESP32 3V3 | 100 Ω, its other end is the **VS line** |
| VS line | [TSMP receiver](#tsmp-receiver) VS, [TSOP receiver](#tsop-receiver) VS, capacitor + |
| ESP32 GND | [TSMP receiver](#tsmp-receiver) GND, [TSOP receiver](#tsop-receiver) GND, capacitor − |
| ESP32 GPIO14 (D14) | [TSMP receiver](#tsmp-receiver) OUT, and 4.7 kΩ to the VS line |
| ESP32 GPIO27 (D27) | [TSOP receiver](#tsop-receiver) OUT |

The ESP32's internal pull-ups are turned on as well. Place the two receivers next to each other, domes facing the same way, so that one press reaches both.

A breadboard connects the holes of a short strip only up to its centre groove: across the groove, use a jumper. Push the ESP32 board all the way into the breadboard: pins that look inserted but do not touch the springs are the most common reason for a receiver that sees nothing.

![Both receivers on a breadboard with a Joy-IT SBC-NodeMCU-ESP32](recording-breadboard.jpg)

*Both receivers. The TSMP receiver, a TSMP58000, sits right of the ESP32's VIN to D14 pins, its OUT on D14, with the 4.7 kΩ and the capacitor next to it. The 100 Ω at the top left comes from 3V3; the black wire takes the VS line across to them. The TSOP receiver, a VS1838B in its metal shield, hangs on three jumper wires: orange to the VS line, brown to GND, blue to D27.*

### Flashing the ESP32

[doc/examples/ircapture-esphome.yaml](examples/ircapture-esphome.yaml) is the ESPHome configuration, with both receivers. Connect the ESP32 board over USB and flash it:

```
esphome run doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0
```

The first build takes a few minutes. The serial port is `/dev/ttyUSB0` or `/dev/ttyACM0` on Linux, `/dev/cu.usbserial-…` on macOS and `COM3` or similar on Windows. After flashing, `esphome run` shows the device's log; stop it with Ctrl+C, so that the next step can use the port.

To record over Wi-Fi, add `wifi:` and `api:` as for any ESPHome device, and give the device's address instead of the serial port; in ESPHome Builder (Home Assistant), copy the `remote_receiver:` section into a new device, and give its YAML file to the commands below.

### A Tuya IR blaster instead

A Tuya IR blaster records with ircapture too, without wiring, through its
built-in receiver on P8. Flash it with ESPHome first, see
[A Tuya IR blaster as emitter](tuya-ir-blaster.md), put your Wi-Fi in a
`secrets.yaml` next to
[doc/examples/ircapture-tuya.yaml](examples/ircapture-tuya.yaml)
(`wifi_ssid`, `wifi_password`), and install it over Wi-Fi:

```
esphome run doc/examples/ircapture-tuya.yaml
```

Then give that file to the commands below, without `--device`, or with the
blaster's address. Its log has `code` lines only: the blaster does not see
the carrier, so ircapture says *no carrier measured*, and ir2irlingo assumes
38 kHz, unless the capture file gives another `frequency`.

### Checking the receivers

Before recording, check that both receivers see the remote:

```
esphome logs doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0
```

Aim the remote at both domes from 10 to 30 cm and press a button. Every press is logged under the tag `ircapture`:

```
[I][ircapture]: carrier frequency=37810 duty=0.37 cycles=189
[I][ircapture]: code begin count=68
[I][ircapture]: code 0: 9036,-4522,578,-560,...
[I][ircapture]: code end
```

The `carrier` line comes from the [TSMP receiver](#tsmp-receiver), the `code` lines from the [TSOP receiver](#tsop-receiver). If a press shows neither or only one of them, see [Troubleshooting](#troubleshooting). Stop the log with Ctrl+C.

### Recording

```
tools/ircapture.py --config doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0 -o candles.jsonl
```

It asks for the name of each button, then for two presses of it. Aim the remote at both domes from 10 to 30 cm, as when checking. The two codes must agree, so a bad press is recorded again; an empty name ends the recording. With `--key`, it records the buttons named, in that order:

```
tools/ircapture.py --config doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0 -o candles.jsonl --key ON --key OFF --key TIMER
```

```
Press ON now...
  got 67 marks and spaces. Press ON again to confirm...
  carrier 37.77 kHz, duty cycle about 37 %
  saved ON in candles.jsonl
```

Each button becomes one line, with the feature `key`, the frequency rounded to whole kHz, and what was measured:

```
{"features": {"key": "ON"}, "durations": [9036, 4522, 578, ...], "frequency": 38000, "measured_frequency": 37772, "measured_dutycycle": 0.37}
```

| Option | |
|--------|--|
| `-o`, `--output FILE` | the capture file to append to |
| `--key NAME` | a button to record; repeat for more (default: ask for each) |
| `--config FILE` | the device's ESPHome YAML file; `esphome logs` reads the device's address and API key from it |
| `--device ADDRESS` | the device's serial port or network address (default: as ESPHome finds it) |
| `--esphome COMMAND` | the `esphome` command (default: `esphome`) |
| `--replay FILE` | read a saved log instead of the device |
| `--timeout SECONDS` | how long to wait for a press (default 30) |
| `--tolerance X` | relative difference allowed between the two presses (default 0.25) |

### Making the remote

ircapture ends with the next command, with the measured duty cycle:

```
Next: tools/ir2irlingo.py candles.jsonl --dutycycle 0.37 -o REMOTE.json
```

Run it with the remote's path, see [A pull request with git](#a-pull-request-with-git) for the names, and a description:

```
tools/ir2irlingo.py candles.jsonl --dutycycle 0.37 -o conf/remotes/mybrand/candles.json --description "My LED candles"
```

ir2irlingo prints what it found and checks that the remote sends every recorded code. Then try it with the `irlingo` command, on a Raspberry Pi with an IR LED or [built from source](installation.md#building-from-source):

```
irlingo --remote conf/remotes/mybrand/candles.json --help
irlingo --remote conf/remotes/mybrand/candles.json --feature key=ON
```

Add a photo of the remote next to it, e.g. `conf/remotes/mybrand/candles.jpg`, so that others can see whether it fits theirs, see [Photos of remotes](remotes.md#photos-of-remotes).

On ESPHome, use the file with `file:`, see [Remotes](esphome.md#configuration). Quote names that YAML reads as true or false, such as `ON` and `OFF`: `features: {key: "ON"}`.

The [LED candles](#example-led-candles) were made this way.

### Why two receivers

| Receiver | Gives | Example |
|----------|-------|---------|
| [TSOP receiver](#tsop-receiver) | the marks and spaces of the whole code, but not the carrier | VS1838B, TSOP38238 |
| [TSMP receiver](#tsmp-receiver) | each cycle of the carrier: its frequency and duty cycle, but too much data for a whole code | TSMP58000, TSMP98000 |

The [TSMP receiver](#tsmp-receiver) reports one pulse per carrier cycle, about 40 per millisecond. The classic ESP32 has room for 512 pulses in all, and the configuration gives 192 of them to the TSMP receiver, about 5 ms of carrier, while a code lasts 50 to 150 ms. So the TSMP receiver measures the frequency from the first few milliseconds, and the [TSOP receiver](#tsop-receiver) records the whole code. Both see the same press.

The duty cycle from the TSMP receiver is an estimate: its output does not follow the LED's on time exactly. The frequency is accurate, typically within 0.1 kHz.

### Limits

- **Code length:** the [TSOP receiver](#tsop-receiver) has 320 of the classic ESP32's 512 receive symbols, enough for codes of about 600 marks and spaces. An ESP32-S3 has more.
- **Toggle bits** (RC5, RC6): the two presses differ, so they are never accepted. ir2irlingo cannot derive such remotes either.
- **One code per press:** a remote that sends different codes in one press (e.g. a code and then a different repeat code) is recorded by its first code. Short NEC repeat codes are ignored. A Sony remote sends its code at least three times, and Sony devices act on it only when it comes more than once: Home Assistant and `irlingo --record` keep three, however long the key was held.
- **Carrier:** the [TSMP receiver](#tsmp-receiver) covers 20 to 60 kHz (TSMP58000) or 30 to 60 kHz (TSMP98000). Without a TSMP receiver, the captures have no frequency and ir2irlingo assumes 38 kHz.

### Troubleshooting

- **Nothing is recorded:** check that the ESP32 board is pushed all the way in, and that every leg of the receivers sits in the right strip. Check the remote with a phone camera: most phones show its LED flashing; if not, change its battery.
- **Only `carrier` or only `code` lines:** check the wiring of the receiver that is silent: the TSMP receiver on GPIO14, the TSOP receiver on GPIO27.
- **No carrier measured:** check the [TSMP receiver](#tsmp-receiver)'s wiring: OUT on GPIO14 with the 4.7 kΩ pull-up, the middle leg on GND, VS behind the 100 Ω. Measure about 3.2 V between VS and GND.
- **The two presses always differ:** the remote may have a toggle bit, see [Limits](#limits), or one receiver gets a reflection: move the remote closer.
- **`esphome logs` cannot connect:** check that `esphome logs FILE --device ADDRESS` alone shows the device's log, and that no other `esphome run` or `esphome logs` still holds the serial port.
- **Permission denied on the serial port** (Linux): add your user to the `dialout` group, `sudo usermod -aG dialout $USER`, and log in again.

## Sharing a recorded remote

Once your remote is in irlingo, everyone with the same remote control can use it: the Home Assistant integration, ESPHome and the Raspberry Pi packages include it from the next release. Choose the way that suits you; the first needs no git, and from Home Assistant it is filled in for you.

### The easy way: an issue

Open the [Share a recorded remote](https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml) form and fill it in: the *Manufacturer* (the brand, or `generic`), the *Device* (the model on the remote control, or of the device when the remote has none, e.g. `led_calendar_candle`; it names the remote in irlingo), its *Type* (e.g. `audio`, or `light` for candles; see [types](remote-format.md#types)), and the *Capture file*, e.g. `candles.jsonl`, as ircapture wrote it. Optionally, say what each button does, and drag in a photo of the remote. The remote is then made from your recording and added for you: a GitHub Action ([tools/shared_remote.py](../tools/shared_remote.py)) derives it as recording in Home Assistant does, checks it, and opens a pull request adding it, or answers which of irlingo's remotes already sends the codes. Keys recorded to improve one of irlingo's remotes are shared the same way, from *Configure* → *Share the improvements* in Home Assistant: the pull request then changes that remote, see [Improving one of irlingo's remotes](home-assistant.md#improving-one-of-irlingos-remotes). In Home Assistant, a recorded remote's *Configure* → *Share the remote* fills the form in for you, type included, and the capture file too when it fits in the link: as it is for about 15 keys, compressed for about 45 (the Action unpacks it).

### A pull request from the GitHub website

Without git, you can add the files on GitHub itself:

1. Make the remote as in [Making the remote](#making-the-remote), and try it.
2. Open the manufacturer's folder in [conf/remotes](https://github.com/mortenmathiasen/irlingo/tree/master/conf/remotes), or `generic` for a remote without a brand, and choose *Add file → Upload files*. Upload the remote and its photo, then choose *Propose changes*: GitHub copies the repository to your account (a fork) and opens a pull request.
3. In your fork, on the branch GitHub made, open [tests/ircapture](https://github.com/mortenmathiasen/irlingo/tree/master/tests/ircapture) and upload the capture file there too. It joins the same pull request.

CI then checks the remote, as for any pull request.

### A pull request with git

Add these files, all with the same name, and open a pull request, see [CONTRIBUTING.md](../CONTRIBUTING.md#pull-requests):

| File | |
|------|--|
| `conf/remotes/MANUFACTURER/NAME.json` | the remote ir2irlingo made |
| `tests/ircapture/NAME.jsonl` | the capture file ircapture wrote |
| `conf/remotes/MANUFACTURER/NAME.jpg` | a photo of the remote, if you have one, see [Photos of remotes](remotes.md#photos-of-remotes) |

- `MANUFACTURER` is the folder already in `conf/remotes` for the brand, or a new one in lower case; `generic` for a remote without a brand.
- `NAME` is the model on the remote control, e.g. `RM-ED011`; without one, say what it is, in lower case with underscores, e.g. `led_calendar_candle`.
- Give the remote a `--description` that says what it is for and which buttons it has.

`RecordedRemotesTest` in `tests/test_ircapture.py` (CTest `ircapture.unit`) derives every remote in `conf/remotes` again from its capture file in `tests/ircapture`, so no test needs changing. Run it with

```
cd tests && PYTHONPATH=../tools python3 -m unittest test_ircapture
```

If you tried the remote on a device, add a line for it to [Remotes confirmed on devices](remotes.md#remotes-confirmed-on-devices).

## What next

With the remote made, send it the way that suits you, all with the same file:

- **Home Assistant:** a remote recorded there is already added, its keys
  buttons. A remote made elsewhere: put the file in the integration's remotes, see
  [Adding a remote](home-assistant.md#adding-a-remote), then add it
  as a device: its keys become buttons, and the
  [dashboard card](home-assistant.md#a-dashboard-card) lays them out as on the
  remote. Your IR blaster or ESP32 is the emitter; the recording ESP32 can be
  one too, with an IR LED added.
- **ESPHome:** give the file to the irlingo component, see
  [Remotes](esphome.md#configuration), so the ESP32 sends it on its own.
- **A Raspberry Pi:** `irlingo --remote FILE --feature key=ON`, see
  [Usage](usage.md).

And [share it](#sharing-a-recorded-remote): the next release then has it for
everyone with the same remote.
