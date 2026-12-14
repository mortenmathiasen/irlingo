# Recording a remote

When irlingo does not have your remote, record it: press each key of the
remote at an infrared receiver, and irlingo makes a remote from the codes.
Ready-made hardware does it in Home Assistant without writing any
configuration; a self-built recorder on a PC is one of several options.

> **Maybe you need not record at all.** irlingo has more than 3000 remotes:
> search them on the [irlingo website](https://mortenmathiasen.github.io/irlingo/),
> or see [Finding your remote](remotes.md#finding-your-remote). In Home
> Assistant, adding a remote lists them by manufacturer and type of device,
> and with a receiver, irlingo can
> [find your remote from a key you press](home-assistant.md#finding-the-remote).

- [Step by step](#step-by-step)
- [Choosing the hardware](#choosing-the-hardware)
- [Examples](#examples)
- [A self-built recorder with ircapture](#a-self-built-recorder-with-ircapture)
- [Sharing a recorded remote](#sharing-a-recorded-remote)
- [What next](#what-next)

## Step by step

1. **Look for the remote first**, on the
   [irlingo website](https://mortenmathiasen.github.io/irlingo/) or in Home
   Assistant with [Find the remote](home-assistant.md#finding-the-remote).
2. **Choose the hardware** that receives the remote: a ready-made IR blaster
   or ESP32, a Raspberry Pi, or a recorder you build, see
   [Choosing the hardware](#choosing-the-hardware).
3. **Set it up**:
   - a Tuya IR blaster: [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware),
     flashed over Wi-Fi, no soldering;
   - an ESP32: [Ready-made firmware: no configuration](home-assistant.md#ready-made-firmware-no-configuration),
     installed from the browser;
   - your own ESPHome device: add a receiver, see [A receiver](home-assistant.md#a-receiver);
   - a Raspberry Pi: an IR receiver with the `gpio-ir` overlay, see
     [Raspberry Pi](#a-raspberry-pi-with-a-receiver);
   - a self-built recorder: [A self-built recorder with ircapture](#a-self-built-recorder-with-ircapture).
4. **Record the keys**:
   - in Home Assistant: Add integration → *irlingo* → *Record a remote with
     an infrared receiver*, see [Recording a remote](home-assistant.md#recording-a-remote);
     for an air conditioner, see [Recording an air conditioner](home-assistant.md#recording-an-air-conditioner);
   - on a PC: [Recording](#recording) with ircapture;
   - on a Raspberry Pi: [Record](remotes.md#1-record) with `ir-ctl --receive`.
5. **Check the carrier**: the frequency and duty cycle, measured or the
   manufacturer's, see [The carrier](home-assistant.md#the-carrier).
6. **Try it**: send a key to the device through an emitter. In Home
   Assistant, *Test a key* does it while recording; elsewhere, see
   [Making the remote](#making-the-remote).
7. **Share it**, so that everyone with the same remote gets it in the next
   release, see [Sharing a recorded remote](#sharing-a-recorded-remote).

## Choosing the hardware

Any of these records a remote. The ready-made ones need no soldering and no
configuration, and they send too, so the same device records the remote and
then controls the device with it.

| Hardware | Ready-made | Records in | Carrier frequency | Setup |
|----------|------------|------------|-------------------|-------|
| **Tuya IR blaster** ("AI Universal remote"), a few euros, IR LEDs and receiver built in | yes | Home Assistant | the manufacturer's, see [The carrier](home-assistant.md#the-carrier) | [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware) |
| **ESP32** with an IR receiver module, e.g. VS1838B, and an IR LED | firmware ready-made, installed from the browser | Home Assistant | measured, with a TSMP receiver added | [Ready-made firmware: no configuration](home-assistant.md#ready-made-firmware-no-configuration) |
| **Another receiver in Home Assistant**, e.g. an ESPHome device of your own | your configuration | Home Assistant | the manufacturer's, or measured, see [Measuring the carrier](home-assistant.md#measuring-the-carrier) | [A receiver](home-assistant.md#a-receiver) |
| **Raspberry Pi** with an IR receiver, e.g. the [ANAVI Infrared pHAT](https://anavi.technology/) or a VS1838B | the pHAT: yes | the Pi's command line | 38 kHz assumed | [A Raspberry Pi with a receiver](#a-raspberry-pi-with-a-receiver) |
| **Self-built recorder**: an ESP32 with two receivers on a breadboard | no | a PC, with ircapture | measured, with the duty cycle | [A self-built recorder with ircapture](#a-self-built-recorder-with-ircapture) |

Choose the **Tuya IR blaster** for the quickest start, the **ESP32** to
measure the carrier in Home Assistant too, the **Raspberry Pi** when a Pi is
what you have, and the **self-built recorder** without Home Assistant. Home
Assistant and ircapture write the same capture files, and a remote is shared
the same way from either.

### A Raspberry Pi with a receiver

A Pi records with the kernel's IR receiver driver: enable it on the
receiver's pin, e.g. `dtoverlay=gpio-ir,gpio_pin=18` in the boot
configuration, and reboot. Then record each key with `ir-ctl --receive` from
the `v4l-utils` package, and write its marks and spaces as a line of a
capture file, see [Deriving a remote from recorded codes](remotes.md#1-record).
With LIRC installed instead, `irrecord` writes a `lircd.conf`, which
[lirc2irlingo](remotes.md#converting-a-lirc-configuration) converts. Neither
measures the carrier: irlingo assumes 38 kHz unless you give another. With a
transmitter on the same Pi, it may be `/dev/lirc1`, see
[Installation](installation.md#enabling-the-kernel-ir-transmitter).

## Examples

- **An LG soundbar, recorded in Home Assistant:** `lg/NS77TY`, 15 keys,
  recorded with an ESP32 and shared from Home Assistant, with no PC, git or
  configuration, see [Recording a remote](home-assistant.md#recording-a-remote).
- **LED candles, recorded with ircapture:** `generic/led_candles_4` and
  `generic/led_calendar_candle`, see [Making the remote](#making-the-remote).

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

[conf/remotes/generic/led_candles_4.json](../conf/remotes/generic/led_candles_4.json) was recorded this way, from [these captures](../tests/ircapture/led_candles_4.jsonl): a remote for four LED candles, with on and off for each candle, for all of them, and a timer.

![The LED candle remote](recording-candle-remote.jpg)

*The candle remote: ON, OFF and Timer for all candles on the left, ON and OFF for each of the candles 1 to 4. It sends NEC codes, address 0x00, at 37.8 kHz.*

[conf/remotes/generic/led_calendar_candle.json](../conf/remotes/generic/led_calendar_candle.json), for an LED calendar candle with ON, OFF, +, − and TIMER, was recorded the same way ([captures](../tests/ircapture/led_calendar_candle.jsonl)). Its keys are `ON`, `OFF`, `PLUS`, `MINUS` and `TIMER`. Cheap LED remotes often share the NEC address 0x00 and some commands: its + and − send the same codes as OFF 2 and OFF 3 of the four-candle remote, so with both kinds of candles in one room, one button can reach both.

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
- **One code per press:** a remote that sends different codes in one press (e.g. a code and then a different repeat code) is recorded by its first code. Short NEC repeat codes are ignored.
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

- **Home Assistant:** put the file in the integration's remotes, see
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
