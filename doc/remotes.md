# Managing remotes

- [Where remotes come from](#where-remotes-come-from)
- [Finding your remote](#finding-your-remote)
- [Remotes confirmed on devices](#remotes-confirmed-on-devices)
- [Photos of remotes](#photos-of-remotes)
- [Adding remotes to an installation](#adding-remotes-to-an-installation)
- [Your own remotes](#your-own-remotes)
- [Converting a LIRC configuration](#converting-a-lirc-configuration)
- [Deriving a remote from recorded codes](#deriving-a-remote-from-recorded-codes)
- [Air conditioners supported by arduino-heatpumpir](#air-conditioners-supported-by-arduino-heatpumpir)
- [Air conditioners from infrared-protocols](#air-conditioners-from-infrared-protocols)
- [Air conditioners from ESPHome](#air-conditioners-from-esphome)
- [Air conditioners from IRremoteESP8266](#air-conditioners-from-irremoteesp8266)
- [Writing a remote by hand](#writing-a-remote-by-hand)

## Where remotes come from

irlingo has more than 3500 remotes from over 650 manufacturers in [conf/remotes](../conf/remotes), searchable on the [irlingo website](https://mortenmathiasen.github.io/irlingo/):

- **irlingo's own air conditioner remotes**, named `hvac_*`: `panasonic/hvac_panasonic`, reverse engineered from the remote, 46 remotes for the models of [arduino-heatpumpir](#air-conditioners-supported-by-arduino-heatpumpir), 5 from [infrared-protocols](#air-conditioners-from-infrared-protocols) 34 from [ESPHome](#air-conditioners-from-esphome) and 51 from [IRremoteESP8266](#air-conditioners-from-irremoteesp8266), listed in [Usage](usage.md#setting-an-air-conditioner).
- **Remotes converted from the [LIRC remote database](https://sourceforge.net/p/lirc-remotes/code/ci/master/tree/remotes)**, for TVs, receivers, set-top boxes, projectors and much more.

The release packages contain all of them, about 21 MB installed. Each release also has them in `irlingo-remotes-<version>.tar.gz`.

If your device is not among them, make a remote:

| You have | Use |
|----------|-----|
| a `lircd.conf` file for the remote | [lirc2irlingo.py](#converting-a-lirc-configuration) |
| a SmartIR code file | [smartir2irlingo.py](#converting-smartirs-code-files) |
| the remote, an ESP32 and two IR receivers | [ircapture.py](recording.md), then [ir2irlingo.py](#deriving-a-remote-from-recorded-codes) |
| the remote and an IR receiver, or software that generates the codes | [ir2irlingo.py](#deriving-a-remote-from-recorded-codes) |
| a description of the protocol | [write the remote file](#writing-a-remote-by-hand) |

## Finding your remote

Remotes are named after the manufacturer and the model printed on the remote
control or in its manual, e.g. `sony/RM-ED011`, and have the
[types](remote-format.md#types) of device they control: air conditioner, TV,
set-top box, player, audio, projector, PC, fan, light or other.

- **On the [irlingo website](https://mortenmathiasen.github.io/irlingo/)**,
  search by manufacturer, model or type of device; each remote has a page with
  its keys or settings and how to send it.
- **In Home Assistant**, adding a remote can list only the manufacturers and
  remotes of one type, see [Adding a remote](home-assistant.md#adding-a-remote).
- **On GitHub**, open the manufacturer's folder in
  [conf/remotes](../conf/remotes), or press `t` on the repository's page and
  type the model, e.g. `RM-ED011`.
- **With the irlingo command**, `irlingo --remote sony/RM-ED011 --help` shows
  a remote's keys and settings.

Air conditioners are listed in [Usage](usage.md#setting-an-air-conditioner).
Many remotes of one manufacturer send the same codes, so a remote of another
model from the same manufacturer often works too: try its power key. When none
fits, record yours, see [Recording a remote](recording.md).

## Remotes confirmed on devices

The remotes are named after the remote control, not the device, and many devices use the remote of an earlier model: manufacturers keep their codes for years. These have been tried on the device, with every button that was tested working:

| Device | Remote | Photo | Notes |
|--------|--------|-------|-------|
| Sony TV KDL-55W805B | `sony/RM-ED011` | | the remote of an earlier Bravia; buttons added later, such as Netflix, are not in it |
| Sony AV receiver STR-DH510 | `sony/RM-AAU014` | | the remote of a receiver of the same series |
| LED candles with a remote for four candles | `generic/led_candles_4` | [photo](../conf/remotes/generic/led_candles_4.jpg) | [recorded](recording.md) from the remote; NEC codes, address 0x00 |
| LED calendar candle | `generic/led_calendar_candle` | | [recorded](recording.md) from the remote; NEC codes, address 0x00; its + and − send the same codes as OFF 2 and OFF 3 of `generic/led_candles_4` |

Has a remote worked for a device not listed here? Please [report it](https://github.com/mortenmathiasen/irlingo/issues/new?template=remote_works.yml), with the device's model and the buttons you tried.

## Photos of remotes

A remote can have a photo of the remote control next to it, with the same name: `conf/remotes/generic/led_candles_4.jpg` shows the remote of `conf/remotes/generic/led_candles_4.json`. Compare it with your own remote to see whether the remote fits, before trying the buttons. On GitHub, open the photo in the remote's folder.

| Remote | Photo |
|--------|-------|
| `generic/led_candles_4` | [led_candles_4.jpg](../conf/remotes/generic/led_candles_4.jpg) |

Photos are not installed with the remotes. To add one:

- take it from the front, so that every button can be read
- scale it to at most 800 pixels and 200 KB, as JPEG, PNG or WebP
- remove the EXIF data, which can hold the place and the camera
- add only a photo of exactly this remote, which you took yourself or may share

`tests/test_remote_photos.py` checks that each photo has its remote, is small enough and has no EXIF data.

## Adding remotes to an installation

An installation from the release packages already has every remote. `irlingo-remotes`, installed with irlingo, adds remotes from the archive of all remotes to an installation that has fewer, e.g. one built from source with `-DIRLINGO_REMOTES` (see below). It downloads the archive of the installed irlingo version from GitHub (and keeps it in `~/.cache/irlingo`), or uses one you downloaded:

```
irlingo-remotes available sony                 # remotes in the archive containing "sony"
sudo irlingo-remotes add sony                  # every Sony remote
sudo irlingo-remotes add samsung/AA59-00600A 'lg/AKB*'
irlingo-remotes installed                      # what is installed
sudo irlingo-remotes remove sony
sudo irlingo-remotes add all                   # everything: a 2.7 MB download, about 21 MB installed
```

| Command | |
|---------|--|
| `available [TEXT]` | list the remotes in the archive, optionally only those containing TEXT (case insensitive) |
| `installed` | list the installed remotes |
| `add REMOTE...` | install remotes |
| `remove REMOTE...` | remove installed remotes |

`REMOTE` is a manufacturer (`sony`), a remote (`sony/RM-ED009`), a pattern (`'samsung/AA59-*'`, quoted so the shell does not expand it) or `all`.

| Option | |
|--------|--|
| `--archive FILE` | use this `irlingo-remotes-*.tar.gz` instead of downloading it, e.g. on a Pi without internet access |
| `--dir DIR` | the remote directory to change (default: the installation's) |
| `--version VERSION` | the release to download the archive of (default: the installed version) |

When building from source, `-DIRLINGO_REMOTES` chooses the remotes `cmake --install` installs, see [Installation](installation.md#build-options).

## Your own remotes

irlingo finds remotes in `conf/remotes/` below the current directory before the installed ones, and `--remote` also takes a path. So a remote of your own can be:

- in the installation directory, e.g. `/usr/local/share/irlingo/conf/remotes/mybrand/aircon.json` (`--remote mybrand/aircon`),
- in `conf/remotes/` of the directory you run irlingo from, or
- anywhere, given by its path: `--remote /home/pi/remotes/aircon.json`.

A remote in the installation directory is replaced when you reinstall the same name with `irlingo-remotes`, so give your own remotes their own manufacturer directory or file name.

## Converting a LIRC configuration

[tools/lirc2irlingo.py](../tools/lirc2irlingo.py) converts LIRC configuration files (`lircd.conf`) to irlingo remotes. It needs only Python 3:

```
tools/lirc2irlingo.py convert -o conf/remotes my-remote.lircd.conf
tools/lirc2irlingo.py convert -o conf/remotes path/to/lirc-remotes/remotes      # a whole directory
```

| Option | |
|--------|--|
| `-o`, `--output DIR` | where to write the JSON files. A file is written as `DIR/<name>.json`; converting a directory keeps its subdirectories, so the LIRC database's `<manufacturer>/<remote>` layout is kept |
| `--report FILE` | write the remotes and keys that were skipped, and why, to FILE |

The converted remote has one feature, `key`, with a value for every button, and the [types](remote-format.md#types) of device it controls, guessed from the devices the LIRC file's header says the remote controls, its name and, failing those, its keys. A universal remote gets several types and a remote with no clue `other`; check and correct them in a remote of your own. Its encoder follows the LIRC 0.10.2 sources, so a key sends exactly what `irsend SEND_ONCE` sends, including the repeats the remote needs (`min_repeat`) and the gaps between them. `tools/lirc2irlingo.py verify PATH` compares the encoder with LIRC's own `irsimsend`, and `tools/lirc2irlingo.py simsend FILE` prints the pulses for a file as `irsimsend` would.

Not everything converts. [tools/lirc-remotes-report.txt](../tools/lirc-remotes-report.txt) lists what was skipped from the LIRC database, and why:
- remotes made for IR receivers (e.g. irman) that store scan codes instead of timings, and the rarely used RCMM, XMP, Grundig, B&O and serial encodings
- keys that need more than 1024 pulses and spaces, keys LIRC cannot send, and duplicate key names (the first one is used, as in LIRC)

Two LIRC 0.10.2 bugs are not copied: durations of 0 in a configuration break the alternation of pulses and spaces there, and raw remotes with a repeat code send the start of the raw code instead of the repeat code.

Raw recorded codes whose many different durations do not fit irlingo's symbols are rounded by at most 2%; LIRC itself accepts 30% when receiving. Remotes with a toggle bit (RC5, RC6 and others with `toggle_bit_mask`) get a [toggle](remote-format.md#toggle) section.

Remotes using Sony's protocol (SIRC) are converted to send every code at least 3 times, at 40 kHz unless the LIRC file gives a frequency. Sony devices ignore a code sent only once, as Sony's own remotes always repeat it, and their receivers are tuned to 40 kHz. Many LIRC files leave out `min_repeat` and the frequency, so LIRC itself sends such codes once at 38 kHz; a Sony TV tested with `sony/RM-ED011` switched on with 3 codes and ignored a single one. This concerns about 310 remotes, recognised by Sony's timing (a 2.4 ms header, 1.2 ms marks for 1 and 0.6 ms marks for 0), including universal remotes sending Sony codes.

Remotes using RCA's protocol are converted to use 58 kHz, and Philips RC5 and RC6 remotes 36 kHz, unless the LIRC file gives a frequency: receivers are tuned to their protocol's carrier, and LIRC uses 38 kHz for files that give none. RCA's protocol is recognised by its timing (4 ms header mark and space, 0.5 ms marks followed by 2 ms spaces for 1 and 1 ms for 0), RC5 and RC6 by LIRC's encoding flags. This concerns 31 RCA and 444 RC5 and RC6 remotes; for RCA, whose carrier is far from 38 kHz, it can make the difference between working and not.

## Deriving a remote from recorded codes

[tools/ir2irlingo.py](../tools/ir2irlingo.py) builds a remote from recorded codes and the settings each was sent for. It is made for air conditioners and similar remotes that send all settings in every code, but works for any remote whose codes use pulse distance or pulse width coding. It needs only Python 3.

### 1. Record

Record codes with an IR receiver (e.g. with `ir-ctl --receive` on a Pi with the `gpio-ir` overlay), or from software that generates them. For a remote with buttons, [tools/ircapture.py](recording.md) records them with an ESP32, including the carrier frequency, and writes this file. Write one code per line in a [JSON Lines](https://jsonlines.org/) file, with the settings it was sent for:

```
{"features": {"mode": "HEAT", "temperature": "21", "fan": "AUTO"}, "frequency": 38000, "durations": [3500, 1750, 435, 435, 435, 1300, ...]}
```

- `durations` alternate mark and space in microseconds, starting with a mark; a final space may be left out.
- `frequency` is optional (default 38000).
- Every line names the same features. Blank lines and lines starting with `#` are skipped.

The captures must contain:
- a base code: the first line,
- for every value of every feature, a code where only that feature differs from the base,
- random combinations of the features: about 300 for six features, and 1000 or more when settings interact (e.g. a temperature only some modes accept, or a fan speed forced in some modes).

### 2. Derive

```
tools/ir2irlingo.py captures.jsonl -o conf/remotes/mybrand/aircon.json --description "My air conditioner"
```

ir2irlingo prints the symbols, checksums and features it found. It then encodes every capture again and lists those the remote does not reproduce; the exit status is 1 if there are any. Fix the captures (often: record more combinations) and run it again.

### 3. Check

To see whether the remote also gets combinations right that were not recorded, record another set and check against it:
```
tools/ir2irlingo.py captures.jsonl --check more-captures.jsonl -o conf/remotes/mybrand/aircon.json
```

| Option | |
|--------|--|
| `-o`, `--output FILE` | the remote to write (default: standard output) |
| `--description TEXT` | the remote's description |
| `--dutycycle` | written into the remote |
| `--tolerance X` | relative difference of durations still counted as the same symbol (default 0.2) |
| `--tests N` | number of captures stored as test vectors (default 30) |
| `--check FILE` | captures to check the remote against, not used to derive it |
| `--fallback` | hard-code the recorded codes the remote does not reproduce |
| `--no-separators` | do not insert `-` between bytes |

### What it finds

ir2irlingo clusters the durations into symbols (`0`, `1`, headers, gaps), finds [checksums](remote-format.md#checksums) (sums, XORs, counts of set bits and CRCs of bytes or nibbles), gives each feature the bits its values change, finds values that force other features (e.g. a fan mode forcing a temperature) and writes those that only happen together with another value as [overrides](remote-format.md#overrides). Codes of another length, e.g. a short power off code, become [variants](remote-format.md#variants).

It cannot handle: RC5/RC6 style (Manchester) coding, codes without a final stop mark, CRCs wider than one byte, and checksums or settings it cannot describe. For those, `--fallback` hard-codes the recorded codes it does not reproduce: record every combination, because only recorded combinations are then sent exactly. That can be tens of thousands of codes and a remote of several megabytes.

A remote with a toggle bit (RC5, RC6) sends one of two codes in turn for each key. Mark the capture of a key's other code with `"toggled": true`, after its normal capture:
```
{"features": {"key": "POWER"}, "durations": [889, 889, 1778, ...]}
{"features": {"key": "POWER"}, "durations": [889, 1778, 889, ...], "toggled": true}
```
The remote, of keys only, then sends every code as recorded, the toggled codes in its [toggle](remote-format.md#toggle) section. [Recording in Home Assistant](home-assistant.md#recording-a-remote) writes such captures for these remotes.

## Converting SmartIR's code files

[tools/smartir2irlingo.py](../tools/smartir2irlingo.py) converts the code files of [SmartIR](https://github.com/smartHomeHub/SmartIR) (MIT license) to irlingo remotes. irlingo's remotes with `"source": {"smartir": ...}` are converted from SmartIR 1.18.3 with it; [SmartIR's code files in irlingo](smartir-codes.md) lists the remote of each file. It needs only Python 3:

```sh
git clone --depth 1 https://github.com/smartHomeHub/SmartIR
tools/smartir2irlingo.py -j 8 --known conf/remotes -o conf/remotes --report report.jsonl \
    --markdown doc/smartir-codes.md SmartIR/codes/climate SmartIR/codes/media_player SmartIR/codes/fan SmartIR/codes/light
```

It decodes the codes (Broadlink's Base64, Hex and Pronto, ESPHome's and LOOKin's raw timings) and derives a remote from them with ir2irlingo, as recording a remote in Home Assistant does, and writes it only when it sends every code of the file:

- An air conditioner gets the features `power` (when the file has an off code), `mode`, `temperature`, `fan` and `swing`, its codes built from the protocol ir2irlingo finds. Codes it cannot explain are kept as recorded, as [overrides](remote-format.md#overrides); the report counts them. A few odd codes, at most 5 % of a file, recordings with bits wrong or cut short, are left out as glitches, their settings built from the protocol. Temperatures above 40 are Fahrenheit: the remote gets `"temperatureunit": "F"`.
- An *on* code, which SmartIR sends before a setting when the unit is off, becomes an override of power ON with its power bits where the settings' codes lack them, and is left out where it is a frame of its own or adds nothing; the remote's description says which.
- TVs, fans and lights get a key per command, e.g. `KEY_VOLUMEUP`, a TV's sources (`HDMI_1`) and a fan's speeds (`FORWARD_HIGH`).
- The carrier is that of most of irlingo's remotes of the manufacturer, e.g. 36.7 kHz for Panasonic's air conditioners, else 38 kHz, as Broadlink's codes have none.
- With `--known`, a remote that sends at least half of its codes like one of irlingo's remotes (other than those converted from SmartIR before), or like another converted one, is left out as a duplicate; the one with more codes is kept, with the other's models.

Files of Xiaomi's IR remote (a compressed format) and of MQTT, and radio remotes, are reported as not convertible.

## Air conditioners supported by arduino-heatpumpir

The [arduino-heatpumpir](https://github.com/ToniA/arduino-heatpumpir) library knows the protocols of 46 air conditioner and heat pump models, and irlingo has a remote for each of them, e.g. `daikin/hvac_daikin` or `mitsubishi/hvac_mitsubishi_fd` (the list is in [Usage](usage.md#setting-an-air-conditioner)). Each remote's description names the library's model. The 44 derived remotes ship with irlingo since 3.3.0; before that, only `hvac_nibe` and `hvac_carrier_nqv` did.

[tools/heatpumpir](../tools/heatpumpir) records the library's codes as captures, and ir2irlingo derived 44 of the remotes from them. To derive one again, e.g. after a change in the library, build the recorder against a checkout of the library (GPL-2.0, not part of irlingo):

```
git clone https://github.com/ToniA/arduino-heatpumpir.git
cmake -S tools/heatpumpir -B build/heatpumpir -DHEATPUMPIR_DIR=$PWD/arduino-heatpumpir
cmake --build build/heatpumpir
build/heatpumpir/heatpumpir_capture list                    # the models
build/heatpumpir/heatpumpir_capture gree 3000 1 > gree.jsonl
build/heatpumpir/heatpumpir_capture gree 1000 2 > gree-check.jsonl
tools/ir2irlingo.py gree.jsonl --check gree-check.jsonl -o conf/remotes/gree/hvac_gree.json
```

`heatpumpir_capture MODEL [COUNT [SEED]]` records the base code, every single change and COUNT random combinations; `heatpumpir_capture MODEL all` records every combination. Models that send the time of day get 00:00.

ir2irlingo derives a remote that sends the same codes as the library for 44 of the models. irlingo's remotes were derived from arduino-heatpumpir 1.0.42 with 1000 random combinations (seed 1; 3000 for `hisense_aud`) and checked against 1000 others (seed 2), each with 30 test vectors. The remaining two, Nibe and Carrier NQV, are written from the library's source as `nibe/hvac_nibe` and `carrier/hvac_carrier_nqv`.

## Air conditioners from infrared-protocols

[infrared-protocols](https://github.com/home-assistant-libs/infrared-protocols) (MIT) is the library behind Home Assistant's infrared integrations. irlingo's LG, Haier Tundra, TCL112 and Whirlpool DG11J1 remotes are written from its source by [tools/infrared_protocols/derive.py](../tools/infrared_protocols/derive.py), which also compares the code of every combination of feature values with the library's: each must be identical, timings included. Its test vectors are the library's captures from real remotes (LG and TCL), the remote's default setting and every single change of it. CI repeats the comparison with the library version named in the remotes. To derive them again, e.g. after a change in the library:

```
git clone https://github.com/home-assistant-libs/infrared-protocols.git
PYTHONPATH=$PWD/infrared-protocols python3 tools/infrared_protocols/derive.py
```

The library version is named in each remote's description: 10.9.0, the version Home Assistant 2026.12 uses.

## Air conditioners from ESPHome

[ESPHome](https://esphome.io/components/climate/climate_ir/) has IR climate platforms for many air conditioners, several of them with protocols the libraries above lack. irlingo has 34 remotes derived from them, listed in [Usage](usage.md#setting-an-air-conditioner), in the same way as the arduino-heatpumpir remotes: [tools/esphome_climate_ir](../tools/esphome_climate_ir) records the codes the platforms send, and ir2irlingo derives the remotes from them. Where a platform sends what an irlingo remote already sends (`fujitsu_general` for ARRAH2E and `friedrich`: `fujitsu/hvac_fujitsu_awyz`; `panasonic_ir` for PKE: `panasonic/hvac_panasonic_jke`; `toshiba` for RAS-B10N3KV2, with other timings: `toshiba/hvac_toshiba_esphome`), there is no second remote; the descriptions say so. A name with `_esphome` marks a remote whose name was taken by another remote of the same brand, which sends other codes.

The recorder compiles ESPHome's own core, climate, remote_base and platform sources, unchanged, for ESPHome's `host` platform, with a `defines.h` written for irlingo; a transmitter there records the marks and spaces. Each code is what a newly set up climate entity sends when Home Assistant sets it to that state: a climate call with the mode, target temperature and, where they differ from the entity's, fan mode, swing mode and preset. The features come from the entity's traits; values that send nothing different are left out. ESPHome is not part of irlingo (its C++ code is GPL-3.0); build the recorder against a checkout of a release:

```
git clone --depth 1 --branch 2026.12.1 https://github.com/esphome/esphome.git
cmake -S tools/esphome_climate_ir -B build/esphome_climate_ir -DESPHOME_DIR=$PWD/esphome
cmake --build build/esphome_climate_ir
build/esphome_climate_ir/esphome_climate_ir_capture list                # the remotes
build/esphome_climate_ir/esphome_climate_ir_capture coolix 1000 1 > coolix.jsonl
build/esphome_climate_ir/esphome_climate_ir_capture coolix all > coolix-all.jsonl
tools/ir2irlingo.py coolix.jsonl --check coolix-all.jsonl -o conf/remotes/midea/hvac_midea_coolix.json
```

`esphome_climate_ir_capture REMOTE [COUNT [SEED]]` records the base code, every single change and COUNT random combinations; `esphome_climate_ir_capture REMOTE all` records every combination. A remote is a platform, or a platform's model, e.g. `gree_yan`. irlingo's remotes were derived from ESPHome 2026.12.1 with 1000 random combinations (seed 1; 3000 for `remko_ar715`) and checked against every combination, or 3000 other random ones (seed 2) for `daikin` and `mitsubishi`: each is sent identically, timings included, by ir2irlingo's encoder and by irlingo's.

[ESPHome's air conditioners in irlingo](esphome-codes.md) gives the remote of each platform and model, written by `tools/esphome_codes.py` from the remotes' descriptions; run it after adding one.

The platforms `airton`, `daikin_arc`, `hitachi_ac344`, `midea_ir`, `samsung`, `siemens_ira211`, and the `toshiba` models RAC-PT1411HWRU and RAS-25J2KVSG-ND have no irlingo remote yet: ir2irlingo could not derive one that sends all their codes.

## Air conditioners from IRremoteESP8266

[IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) is the library Tasmota and many Arduino sketches send air conditioner codes with. irlingo has 51 remotes derived from version 2.9.0 of it, in the same way as the arduino-heatpumpir remotes; [IRremoteESP8266's air conditioners in irlingo](irremoteesp8266-codes.md) gives the remote of each of its protocols and models, written by `tools/irremoteesp8266_codes.py` from the remotes' descriptions. Where a protocol sends, for each mode, temperature and fan speed, the codes another irlingo remote already sends, there is no second remote; the page names that remote. A name with `_irremoteesp8266` marks a remote whose name was taken by another remote of the same brand, which sends other codes.

[tools/irremoteesp8266](../tools/irremoteesp8266) records the codes the library's `IRac` class sends for a state: the library's sources are compiled for the host with its unit-test sender replaced by one that records the marks and spaces. Some protocols send a button, e.g. Coolix's swing or Midea's turbo, as a message of its own after the settings; irlingo's remotes have such a feature as `KEEP`/`TOGGLE`, and Home Assistant shows a button for it (see [Toggle buttons](home-assistant.md#toggle-buttons)). The library is not part of irlingo (LGPL-2.1); build the recorder against a checkout of a release:

```
git clone --depth 1 --branch v2.9.0 https://github.com/crankyoldgit/IRremoteESP8266.git
cmake -S tools/irremoteesp8266 -B build/irremoteesp8266 -DIRREMOTEESP8266_DIR=$PWD/IRremoteESP8266
cmake --build build/irremoteesp8266
build/irremoteesp8266/irremoteesp8266_capture list                  # the protocols and models
build/irremoteesp8266/irremoteesp8266_capture coolix all > coolix-all.jsonl
tools/ir2irlingo.py coolix-all.jsonl -o conf/remotes/midea/hvac_midea_coolix_irremoteesp8266.json
```

`irremoteesp8266_capture REMOTE [COUNT [SEED]]` records the base code, every single change, every single change from each value that sends a code of another length, and COUNT random combinations; `irremoteesp8266_capture REMOTE all` records every combination (with at most one button pressed). irlingo's remotes were derived from every combination where there are at most 60000, else from 1000 random combinations (seed 1) checked against 1000 others (seed 2): each is sent identically, timings included.

Protocols left out: York, which the library cannot send as an air conditioner, and those for which ir2irlingo could not derive a small remote that sends all their codes: Airton, Argo WREM2, Corona, Haier 160 and 176, Hitachi AC296, LG AKB73757604 and AKB74955603, Midea, Mirage KKG29AC1 and the Sharp models, e.g. because their checksum or the way their settings interact is beyond what ir2irlingo derives, or because their codes depend on the state before.

## Writing a remote by hand

A remote is a JSON file describing the symbols, a template code and what each feature value changes in it. To find out what a remote sends, record it with an IR receiver, e.g. with the [IR decoder for Arduino](https://github.com/ToniA/Raw-IR-decoder-for-Arduino), as was done for [panasonic/hvac_panasonic](../conf/remotes/panasonic/hvac_panasonic.pdf). The [Remote file format](remote-format.md) describes every setting, with a worked example. Test a new remote with `--verbose=DEBUG`, which shows the code sent, and add the codes your real remote sends as [test vectors](remote-format.md#tests).
