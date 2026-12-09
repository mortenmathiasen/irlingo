# Recording a remote

[tools/ircapture.py](../tools/ircapture.py) records the buttons of a remote with an ESP32 and two IR receivers, and writes them as captures for [ir2irlingo](remotes.md#deriving-a-remote-from-recorded-codes), which turns them into an irlingo remote. One recording gives everything a remote needs: the marks and spaces of each code, the carrier frequency and the duty cycle.

It is made for remotes with buttons, e.g. LED candles, a TV or a fan, where each button sends its own code. For air conditioners, which send all settings in every code, write the captures with the settings each code was sent for, see [Deriving a remote from recorded codes](remotes.md#1-record).

- [Why two receivers](#why-two-receivers)
- [Parts](#parts)
- [Wiring](#wiring)
- [The ESPHome configuration](#the-esphome-configuration)
- [Recording](#recording)
- [Making the remote](#making-the-remote)
- [Sharing a recorded remote](#sharing-a-recorded-remote)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)

## Why two receivers

| Receiver | Gives | Example |
|----------|-------|---------|
| demodulating, e.g. VS1838B or another 38 kHz TSOP | the marks and spaces of the whole code, but not the carrier | VS1838B |
| carrier receiver, without demodulator | each cycle of the carrier: its frequency and duty cycle, but too much data for a whole code | Vishay TSMP58000 (20 to 60 kHz) |

The carrier receiver reports one pulse per carrier cycle, about 40 per millisecond. The classic ESP32 has room for 512 pulses in all, about 13 ms of carrier, while a code lasts 50 to 150 ms. So the carrier receiver measures the frequency from the first few milliseconds, and the demodulating receiver records the whole code. Both see the same press.

The duty cycle from the carrier receiver is an estimate: its output does not follow the LED's on time exactly. The frequency is accurate, typically within 0.1 kHz.

## Parts

- a classic ESP32 board, e.g. Joy-IT SBC-NodeMCU-ESP32 or ESP32-DevKitC
- a TSMP58000 and a VS1838B (or another demodulating 38 kHz receiver)
- a 100 Ω resistor and a 4.7 µF (or larger) capacitor, which filter the TSMP58000's supply
- a 4.7 kΩ resistor, the pull-up on the TSMP58000's output
- a breadboard and jumper wires

### Other carrier receivers

The TSMP58000 can be hard to buy. Vishay's newer IR receivers for code learning also pass the carrier on, active low, and use the same supply filter and pull-up (100 Ω, 4.7 µF, 4.7 kΩ):

| Receiver | Carrier | Supply | Package and pins | Use it |
|----------|---------|--------|------------------|--------|
| TSMP58000 | 20 to 60 kHz | 2.5 to 5.5 V | leaded; 1 OUT, 2 GND, 3 VS | as described here |
| [TSMP98000](https://www.vishay.com/docs/82908/tsmp98000.pdf) | 30 to 60 kHz | 2.0 to 5.5 V | leaded (Minicast); 1 OUT, 2 GND, 3 VS | in place of the TSMP58000, with the same pin order and wiring |
| [TSMP96000](https://www.vishay.com/docs/82906/tsmp96000.pdf) | 30 to 60 kHz | 2.0 to 5.5 V | surface mount (Panhead); 1 GND, 2 not connected, 3 VS, 4 OUT | on a breakout board, e.g. [Adafruit's](https://learn.adafruit.com/adafruit-tsmp96000-ir-receiver-breakout); follow the board's labels |
| TSMP95000 | 30 to 60 kHz | 2.0 to 5.5 V | surface mount (Heimdall) | on a breakout board or a board of your own; see its datasheet |

Their carrier range starts at 30 kHz, which covers the remotes of TVs, audio, LED lights and air conditioners (36 to 40 kHz, some 56 kHz). The older TSMP77000 (20 to 60 kHz) and TSMP6000 are no longer made, but work the same way if you have one.

A receiver for one carrier, e.g. a 38 kHz VS1838B or TSOP38238, does not work here: it removes the carrier, which is why the recorder has two receivers.

## Wiring

Both receivers have the same pin order. With the dome facing you and the legs down:

```
      ┌─────┐
      │ ( ) │
      └┬─┬─┬┘
       │ │ │
      OUT GND VS
```

A VS1838B on a small board with its own pins has them labelled; follow the labels.

| From | To |
|------|----|
| ESP32 3V3 | 100 Ω, its other end is the **VS line** |
| VS line | TSMP58000 VS, VS1838B VS, capacitor + |
| ESP32 GND | TSMP58000 GND, VS1838B GND, capacitor − |
| ESP32 GPIO14 (D14) | TSMP58000 OUT, and 4.7 kΩ to the VS line |
| ESP32 GPIO27 (D27) | VS1838B OUT |

The ESP32's internal pull-ups are turned on as well. Place the two receivers next to each other, domes facing the same way, so that one press reaches both.

A breadboard connects the holes of a short strip only up to its centre groove: across the groove, use a jumper. Push the ESP32 board all the way into the breadboard: pins that look inserted but do not touch the springs are the most common reason for a receiver that sees nothing.

![Both receivers on a breadboard with a Joy-IT SBC-NodeMCU-ESP32](recording-breadboard.jpg)

*Both receivers. The TSMP58000 sits right of the ESP32's VIN to D14 pins, its OUT on D14, with the 4.7 kΩ and the capacitor next to it. The 100 Ω at the top left comes from 3V3; the black wire takes the VS line across to them. The VS1838B, in its metal shield, hangs on three jumper wires: orange to the VS line, brown to GND, blue to D27.*

## The ESPHome configuration

[doc/examples/ircapture-esphome.yaml](examples/ircapture-esphome.yaml) has both receivers. Every press is logged under the tag `ircapture`:

```
[I][ircapture]: carrier frequency=37810 duty=0.37 cycles=189
[I][ircapture]: code begin count=68
[I][ircapture]: code 0: 9036,-4522,578,-560,...
[I][ircapture]: code end
```

Flash it over USB:

```
esphome run doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0
```

To record over Wi-Fi, add `wifi:` and `api:` as for any ESPHome device; in ESPHome Builder (Home Assistant), copy the `remote_receiver:` section into a new device.

## Recording

```
tools/ircapture.py --config doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0 -o candles.jsonl
```

It asks for the name of each button, then for two presses of it. Aim the remote at both domes from 10 to 30 cm. The two codes must agree, so a bad press is recorded again; an empty name ends the recording. With `--key`, it records the buttons named, in that order:

```
tools/ircapture.py --config ircapture.yaml -o candles.jsonl --key ON --key OFF --key TIMER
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

## Making the remote

ircapture ends with the command to run, with the measured duty cycle:

```
tools/ir2irlingo.py candles.jsonl --dutycycle 0.37 -o conf/remotes/mybrand/candles.json --description "My LED candles"
```

ir2irlingo prints what it found and checks that the remote sends every recorded code. Then try it:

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

## Sharing a recorded remote

Once your remote is in irlingo, everyone with the same remote control can use it: the Home Assistant integration, ESPHome and the Raspberry Pi packages include it from the next release. Choose the way that suits you; the first needs no git and no tools besides ircapture.

### The easy way: an issue

Open the [Share a recorded remote](https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml) form and paste the capture file, e.g. `candles.jsonl`, as ircapture wrote it. Say which device the remote belongs to, which buttons you recorded, and drag in a photo of the remote if you have one. The remote is then made from your recording and added for you.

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

## Limits

- **Code length:** the demodulating receiver has 320 of the classic ESP32's 512 receive symbols, enough for codes of about 600 marks and spaces. An ESP32-S3 has more.
- **Toggle bits** (RC5, RC6): the two presses differ, so they are never accepted. ir2irlingo cannot derive such remotes either.
- **One code per press:** a remote that sends different codes in one press (e.g. a code and then a different repeat code) is recorded by its first code. Short NEC repeat codes are ignored.
- **Carrier:** the TSMP58000 covers 20 to 60 kHz, the newer TSMP98000 and TSMP96000 30 to 60 kHz, see [Other carrier receivers](#other-carrier-receivers). Without a carrier receiver, the captures have no frequency and ir2irlingo assumes 38 kHz.

## Troubleshooting

- **Nothing is recorded:** check that the ESP32 board is pushed all the way in, and that every leg of the receivers sits in the right strip. Check the receiver with a phone camera: most phones show the remote's LED flashing.
- **No carrier measured:** check the TSMP58000's wiring: OUT on GPIO14 with the 4.7 kΩ pull-up, the middle leg on GND, VS behind the 100 Ω. Measure about 3.2 V between VS and GND.
- **The two presses always differ:** the remote may have a toggle bit, see [Limits](#limits), or one receiver gets a reflection: move the remote closer.
- **`esphome logs` cannot connect:** check that `esphome logs FILE --device ADDRESS` alone shows the device's log.
