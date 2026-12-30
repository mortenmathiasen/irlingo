# irlingo compared with SmartIR

[SmartIR](https://github.com/smartHomeHub/SmartIR) is the best-known Home
Assistant integration for controlling air conditioners, TVs, fans and lights
through an IR blaster. irlingo does much the same in Home Assistant, but
works differently, and also runs outside Home Assistant. This page is for
choosing between them. Both can run side by side in one Home Assistant.

What is said about SmartIR here is from its documentation and code files as
of version 1.18.3 (December 2026).

## The main difference: recorded codes or built codes

**SmartIR stores recorded codes.** Each supported device has a code file with
a recorded code for every combination it offers: each mode, fan speed and
temperature, e.g. *heat, fan low, 21 °C*. A code file is recorded with one
kind of IR blaster and is in its format, e.g. Broadlink's. A device without a
file means recording every combination yourself.

**irlingo builds the codes.** A remote describes the protocol: how the remote
puts mode, temperature and fan speed into a code. irlingo's encoder builds the
code for any setting from that, including the long codes of air conditioners,
so nothing has to be recorded combination by combination. The same remote
works through every emitter, since the code is built for the emitter. One
irlingo remote often covers a manufacturer's range of models that share the
remote control.

## Side by side

| | irlingo | SmartIR |
|---|---|---|
| **How codes are made** | built from the remote's protocol, for any setting | recorded, one per combination of settings |
| **Remotes included** | more than 3400; 302 of them for air conditioners and heat pumps, among them the codes of 476 of SmartIR's 512 code files (see [SmartIR's code files in irlingo](smartir-codes.md)) | 424 climate, 58 media player, 22 fan and 8 light code files |
| **Emitters** | any infrared emitter Home Assistant has, e.g. ESPHome, a Tuya IR blaster with irlingo's firmware, a Broadlink, or a Raspberry Pi with irlingo | Broadlink, Xiaomi IR remote, LOOKin, ESPHome (a user-defined action) and MQTT; each code file is for one of them |
| **Setting up** | in Home Assistant's interface: *Add a remote*, then the manufacturer, the remote and the emitter | in `configuration.yaml`, with the code file's number and the emitter |
| **Air conditioners** | a thermostat (climate entity): modes, temperature, fan speed and swing | a thermostat (climate entity): modes, temperature, fan speed and swing |
| **Other devices** | a button for each key, and a remote entity for `remote.send_command` | a media player, fan or light entity |
| **Room temperature and power sensor** | no | yes: a temperature sensor for the thermostat, and a sensor that tells whether the device is on |
| **A device that isn't included** | record it in Home Assistant's interface with an infrared receiver: an air conditioner in about 30 states, from which irlingo works out its protocol and sends the combinations not recorded too; then share it with everyone | record every combination, e.g. with BroadlinkIRTools, into a code file |
| **Finding which remote you have** | with an infrared receiver, press a key or two on the remote, and irlingo lists its remotes that send them | look up the device in the list of code files, and try them |
| **Outside Home Assistant** | the same remotes on ESPHome devices on their own or with openHAB, and the `irlingo` command on a Raspberry Pi, Windows, macOS and Linux | Home Assistant only |

## SmartIR's code files in irlingo

irlingo has the codes of 476 of SmartIR's 512 code files. 252 files are
converted to remotes of their own (216 of them air conditioners), and 224 send
the same codes as a remote irlingo already had: every Panasonic file is
`panasonic/hvac_panasonic`, for example. [SmartIR's code files in
irlingo](smartir-codes.md) lists the irlingo remote of each file by its
number, the one in your `configuration.yaml`, or why there is none: 13 files
are of Xiaomi's IR remote, whose format irlingo cannot read, 15 are radio
remotes, and 8 have other faults, e.g. codes longer than irlingo sends.

A converted remote sends every code of its file, as SmartIR recorded it.
Where irlingo finds the protocol, the remote builds its codes from it, like
irlingo's own remotes; codes it cannot explain are kept as recorded. A few
files send an *on* code before a setting when the unit is off: their remotes
put its power bits into every code instead, which the remote's description
says is untested, or leave it out where the settings' codes switch the unit
on already.

## Which to choose

**SmartIR suits you** when you want a media player, fan or light entity, or a
room temperature or power sensor on the thermostat, or when your device is
among the files irlingo has no remote for.

**irlingo suits you** when you'd rather set it up in Home Assistant's
interface than in YAML, when your IR blaster has no code file of your device,
since irlingo builds the code for any emitter, when you want any combination of settings on the thermostat
where irlingo knows the protocol, or when you also want the
remotes on ESPHome devices, in openHAB or on the command line.

**To find out**, look up your SmartIR code file's number in [SmartIR's code
files in irlingo](smartir-codes.md), or search for your remote on the
[irlingo website](https://mortenmathiasen.github.io/irlingo/). Or install
irlingo, choose *Add a remote* → *Find the remote with an infrared receiver*,
and press a key or two on the remote. Both integrations can stay installed
while you try.

See [irlingo in Home Assistant](home-assistant.md) to install irlingo.
