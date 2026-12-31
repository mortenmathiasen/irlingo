# Usage

This guide is about the `irlingo` command on a Raspberry Pi. On Windows, macOS
or another Linux computer, through a Pi or an ESPHome device on the network,
see [The irlingo command on Windows, macOS and Linux](cli-remote-devices.md);
the options are the same, with `--device`. In Home Assistant see
[irlingo in Home Assistant](home-assistant.md), on a common microcontroller
[irlingo on ESPHome](esphome.md).

- [Command line](#command-line)
- [Choosing the transmitter](#choosing-the-transmitter)
- [Choosing a remote](#choosing-a-remote)
- [Features: keys and settings](#features-keys-and-settings)
- [Sending a key of a TV or other device](#sending-a-key-of-a-tv-or-other-device)
- [Setting an air conditioner](#setting-an-air-conditioner)
- [Remotes with a toggle bit](#remotes-with-a-toggle-bit)
- [Sending a raw code](#sending-a-raw-code)
- [Receiving codes](#receiving-codes)
- [Recording, identifying and sharing a remote](#recording-identifying-and-sharing-a-remote)
- [Output and logging](#output-and-logging)
- [Exit status](#exit-status)

## Command line

```
irlingo --remote REMOTE [--feature NAME=VALUE]... [--transmitter TRANSMITTER] [--verbose LEVEL]
irlingo --remote REMOTE --help
irlingo --list
irlingo --help
irlingo --send-raw FREQUENCY DURATIONS [--transmitter TRANSMITTER]
irlingo --receive [--receiver RECEIVER] [--carrier RECEIVER]
irlingo --record MANUFACTURER/NAME --feature NAME=VALUES... [--type TYPE] [--frequency HZ] [--replace]
irlingo --identify
irlingo --share MANUFACTURER/NAME
irlingo --device DEVICE (--remote ... | --send-raw ... | --receive | --record ... | --identify)
irlingo --discover | --add-device NAME URL | --devices | --remove-device NAME
```

| Option | Meaning |
|--------|---------|
| `--remote`, `-r REMOTE` | the remote to use, see [Choosing a remote](#choosing-a-remote) |
| `--feature`, `-f NAME=VALUE` | a key or setting to send; give it once per feature |
| `--transmitter`, `-t TRANSMITTER` | where to send, see [Choosing the transmitter](#choosing-the-transmitter) |
| `--verbose`, `-v LEVEL` | how much to log: `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL` (the default) or `NOTHING` |
| `--list`, `-l` | list every remote irlingo can find |
| `--help`, `-h` | without `--remote`: usage and the number of remotes; after `--remote`: the features of that remote |
| `--send-raw FREQUENCY DURATIONS` | send any code without a remote, see [Sending a raw code](#sending-a-raw-code) |
| `--receive` | print every code an IR receiver picks up, see [Receiving codes](#receiving-codes) |
| `--receiver RECEIVER` | the LIRC device of the IR receiver for `--receive`; by default every one found |
| `--carrier RECEIVER` | the LIRC device of a TSMP learning receiver, which measures the carrier |
| `--record MANUFACTURER/NAME` | record a remote, see [Recording, identifying and sharing a remote](#recording-identifying-and-sharing-a-remote) |
| `--identify` | list the remotes that send the code of a key you press |
| `--share MANUFACTURER/NAME` | print a link to share a recorded remote with irlingo |
| `--device`, `-d DEVICE` | send, receive, record or identify through another Pi or an ESPHome device, see [The irlingo command on Windows, macOS and Linux](cli-remote-devices.md) |
| `--discover` | list the Pis with `irlingo --serve` and the ESPHome devices on the network |
| `--add-device NAME URL` | name a device, ask for its token or key and pin its certificate or host key |
| `--devices`, `--remove-device NAME` | list the devices added; forget one |

`--remote` must come before the `--feature` options. Each run sends one code; run irlingo again for the next key.

## Choosing the transmitter

The transmitter belongs to the installation, not to a remote: every remote is sent through the same IR LED. TRANSMITTER is the LIRC device of the [kernel IR driver](installation.md#how-irlingo-sends), `/dev/lirc0` by default; the pin is set by the `gpio-ir-tx` overlay.

Give it with `--transmitter`, or set `IRLINGO_TRANSMITTER` once, e.g. in `/etc/environment` or the script calling irlingo; `--transmitter` wins over `IRLINGO_TRANSMITTER`. Most installations need neither: only when a receiver overlay is enabled too, the transmitter can be `/dev/lirc1`, see [Installation](installation.md#enabling-the-kernel-ir-transmitter).

```
irlingo --remote sony/RM-ED011 --feature key=KEY_POWER --transmitter /dev/lirc1
IRLINGO_TRANSMITTER=/dev/lirc1 irlingo --remote sony/RM-ED011 --feature key=KEY_POWER
```

A pin number instead of a device stops irlingo with a message pointing to the overlay.

Up to irlingo 3.6 the remote files set the transmitter (`"transmitter": {"outpin": 17}` or `{"device": "/dev/lirc1"}`). irlingo 3.7 still used it, with a warning; irlingo 4.0 ignores it and only warns. Move the value to `--transmitter` or `IRLINGO_TRANSMITTER` and delete `"transmitter"` from your own remote files.

## Choosing a remote

Remotes are JSON files in a `conf/remotes/` directory, one subdirectory per manufacturer. irlingo looks in two places, in this order:

1. `conf/remotes/` below the current directory, for remotes of your own or a checkout of the source
2. the installation directory: `/usr/local/share/irlingo/conf/remotes/`, or `/usr/share/irlingo/conf/remotes/` for the release packages

`REMOTE` can be:

| Form | Example | |
|------|---------|--|
| manufacturer and model | [`sony/RM-ED011`](https://mortenmathiasen.github.io/irlingo/m/sony/RM-ED011.html) | as `irlingo --list` prints it |
| file name only | `RM-ED011`, `hvac_panasonic` | when it is unique among all remotes; otherwise irlingo lists the matching remotes |
| path to a file | `./my-aircon.json`, `/home/pi/remotes/tv.json` | any JSON file, also outside the remote directories |

Find a remote on the [irlingo website](https://mortenmathiasen.github.io/irlingo/), which searches by manufacturer, model or type of device and shows each remote's keys or settings, or with `--list`:
```
irlingo --list | grep -i samsung
irlingo --list | wc -l
```

The release packages contain all remotes. If your remote is not there, convert a LIRC file or record it, see [Managing remotes](remotes.md).

## Features: keys and settings

What a remote can send is described by its *features*. Each feature has a name and a list of values. Show them with `--help` after the remote:
```
$ irlingo --remote sony/RM-ED011 --help
Features in config file /usr/share/irlingo/conf/remotes/sony/RM-ED011.json:
       key:
              KEY_POWER
              KEY_MUTE
              KEY_VOLUMEUP
              ...
```

Names and values are case sensitive and must be written exactly as listed.

## Sending a key of a TV or other device

Remotes converted from LIRC have a single feature, `key`, with a value for each button:
```
sudo irlingo --remote sony/RM-ED011 --feature key=KEY_POWER
sudo irlingo --remote sony/RM-ED011 --feature key=KEY_VOLUMEUP
```

The code includes the repeats the original remote sends with a short press, so one run is one button press. To press a button several times, run irlingo several times, e.g. five steps of volume:
```
for i in 1 2 3 4 5; do sudo irlingo -r sony/RM-ED011 -f key=KEY_VOLUMEUP; sleep 0.3; done
```

## Setting an air conditioner

![A heat pump in a summer house, set from a tablet](remote-sommerhus.png)

An air conditioner remote sends all its settings in every code, so the features are its settings, and one command sets everything at once:
```
$ irlingo --remote hvac_panasonic --help
Features in config file /usr/share/irlingo/conf/remotes/panasonic/hvac_panasonic.json:
       temperature:
              8
              10
              16
              ...
              30
       mode:
              AUTO
              HEAT
              COOL
              FAN
              OFF
       option:
              AUTO
              QUIET
              POWERFUL
       fan:
              AUTO
              VERYSLOW
              ...
       updown:
              ...
       leftright:
              ...

$ sudo irlingo --remote hvac_panasonic --feature mode=HEAT --feature temperature=21 \
      --feature option=AUTO --feature fan=AUTO --feature updown=HIGH --feature leftright=MIDDLE
```

A feature you leave out keeps the value in the remote's template, which is the remote's default setting, not the device's current one: the device does not tell irlingo its state. Give every feature you care about in every command.

Features are applied in the order they appear in the remote file, not the order on the command line, so where two features set the same bits the one later in the file wins. Remotes use this to copy the real remote's behaviour, e.g. for `hvac_panasonic` `mode=FAN` always sends 27 degrees and `option=QUIET` sets the fan speed. Some remotes also have *overrides* that apply only to combinations, e.g. a fan mode that is forced only while the power is on. Giving the same feature twice uses the last value.

irlingo has 353 air conditioner and heat pump remotes, named `hvac_*`; 216 of them are converted from SmartIR, named `*_smartirNNNN`. The release packages contain all of them.

Since irlingo 3.3.0: the 44 remotes for arduino-heatpumpir's models besides `hvac_nibe` and `hvac_carrier_nqv`. With an older version, copy the JSON file from [conf/remotes](../conf/remotes) and give its path to `--remote`.

`panasonic/hvac_panasonic` was reverse engineered from a Panasonic remote (e.g. JKE models), with the features temperature, mode, option, fan, updown and leftright.

Since irlingo 3.10.0: five remotes written from [infrared-protocols](https://github.com/home-assistant-libs/infrared-protocols), the library behind Home Assistant's infrared integrations, see [Managing remotes](remotes.md#air-conditioners-from-infrared-protocols). They send exactly what the library sends and have `power`, `mode`, `temperature` and `fan`, and the louvres and options of the protocol; only the LG and TCL codes have been compared with captures from a real remote.

| Remote | Devices |
|--------|---------|
| `haier/hvac_haier_tundra` | Haier air conditioners with the Tundra protocol; also `vertical` and `horizontal` (FIXED, SWING), `health`, `option` (QUIET, TURBO) and `unit` (A, B for paired units) |
| `lg/hvac_lg` | LG air conditioners (LG2 protocol), as Home Assistant's LG Infrared integration sends them |
| `tcl/hvac_tcl112` | TCL air conditioners with the TCL112 protocol, in half degrees from 16 to 31; also `vertical` (FIXED, SWING) |
| `whirlpool/hvac_whirlpool_dg11j1_3a` | Whirlpool air conditioners with remote DG11J1-3A, 18 to 32 degrees |
| `whirlpool/hvac_whirlpool_dg11j1_91` | Whirlpool air conditioners with remote DG11J1-91, 16 to 30 degrees |

The Whirlpool remote's power and swing buttons toggle, so a code does not say whether the unit is on: `power=TOGGLE` and `swing=TOGGLE` press them along with the settings, `power=OFF` sends the remote's off code, and without them (`KEEP`, the default) a code only changes the settings of a running unit. Home Assistant's climate entity for these remotes therefore has no off mode; switch the unit with `remote.send_command` and `power=TOGGLE` or `power=OFF`.

Since irlingo 3.15.0: 34 remotes send what [ESPHome](https://esphome.io/components/climate/climate_ir/)'s IR climate platforms send, see [Managing remotes](remotes.md#air-conditioners-from-esphome). They have `power`, `mode`, `temperature` and `fan` (AUTO, LOW, MEDIUM, HIGH unless listed), and the swing and presets of the platform. They match ESPHome's codes, but have not been tried on the air conditioners themselves; please report what works. A name ending in `_esphome` sends other codes than the irlingo remote without it, e.g. `gree/hvac_gree_yan_esphome` and `gree/hvac_gree_yan`: if one does not work, try the other. The table, and the description in each remote's file, name the remotes that send the same or some of the same codes.

| Remote | Devices |
|--------|---------|
| `ballu/hvac_ballu_ykr` | Ballu air conditioners with the YKR-K/002E remote; 16 to 32 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH) |
| `daikin/hvac_daikin_brc` | Daikin air conditioners with BRC4C IR controllers; 60 to 90 °F as 15.6 to 32.1 degrees in half degrees; also `fan` (LOW, MEDIUM, HIGH), `swing` (OFF, BOTH) |
| `daikin/hvac_daikin_esphome` | Daikin air conditioners; 10 to 30 degrees in half degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH), `swing` (OFF, VERTICAL, HORIZONTAL, BOTH), `preset` (NONE, BOOST, COMFORT, ECO, SLEEP, ACTIVITY). Shares some codes with `daikin/hvac_daikin` (arduino-heatpumpir's), which has other presets and vane positions |
| `delonghi/hvac_delonghi` | De'Longhi portable air conditioners, e.g. PAC WE 120HP; 17 to 32 degrees, in HEAT 13 to 27 |
| `emmeti/hvac_emmeti` | Emmeti air conditioners; 16 to 30 degrees; also `vertical` (FIXED, SWING) |
| `fujitsu/hvac_fujitsu_arrew4e` | Fujitsu General air conditioners with the AR-REW4E remote; 16 to 30 degrees in half degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH), `swing` (OFF, VERTICAL, HORIZONTAL, BOTH) |
| `gree/hvac_gree_esphome` | Gree air conditioners, generic model; 16 to 30 degrees. Other codes than `gree/hvac_gree` (arduino-heatpumpir's); if one does not work, try the other |
| `gree/hvac_gree_yaa1fb8` | Gree air conditioners with the YAA1FB8 remote; 16 to 30 degrees; also `vertical` (FIXED, SWING), `preset` (NONE, SLEEP) |
| `gree/hvac_gree_yaa_esphome` | Gree air conditioners with the YAA remote; 16 to 30 degrees; also `swing` (OFF, VERTICAL, BOTH). Other codes than `gree/hvac_gree_yaa` (arduino-heatpumpir's); shares half its codes with `gree/hvac_gree_yac_esphome` |
| `gree/hvac_gree_yac1fb9` | Gree air conditioners with the YAC1FB9 remote; 16 to 30 degrees; also `swing` (OFF, VERTICAL, BOTH), `preset` (NONE, SLEEP) |
| `gree/hvac_gree_yac_esphome` | Gree air conditioners with the YAC remote; 16 to 30 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH). Other codes than `gree/hvac_gree_yac` (arduino-heatpumpir's); sends all codes of `gree/hvac_gree_yaa_esphome`, plus horizontal swing |
| `gree/hvac_gree_yag` | Gree air conditioners with the YAG remote; 16 to 30 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH) |
| `gree/hvac_gree_yan_esphome` | Gree air conditioners with the YAN remote; 16 to 30 degrees; also `vertical` (FIXED, SWING). Other codes than `gree/hvac_gree_yan` (arduino-heatpumpir's); shares some codes with `electrolux/hvac_electrolux_yal` |
| `gree/hvac_gree_yaw1f` | Gree air conditioners with the YAW1F remote; 16 to 30 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH) |
| `gree/hvac_gree_yb1fa` | Gree air conditioners with the YB1FA remote; 16 to 30 degrees; also `vertical` (FIXED, SWING). Shares half its codes with `gree/hvac_gree_yx1ff` |
| `gree/hvac_gree_yx1ff` | Gree air conditioners with the YX1FF remote; 16 to 30 degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH), `vertical` (FIXED, SWING), `preset` (NONE, SLEEP). Sends the codes of `gree/hvac_gree_yb1fa`, plus QUIET and SLEEP |
| `hitachi/hvac_hitachi_ac424` | Hitachi air conditioners with the AC424 protocol; modes COOL, HEAT, DRY, FAN; 16 to 32 degrees; also `horizontal` (FIXED, SWING) |
| `islandaire/hvac_islandaire` | Islandaire packaged terminal air conditioners; modes COOL, HEAT, FAN; 61 to 88 °F, named in Celsius (16.1 to 31.1); also `fan` (AUTO, LOW, HIGH) |
| `midea/hvac_midea_coolix` | Air conditioners with the Coolix protocol, which many Midea-made units understand, 17 to 30 degrees; also `swing` (KEEP, TOGGLE). Sends the codes of `carrier/hvac_carrier_mca`, plus the swing button; shares most codes with `midea/hvac_midea` |
| `mistral/hvac_mistral` | Mistral split air conditioners, e.g. MHFE1126A with the MR112C remote; 16 to 30 degrees |
| `mitsubishi/hvac_mitsubishi_esphome` | Mitsubishi Electric air conditioners; 16 to 31 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH), `preset` (NONE, BOOST, ECO, SLEEP). Other codes than the `mitsubishi/hvac_mitsubishi_*` remotes (arduino-heatpumpir's); if one does not work, try another |
| `noblex/hvac_noblex` | Noblex air conditioners; 16 to 30 degrees; also `vertical` (FIXED, SWING) |
| `panasonic/hvac_panasonic_ckp_esphome` | Panasonic air conditioners with the CKP remote, whose power button toggles; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY). Other codes than `panasonic/hvac_panasonic_ckp` (arduino-heatpumpir's); if one does not work, try the other |
| `panasonic/hvac_panasonic_dke_esphome` | Panasonic air conditioners with the DKE remote; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY). Other codes than `panasonic/hvac_panasonic_dke` (arduino-heatpumpir's); if one does not work, try the other |
| `panasonic/hvac_panasonic_jke_esphome` | Panasonic air conditioners with the JKE remote; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY). Other codes than `panasonic/hvac_panasonic_jke` (arduino-heatpumpir's) and `panasonic/hvac_panasonic`; if one does not work, try another |
| `panasonic/hvac_panasonic_lke_esphome` | Panasonic air conditioners with the LKE remote; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY). Other codes than `panasonic/hvac_panasonic_lke` (arduino-heatpumpir's); if one does not work, try the other |
| `panasonic/hvac_panasonic_nke_esphome` | Panasonic air conditioners with the NKE remote; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY). Other codes than `panasonic/hvac_panasonic_nke` (arduino-heatpumpir's); if one does not work, try the other |
| `panasonic/hvac_panasonic_rkr` | Panasonic air conditioners with the RKR remote; 16 to 30 degrees; also `fan` (AUTO, LOW, MEDIUM, HIGH, MINIMUM, MAXIMUM), `vertical` (FIXED, SWING), `preset` (NONE, AWAY) |
| `pioneer/hvac_pd_pioneer` | Pioneer air conditioners; 16 to 31 degrees; also `swing` (OFF, VERTICAL, HORIZONTAL, BOTH), `preset` (NONE, ECO) |
| `remko/hvac_remko_ar715` | Remko RKL 490, 491, 494 and 495 with the AR-715 remote (1613138), also Fischer ClimaButler, TROTEC PAC 4600, Novamatic CL 990 and CL 1590, Rexair C15000N and freecom; cooling only, 16 to 30 degrees; also `vertical` (FIXED, SWING) |
| `toshiba/hvac_toshiba_esphome` | Toshiba air conditioners, generic model; 17 to 30 degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH). Also the RAS-B10N3KV2, whose ESPHome model sends the same codes. Other codes than `toshiba/hvac_toshiba` (arduino-heatpumpir's); shares most codes with `toshiba/hvac_toshiba_daiseikai` |
| `toshiba/hvac_toshiba_ras_2819t` | Toshiba air conditioners with the RAS-2819T remote; 18 to 30 degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH) |
| `toshiba/hvac_toshiba_seiya` | Toshiba Seiya air conditioners; 17 to 30 degrees; also `fan` (AUTO, QUIET, LOW, MEDIUM, HIGH), `swing` (VERTICAL, HORIZONTAL, BOTH) |
| `whynter/hvac_whynter` | Whynter portable air conditioners; modes COOL, HEAT, DRY, FAN; 16 to 32 degrees; also `fan` (LOW, MEDIUM, HIGH) |

The Coolix remote's swing button is a code of its own, which switches the swing on or off: `swing=TOGGLE` sends it instead of the settings, as ESPHome does when the swing mode changes. The De'Longhi code holds the temperature as an offset from 17 degrees (12 in HEAT), so ESPHome, and this remote, send 32 for a lower temperature (27 for a higher one in HEAT).

Since irlingo 4.3.0: 51 remotes send what the [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) library, which Tasmota also uses, sends for its air conditioner protocols, see [Managing remotes](remotes.md#air-conditioners-from-irremoteesp8266); [IRremoteESP8266's air conditioners in irlingo](irremoteesp8266-codes.md) lists them by the library's protocol and model, also the protocols whose codes another irlingo remote sends. Each has the settings the protocol has: `power`, `mode`, `temperature` (in half degrees where the protocol has them), `fan`, `vertical` and `horizontal`, and the options `quiet`, `turbo`, `econo`, `light`, `filter`, `clean`, `beep` and `sleep` (OFF, ON). An option the remote sends as a button of its own after the settings, e.g. Toshiba's or Fujitsu's turbo, has the values `KEEP` and `TOGGLE` instead, and `TOGGLE` sends the button. They match the library's codes, but have not been tried on the air conditioners themselves; please report what works.

The other 46 below send what the [arduino-heatpumpir](https://github.com/ToniA/arduino-heatpumpir) library sends for its models, see [Managing remotes](remotes.md#air-conditioners-supported-by-arduino-heatpumpir). They all have the same features: `power` (ON, OFF), `mode` (AUTO, HEAT, COOL, DRY, FAN), `fan` (AUTO and speeds), `temperature`, `vertical` and `horizontal` (vane positions); the values depend on the model, see `--help`. They match the library's codes, but most have not been tried on the air conditioner itself; please report what works.

| Remote | Devices |
|--------|---------|
| `aux/hvac_aux` | AUX air conditioners, also Hyundai H-AR21-07H / H-AR16-09H (remote YKR-P/002E) |
| `ballu/hvac_ballu` | Ballu air conditioners |
| `carrier/hvac_carrier_mca` | Carrier MCA air conditioners; Coolix codes, as `midea/hvac_midea_coolix` |
| `carrier/hvac_carrier_nqv` | Carrier NQV, 42NQV035G / 38NYV035H2 (remote WH-L05SE) |
| `daikin/hvac_daikin` | Daikin RXS25G2V1B / FVXS25FV1B (remote ARC452A1); shares some codes with `daikin/hvac_daikin_esphome` |
| `daikin/hvac_daikin_arc417` | Daikin air conditioners with remote ARC417 |
| `daikin/hvac_daikin_arc480` | Daikin air conditioners with remote ARC480A14 |
| `electrolux/hvac_electrolux_yal` | Electrolux air conditioners with remote YAL; shares some codes with `gree/hvac_gree_yan_esphome` |
| `fuego/hvac_fuego` | Fuego air conditioners |
| `fujitsu/hvac_fujitsu_awyz` | Fujitsu Nocria AWYZ14 (remote AR-PZ2), also remotes RY3-AR and AR-RCE1E; also what ESPHome sends for Fujitsu ARRAH2E and Friedrich |
| `gree/hvac_gree` | Gree air conditioners; other codes than `gree/hvac_gree_esphome` |
| `gree/hvac_gree_yaa` | Gree YAA, e.g. Tosot T18H-SN/I and Tadiran (remote YAA1FB); other codes than `gree/hvac_gree_yaa_esphome` |
| `gree/hvac_gree_yac` | Gree air conditioners with remote YAC; other codes than `gree/hvac_gree_yac_esphome` |
| `gree/hvac_gree_yan` | Gree YAN, e.g. Vaillant VAI8 (remote YAN1F1); other codes than `gree/hvac_gree_yan_esphome` |
| `gree/hvac_gree_yt` | Gree air conditioners with remote YT |
| `hisense/hvac_hisense_aud` | Hisense AUD (remotes Y-H1-01, Y-H1-02(E), Y-J1, Y-E4-07) |
| `hitachi/hvac_hitachi` | Hitachi air conditioners |
| `hyundai/hvac_hyundai` | Hyundai air conditioners (remote Y512F2), probably a generic Gree model |
| `ivt/hvac_ivt` | IVT AY-XP12FR-N (remote CRMC-A673JBEZ) |
| `midea/hvac_midea` | Midea MSR1-12HRN1-QC2 (remote RG51M1/E), also Ultimate and Onnline models |
| `mitsubishi/hvac_mitsubishi_fa` | Mitsubishi Electric FA series |
| `mitsubishi/hvac_mitsubishi_fd` | Mitsubishi Electric MSZ FD-25 / FD-35 and FH series (remote KM09D 0052376) |
| `mitsubishi/hvac_mitsubishi_fe` | Mitsubishi Electric FE series |
| `mitsubishi/hvac_mitsubishi_kj` | Mitsubishi Electric KJ series |
| `mitsubishi/hvac_mitsubishi_msc` | Mitsubishi Electric MSC-GA20VB / GA25VB / GA35VB (remote KP1A) |
| `mitsubishi/hvac_mitsubishi_msy` | Mitsubishi Electric MSY series |
| `mitsubishi/hvac_mitsubishi_sez` | Mitsubishi Electric SEZ-KDxx ducted units |
| `mitsubishi_heavy/hvac_mitsubishi_heavy_fdtc` | Mitsubishi Heavy FDTCxxVF (remote PJA502A704AA) |
| `mitsubishi_heavy/hvac_mitsubishi_heavy_zj` | Mitsubishi Heavy SRKxxZJ-S (remote RKX502A001C) |
| `mitsubishi_heavy/hvac_mitsubishi_heavy_zm` | Mitsubishi Heavy SRKxxZM-S (remote RLA502A700B) and SRKxxZMP-S (remote RKX502A001P) |
| `nibe/hvac_nibe` | Nibe air to air heat pumps (AG-WL10-4, probably AG-WT10) |
| `olimpia/hvac_olimpia` | Olimpia Splendid Maestro |
| `panasonic/hvac_panasonic_ckp` | Panasonic E9/E12-CKP (remote A75C2295); other codes than `panasonic/hvac_panasonic_ckp_esphome` |
| `panasonic/hvac_panasonic_dke` | Panasonic E9/E12-DKE (remote A75C2616); other codes than `panasonic/hvac_panasonic_dke_esphome` |
| `panasonic/hvac_panasonic_eke` | Panasonic EKE air conditioners |
| `panasonic/hvac_panasonic_jke` | Panasonic E9/E12-JKE (see also `panasonic/hvac_panasonic`); also what ESPHome sends for PKE; other codes than `panasonic/hvac_panasonic_jke_esphome` |
| `panasonic/hvac_panasonic_lke` | Panasonic LKE air conditioners; other codes than `panasonic/hvac_panasonic_lke_esphome` |
| `panasonic/hvac_panasonic_nke` | Panasonic E9/E12-NKE; other codes than `panasonic/hvac_panasonic_nke_esphome` |
| `philco/hvac_philco_phs32` | Philco PHS32 |
| `samsung/hvac_samsung_aqv` | Samsung AQV12PSBN / AQV09ASA / AQV12MSAN (remote ARH-1362) |
| `samsung/hvac_samsung_fjm` | Samsung FJM, RJ040F2HXEA / 2XMH026FNEA (remote ARH-465) |
| `sharp/hvac_sharp` | Sharp AY-ZP40KR (remote CRMC-A788JBEZ) |
| `toshiba/hvac_toshiba` | Toshiba air conditioners; other codes than `toshiba/hvac_toshiba_esphome` |
| `toshiba/hvac_toshiba_daiseikai` | Toshiba Daiseikai, e.g. RAS-10G2KVP-E / RAS-13G2KVP-E (remote WH-TA01EE); shares most codes with `toshiba/hvac_toshiba_esphome` |
| `zh/hvac_zhjg01` | Air conditioners with the generic remote ZH/JG-01 |
| `zh/hvac_zhlt01` | Air conditioners with the generic remote ZH/LT-01: Eurom, Chigo, Tristar, Tecnomaster, Elgin, Tekno, Proma, Sumikura, Nakatomy and others |

## Remotes with a toggle bit

Some protocols, e.g. Philips RC5 and RC6, flip a bit on every new press of any key, so the device can tell two presses of `5` (`55`) from one long press. irlingo does this automatically for remotes with a `toggle` section: it remembers the state of each remote in a file and flips it after every successful transmission.

| Running as | State file |
|------------|------------|
| any user, with `IRLINGO_STATE_DIR` set | `$IRLINGO_STATE_DIR/toggle-state` |
| root (e.g. with `sudo`) | `/var/lib/irlingo/toggle-state` |
| other users | `$XDG_STATE_HOME/irlingo/toggle-state`, by default `~/.local/state/irlingo/toggle-state` |

If irlingo runs both with and without `sudo`, set `IRLINGO_STATE_DIR` so both use the same file. Deleting the file starts all remotes from the first press again. If the file cannot be written, irlingo logs a warning and still transmits.

## Sending a raw code

`--send-raw` sends marks and spaces as they are, without a remote file: the carrier frequency in Hz, then the durations in microseconds, mark first, separated by commas. Minus signs on the spaces are allowed and ignored, so a code printed by `--receive` can be sent back as it is:

```
sudo irlingo --send-raw 38000 9000,-4500,560,-560,560,-1690,560
```

The LED is on for half of each carrier period. A trailing space is dropped, and a code has at most 1024 durations. `--transmitter` and `IRLINGO_TRANSMITTER` work as for remotes.

## Receiving codes

`--receive` prints every code an IR receiver picks up, one JSON line per code, until you press Ctrl+C. It needs the kernel's IR receiver driver, the `gpio-ir` overlay, see [Recording on a Raspberry Pi](recording.md#path-2-raspberry-pi):

```
$ sudo irlingo --receive
Receiving from /dev/lirc1; press the remote's keys, Ctrl+C to stop
{"timings": [9000, -4500, 560, -560, 560, -1690, 560, -560, 560], "measured_frequency": 38018, "measured_dutycycle": 0.34}
```

`timings` are the marks (positive) and spaces (negative) in microseconds, as Home Assistant's receivers report them. A code ends after 40 ms of silence, as on irlingo's ESPHome firmware, so a held key's repeats and an air conditioner's frames stay together in one line.

An ordinary receiver, such as a VS1838B, a TSOP or the ANAVI pHAT's, strips the carrier. To measure it as well, connect a TSMP58000 or TSMP98000 learning receiver, with its own `gpio-ir` overlay on another pin. irlingo reads every receiver it finds and recognises the TSMP by its carrier cycles; then each line has `measured_frequency` (Hz) and `measured_dutycycle`. Linux reports each carrier cycle about 1.4 µs short (durations cut to whole µs, the falling edge's interrupt a little late); irlingo adds that back, so a Raspberry Pi 4 measures within about 0.5 % of an ESP32 with the same TSMP: 40.0 kHz for a 40 kHz emitter. The Pi has no hardware to time the edges, as the ESP32's RMT does, and the interrupt delay differs between models: on other Pis take the carrier as approximate, within a few percent, which is close enough for nearly every device. For an exact carrier, record with an ESP32. With two ordinary receivers, e.g. the ANAVI pHAT's and a second one, each code is printed once, from the receiver that got most of it. Name the receivers with `--receiver` and `--carrier` if you like. A TSMP on its own works too: irlingo rebuilds the marks from its carrier cycles, a cycle or so shorter than an ordinary receiver measures them.

Other programs can read the lines, e.g. over SSH from another computer: `ssh pi@raspberrypi sudo irlingo --receive`. irlingo stops when the program reading them goes away, e.g. when the SSH connection closes.

## Recording, identifying and sharing a remote

These need Python 3 (`sudo apt install python3`) and an IR receiver, see [Recording on a Raspberry Pi](recording.md#path-2-raspberry-pi), which walks through them:

```
sudo irlingo --identify
sudo irlingo --record mybrand/my_tv --type tv --feature key=KEY_POWER,KEY_MUTE
sudo irlingo --record mybrand/heat_pump --feature mode=HEAT,COOL --feature temperature=16-30
sudo irlingo --share mybrand/my_tv
```

- `--identify` lists the remotes that sent every key pressed so far, best first, until Ctrl+C, as Home Assistant's *Find the remote* does: press different keys, and each narrows the list down. A key pressed again changes nothing; a key none of them sends starts again. Remotes of brands that have kept their codes for decades, such as Sony's TVs, stay many: any of them works.
- `--record` asks for each key twice (a quick tap and a long press of a key agree; a press of a key already recorded, e.g. once too often, is not taken for the next), or for each state of a remote that sends all its settings at once (every feature at its first value, then each other value on its own), and makes the remote as Home Assistant's *Record a remote* does. `--feature` gives the values separated by commas, and whole-number ranges such as `16-30`. `--type` is the kind of device (`tv`, `audio`, `climate`, ...; `climate` when there is a `temperature`, else `other`), `--frequency` the carrier when no TSMP receiver measures it, `--replace` records a remote again.
- The remote is written to `$XDG_CONFIG_HOME/irlingo/remotes/` (by default `~/.config/irlingo/remotes/`, of root with `sudo`), with its recorded codes in a `.jsonl` file next to it. irlingo looks for remotes there after `./conf/remotes/` and before the installed ones.
- `--share` prints a link to irlingo's *Share a recorded remote* form, filled in; open it in a browser and submit it. irlingo sends nothing itself.

## Serving Home Assistant

A Pi with irlingo can be Home Assistant's infrared emitter and receiver, see
[A Raspberry Pi](home-assistant.md#a-raspberry-pi). Home Assistant reaches it in
one of two ways:

- **SSH:** Home Assistant logs in with a key of its own, restricted in the Pi's
  `~/.ssh/authorized_keys` to `command="irlingo --ssh"`. `--ssh` runs only
  `irlingo --version`, `irlingo --send-raw` and `irlingo --receive` from
  `SSH_ORIGINAL_COMMAND`, and refuses anything else.
- **`--serve`:** a small HTTPS server on port 8237 (`--port`, `--bind` to
  change), for Home Assistant on the local network. Every request needs the
  token from `/etc/irlingo/token` (`--token-file`), made and printed at the
  first start. It answers only over HTTPS, with a certificate it makes at its
  first start with `openssl`, next to the token: `serve.crt`, and its key
  `serve.key`, readable by root only. The certificate is self-signed, as no
  public authority can certify a Pi on a home network: Home Assistant keeps
  its fingerprint at the first connection, as SSH keeps a host key, and
  refuses another certificate afterwards. Home Assistant shows the
  fingerprint when the Pi is added; `sudo irlingo --fingerprint` on the Pi
  prints it, to compare. `GET /version`, `POST /send` with
  `{"frequency": 38000, "timings": [...]}`, and `GET /receive`, a stream of
  the JSON lines of `--receive`. `--transmitter` and `--receiver` choose the
  devices. Run it as a service, announced on the network so Home Assistant
  finds it by itself:

  ```
  sudo cp /usr/share/irlingo/service/irlingo-serve.service /etc/systemd/system/
  sudo systemctl enable --now irlingo-serve
  sudo cp /usr/share/irlingo/service/irlingo.avahi.service /etc/avahi/services/irlingo.service
  sudo journalctl -u irlingo-serve   # shows the token
  ```

  Upgrading the `.deb` restarts a running service, so it serves the new
  version; after unpacking the `.tar.gz`, restart it yourself with
  `sudo systemctl restart irlingo-serve`.

  Everything, the token included, goes encrypted. Setting irlingo up again on
  the Pi with a new certificate (e.g. a new SD card) needs the Pi added again
  in Home Assistant; until then Home Assistant refuses it. Don't expose port
  8237 to the internet: from outside, use a VPN or SSH.

`irlingo --version` prints irlingo's version.

## Output and logging

By default irlingo prints nothing when it succeeds, and only fatal errors otherwise. Log messages go to standard error, with the time, level and source line. `--verbose` shows more:

| Level | Shows |
|-------|-------|
| `INFO` | the remote file, its description and the code sent |
| `DEBUG` | also the toggle state, the transmitter device and the symbols transmitted |
| `TRACE` | also checksum calculations and pulse counts |

```
sudo irlingo -r hvac_panasonic -f mode=HEAT -f temperature=21 --verbose=DEBUG
```

The code is shown as a string of symbols, one character per mark and space pair of the remote's `symboldefinitions`, e.g. `H-01000000-...`. See [Remote file format](remote-format.md).

## Exit status

| Status | Meaning |
|--------|---------|
| 0 | the code was transmitted, `--list` printed the remotes, `--receive` ended, a remote was recorded or shared, or `--identify` found one |
| 1 | an error: unknown remote or feature, invalid remote file, transmitter not available or not writable. `--help` also exits with 1, with or without `--remote`. |

Scripts can check it, e.g. `sudo irlingo -r tv -f key=KEY_POWER || echo "sending failed"`. Log messages, including errors from the transmitter, go to standard error; messages about the command line (unknown remote or feature, usage) go to standard output. The causes of errors are described in [Troubleshooting](troubleshooting.md).
