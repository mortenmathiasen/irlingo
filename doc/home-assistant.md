# irlingo in Home Assistant

The irlingo integration sends irlingo's remotes from Home Assistant, through
any infrared emitter Home Assistant has: a common microcontroller running
ESPHome, see [Supported chips](esphome.md#supported-chips), a Broadlink remote, an SMLIGHT device and others, see
[Other emitters](#other-emitters). Air conditioners
become climate entities; TVs, receivers and other remotes get a button for
each key and a remote entity for automations.

It encodes the codes itself, with a Python port of irlingo's encoder that the
test suite checks against the C encoder for every feature value of every
remote, so Home Assistant sends what the `irlingo` command and the ESPHome
component send.

- [Requirements](#requirements)
- [Setting up an infrared emitter](#setting-up-an-infrared-emitter)
- [Installing](#installing)
- [Adding a remote](#adding-a-remote)
- [Finding or recording a remote with a receiver](#finding-or-recording-a-remote-with-a-receiver)
- [Entities](#entities)
- [A dashboard card](#a-dashboard-card)
- [Sending from automations](#sending-from-automations)
- [Air conditioners](#air-conditioners)
- [Limitations](#limitations)
- [The ESPHome component or the integration?](#the-esphome-component-or-the-integration)
- [An emitter in another place](#an-emitter-in-another-place)

## Requirements

- Home Assistant 2026.10 or newer. The integration uses Home Assistant's
  infrared entities, which are new; it is tested with 2026.10.
- An infrared emitter entity (`infrared.*`) from another integration, e.g. an
  ESPHome device with an IR transmitter, or a Broadlink remote. Without one,
  adding a remote stops with "No infrared emitter found"; see
  [Setting up an infrared emitter](#setting-up-an-infrared-emitter).

## Setting up an infrared emitter

The integration builds the codes; an infrared emitter entity sends them.

### Ready-made firmware: no configuration

Since irlingo 3.12.0, a Tuya IR blaster or an ESP32 needs no YAML: irlingo's
ready-made firmware makes it an infrared emitter and receiver for Home
Assistant. [Install an IR blaster or an ESP32](https://mortenmathiasen.github.io/irlingo/install.html) on irlingo's website has
the steps and, for an ESP32, an install button that flashes it from the
browser over USB:

1. **Flash it.** The Tuya blaster with
   [tuya-cloudcutter](https://github.com/tuya-cloudcutter/tuya-cloudcutter) and
   `irlingo-tuya-ir-blaster-<version>.ug.bin` from the release, or by
   uploading `irlingo-tuya-ir-blaster-<version>.uf2` on ESPHome Kickstart's web
   page, see [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware).
   An ESP32 with an IR LED circuit on GPIO4 and an IR receiver module on
   GPIO27 (optionally a TSMP receiver on GPIO14, see
   [Measuring the carrier](#measuring-the-carrier)) from the website's
   install button.
2. **Wi-Fi.** The device opens a hotspot named after itself, e.g.
   `ir-blaster-a1b2c3`; join it with a phone and enter your Wi-Fi network.
   The ESP32's install button asks for it instead, and a blaster flashed
   from Kickstart keeps the network Kickstart had and joins by itself.
3. **Add it.** Home Assistant discovers it: Settings → Devices & services →
   *Add*. Its emitter and receiver show up, ready for
   [Adding a remote](#adding-a-remote) and
   [Finding or recording a remote with a receiver](#finding-or-recording-a-remote-with-a-receiver).

The blue LED, on the blaster and on most ESP32 boards (GPIO2), blinks fast
while the hotspot is open, slowly while it connects to Wi-Fi, lights while
Home Assistant is not connected yet, and goes off once it is.

ESPHome Builder then offers to *adopt* the device. That is only needed to
change its configuration, e.g. to put remotes on the device itself: the
adopted configuration includes irlingo's from
[firmware/](../firmware), so it keeps following irlingo's releases.

### An ESP32 with ESPHome

A Tuya Wi-Fi IR blaster ("AI Universal remote") flashed with ESPHome is a good
alternative to an ESP32, with no soldering: its IR LEDs are built in, on `P7`
instead of `GPIO4`, and `non_blocking` is left out. See
[A Tuya IR blaster as emitter](tuya-ir-blaster.md), which has the whole configuration.

1. Connect an IR LED to the ESP32, see
   [Connecting an IR LED](hardware.md#common-microcontrollers).
2. Add the transmitter and ESPHome's `infrared` emitter to the device's YAML,
   e.g. in ESPHome Builder:

   ```yaml
   remote_transmitter:
     id: ir_tx
     pin: GPIO4
     carrier_duty_percent: 50%
     non_blocking: true

   infrared:
     - platform: ir_rf_proxy
       name: IR emitter
       remote_transmitter_id: ir_tx
   ```

   The device also needs the usual `api:` for Home Assistant. Tested with
   ESPHome 2026.11.
3. Install the firmware. Home Assistant then has an entity
   `infrared.<device>_ir_emitter`, e.g. `infrared.ir_livingroom_ir_emitter`,
   under the device in Settings → Devices & services → ESPHome.
4. Check that it sends: add a remote (see [Adding a remote](#adding-a-remote)),
   press one of its buttons and look at the LED through a phone camera, which
   shows infrared as a flashing light; see also
   [Testing with a visible LED](hardware.md#testing-with-a-visible-led).

An ESP8266, e.g. a NodeMCU, can be the emitter too: leave out `non_blocking`,
which only the ESP32 has. It has sent raw codes as long as an air
conditioner's, but has not been tried with this integration yet.

The ESP32 needs no remotes in its firmware for this. The `infrared` emitter can
also sit next to the [irlingo ESPHome component](esphome.md) on the same
`remote_transmitter`: the ESP32 then sends its own remotes and the
integration's, see
[The ESPHome component or the integration?](#the-esphome-component-or-the-integration).

### Other emitters

irlingo keeps no list of emitters of its own: adding a remote, and
Reconfigure, offer every entity of Home Assistant's
[Infrared](https://www.home-assistant.io/integrations/infrared/) platform, and
the integration sends through the one chosen. Any emitter that Home Assistant
knows as an `infrared` entity works, set up as its own integration describes:

| Integration | Emitter |
| --- | --- |
| [ESPHome](https://esphome.io/components/infrared/) | An ESP32, ESP8266 or BK72xx with an IR LED, as above |
| [Broadlink](https://www.home-assistant.io/integrations/broadlink/) | RM-series blasters |
| [ZHA](https://www.home-assistant.io/integrations/zha/) | Zigbee IR blasters |
| [Shelly](https://www.home-assistant.io/integrations/shelly/) | Shelly devices with an IR transmitter |
| [SMLIGHT](https://www.home-assistant.io/integrations/smlight/) | SMLIGHT devices with an IR LED |
| [MQTT](https://www.home-assistant.io/integrations/infrared.mqtt/) | Anything that takes the code from an MQTT topic, e.g. [Tasmota](#tasmota) |
| irlingo itself | A Raspberry Pi with irlingo, see [A Raspberry Pi](#a-raspberry-pi) |

Only the ESPHome emitters are tested with irlingo.

A Tuya Wi-Fi IR blaster ("AI Universal remote") can become an ESPHome emitter
without soldering, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md).

#### A Raspberry Pi

A Raspberry Pi with irlingo 4.0 or newer, an IR LED and, for recording, an IR
receiver (see [Raspberry Pi](hardware.md#raspberry-pi)) becomes an infrared
emitter and receiver in Home Assistant. With a TSMP receiver its receiver
measures the carrier too. In **Settings → Devices & services → Add
integration → irlingo**, the first screen lists the infrared emitters and
receivers Home Assistant has; choose **Add a Raspberry Pi as infrared emitter
and receiver** there, then one of:

- **Over SSH:** give the Pi's address and user (in the `video` group, for the
  IR devices). Home Assistant makes a key of its own and shows a line to add
  to the user's `~/.ssh/authorized_keys` on the Pi, which lets the key run
  only irlingo's send and receive commands. The Pi's host key is kept at the
  first connection, and a changed one refused.
- **Through `irlingo --serve`:** run `irlingo --serve` on the Pi as a service,
  see [Serving Home Assistant](usage.md#serving-home-assistant); Home
  Assistant then finds the Pi by itself, like an ESPHome device: it shows it
  as *Discovered*, and asks only for its token. The connection is HTTPS: Home
  Assistant keeps the Pi's certificate at the first connection and shows its
  fingerprint, which `sudo irlingo --fingerprint` prints on the Pi to
  compare. A Pi whose irlingo was set up again with a new certificate must be
  added again.

The Pi is then offered as emitter when you add a remote, and as receiver when
you find or record one. The entities are `infrared.raspberry_pi_..._ir_emitter`
and `..._ir_receiver`.

#### A custom emitter

Hardware or software of your own becomes an emitter in one of three ways:

- **ESPHome:** any board with an IR LED, with
  [`remote_transmitter`](https://esphome.io/components/remote_transmitter/)
  and the [`infrared`](https://esphome.io/components/infrared/) emitter, as in
  [An ESP32 with ESPHome](#an-esp32-with-esphome).
- **MQTT:** an [MQTT infrared emitter](https://www.home-assistant.io/integrations/infrared.mqtt/)
  publishes each code on a `command_topic`; its `command_template` has the
  `timings` (microseconds, positive on, negative off), the `modulation`
  (the carrier frequency) and the `repeat_count`. A program that subscribes
  to the topic and sends the timings, e.g. on a Raspberry Pi with an IR LED,
  is then an emitter.
- **An integration:** a custom integration can add an `infrared` platform with
  an [infrared entity](https://developers.home-assistant.io/docs/core/entity/infrared/),
  the way Broadlink, ZHA and Shelly do.

Whichever way, the emitter should:

- send raw timings: irlingo builds each code itself and hands the emitter the
  marks and spaces, not a protocol name;
- send at the carrier frequency it is given: remotes use e.g. 36.7, 38 or
  40 kHz; a fixed 38 kHz works with most devices, but not all;
- take long codes: an air conditioner's code can be several hundred timings,
  e.g. 439 for a Panasonic.

#### Tasmota

*Not tested with irlingo yet.* A [Tasmota](https://tasmota.github.io/docs/Tasmota-IR/)
device with an IR LED can be an emitter through MQTT, without changing its
firmware, when its build has IR support: in the device's configuration, set
the LED's pin to `IRsend`, then check in Tasmota's console that `IRSend`
is known. Tasmota sends raw timings with `IRSend FREQUENCY,MARK,SPACE,...`,
the frequency in kHz and the marks and spaces in microseconds, so an MQTT
infrared emitter turns irlingo's codes into that command:

```yaml
mqtt:
  - infrared:
      schema: emitter
      name: Living room IR
      command_topic: cmnd/living_room_ir/IRSend
      command_template: >-
        {{ (modulation / 1000) | round | int }},{{ timings | map('abs') | join(',') }}
```

`living_room_ir` is the device's MQTT topic. Tasmota answers on
`stat/living_room_ir/RESULT`, e.g. with an error when it does not take a
code. An air conditioner's code of several hundred timings is a long
command, and may not fit Tasmota's buffers on an ESP8266, which Tasmota's
compact raw format is for; the template does not write it. The other
remotes' codes are short.

## Installing

irlingo is in the default catalog of the Marketplace, which Home Assistant
2026.11 and newer have built in (formerly [HACS](https://hacs.xyz/), the Home
Assistant Community Store). The easiest way:

1. Click this button. It opens irlingo in the Marketplace in your own Home
   Assistant; the first time, it asks for your Home Assistant's address.

   [![Open your Home Assistant instance and open irlingo in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mortenmathiasen&repository=irlingo&category=integration)

   Or open the Marketplace yourself and search for *irlingo*.
2. Click *Download*, and download the latest version.
3. Restart Home Assistant: Settings → System → the power button → Restart.

Without the Marketplace, download `irlingo-homeassistant.zip` from the
[latest release](https://github.com/mortenmathiasen/irlingo/releases/latest),
extract it into `config/custom_components/irlingo/` and restart Home Assistant.

The integration carries every irlingo remote (about 3.3 MB), so it needs no
internet access afterwards.

## Adding a remote

Click this button, or go to Settings → Devices & services → Add integration →
*irlingo*:

[![Open your Home Assistant instance and add irlingo.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=irlingo)

The first screen lists Home Assistant's infrared emitters and receivers, and
which integration provides each; choose *Add a remote*. Then:

1. Choose the manufacturer of your device. Or, to shorten the lists, filter
   the remotes by type of device first: an air conditioner, TV, set-top box,
   video or audio player, projector, PC, fan, light or other; the manufacturer
   and remote lists then hold only remotes of that type. The types of remotes
   converted from LIRC are guessed from their descriptions and keys, so if your
   remote is missing, start again without the filter.
2. Choose the remote, the infrared emitter that sends it, and optionally a
   name. Air conditioner remotes are named `hvac_*`, e.g. `daikin/hvac_daikin`
   (see [Setting an air conditioner](usage.md#setting-an-air-conditioner) for
   which model to choose). To see which remote fits before adding it, search
   the [irlingo website](https://mortenmathiasen.github.io/irlingo/), whose page for each remote lists its keys.

Add the integration again for each device. Several devices can share one
emitter. To send a remote through another emitter, e.g. after replacing one,
choose *Reconfigure* in the remote's menu on the integration's page; its
entities keep their ids.

Your own remotes (from [lirc2irlingo or ir2irlingo](remotes.md), or
[recorded](#recording-a-remote) in Home Assistant) are in
`config/irlingo/remotes/<manufacturer>/`, next to `configuration.yaml`; copy a
remote file there and it shows up in the lists. Updates of the integration
leave that directory alone. A remote there takes the place of one of irlingo's
with the same name.

## Finding or recording a remote with a receiver

With an infrared receiver, irlingo can find your remote from a key you press,
or record a remote it does not have. Both are in the menu of
[Adding a remote](#adding-a-remote).

### A receiver

Any infrared receiver entity Home Assistant has works. The easiest are a Tuya
IR blaster, which has a receiver built in, and an ESP32 with an IR receiver
module, e.g. a VS1838B or TSOP38238 (OUT on GPIO27, VS on 3.3 V, GND), each
with irlingo's [ready-made firmware](#ready-made-firmware-no-configuration):
no YAML, and the same steps for both. The firmware gives the device an
emitter and a receiver entity.

With your own ESPHome configuration, add ESPHome's
[IR/RF proxy](https://esphome.io/components/ir_rf_proxy/) receiver next to the
emitter:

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
    name: IR emitter
    remote_transmitter_id: ir_tx
  - platform: ir_rf_proxy
    name: IR receiver
    receiver_frequency: 38kHz
    remote_receiver_id: ir_rx
```

Tuya IR blasters have a receiver built in: on the tested blaster it is on
P8, not P24 as its factory configuration says, see
[A Tuya IR blaster as emitter](tuya-ir-blaster.md#configuration). The blaster
then both sends and receives.

### Finding the remote

Add integration → *irlingo* → *Add a remote* → *Find the remote with an
infrared receiver*:

1. Choose the receiver.
2. Point the remote at the receiver and briefly press a key, e.g. power.
   irlingo lists its remotes that send that code: often many, as remotes of
   one manufacturer share codes.
3. *Press another key* to narrow the list down: each key keeps only the
   remotes that send it too. Two or three keys usually leave a few.
4. *Choose the remote*: the list shows which of its keys sent the codes. Then
   choose the emitter, as when adding a remote.

An air conditioner is found by the shape of its code, which is the same for
all its settings, so any key on its remote does. Remotes with keys are found
by the code of the key; in tests with simulated receivers, 96 % of irlingo's
remotes were found from one key press.

### Recording a remote

When irlingo does not have your remote: Add integration → *irlingo* → *Add a
remote* → *Record a remote with an infrared receiver*:

1. Choose the receiver, and name the remote: its manufacturer (`generic` for a
   remote without a brand), the model printed on it, and the type of device.
   To test the keys as you go, also choose an emitter pointed at the device.
2. Press a key, press it again, then name it, e.g. `POWER`, `VOLUME_UP` or
   `ON`. Repeat for every key you want: *Record another key*.
3. With an emitter chosen, *Test a key* sends a key recorded to the device, as
   the remote will send it.
4. *Done: make the remote*. Check the carrier frequency and duty cycle, see
   [The carrier](#the-carrier). irlingo then makes the remote with
   [ir2irlingo](remotes.md#deriving-a-remote-from-recorded-codes), checks that
   it sends every key recorded, and saves it as
   `config/irlingo/remotes/<manufacturer>/<model>.json`. Then choose the
   emitter: each key becomes a button.

Each key is pressed twice, so that a code received only in part, e.g. when
the remote pointed away at first, is not recorded. When the two presses send
different codes, irlingo asks for a third:

- the same as the first: a remote with a toggle bit, as Philips RC5 and RC6
  remotes, which send one of two codes in turn. Both are kept, the second in
  the remote's [toggle section](remote-format.md#toggle), and the buttons send
  them in turn, as the remote does;
- the same as the second: the first press was received in part, and is
  dropped;
- a third code: the key is recorded again.

A Sony remote sends each code at least three times, 45 ms apart, and Sony
devices act on a code only when it comes more than once: such a key is
recorded with three, and the button sends three, however long the key was
held. Other remotes repeat a held key's code later, or send a short repeat
code, and are recorded with the code once. Remotes recorded before 4.0 send
a Sony code once: record them again if the device does not react.

Any keys make a remote, even keys of different remotes, or codes of no known
protocol: keys whose codes ir2irlingo cannot explain by their features are
kept as recorded, as with its `--fallback`. Each key is checked to send its
recorded marks and spaces within 20 %.

The codes recorded are saved too, as
`config/irlingo/captures/<manufacturer>/<model>.jsonl`, in the format of
[ircapture](recording.md). Please
[share them](https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml):
the next release then has the remote for everyone.

[conf/remotes/lg/NS77TY.json](../conf/remotes/lg/NS77TY.json), for an LG
soundbar, was recorded this way, with an ESP32 running irlingo's ready-made
firmware and a TSMP receiver, which measured the carrier at 37.8 kHz. Its 15
keys, from `POWER`, `PLUS`, `MINUS` and `MUTE` to `INPUT`, `BLUETOOTH` and
`SUBWOOFER`, were recorded one by one with *Record another key*, then shared
with *Configure* → *Share the remote*
([issue #86](https://github.com/mortenmathiasen/irlingo/issues/86)), which
added the remote from [these captures](../tests/ircapture/NS77TY.jsonl).

#### Recording an air conditioner

An air conditioner's remote sends all its settings with every press, so it is
recorded one state at a time. Choose *Air conditioner or heat pump* as the
type of device in *Record a remote*, then say what the remote sets: its modes
(heat, cool, auto, dry, fan only), whether it has an on/off button (without
one, off is a mode), the range of temperatures and the step, and the fan
speeds as its display names them, e.g. `AUTO, LOW, MEDIUM, HIGH`.

irlingo then asks for each state in turn, about 30 for a typical remote:
*Set the remote to HEAT, 23 °C, fan AUTO*. Set the remote with its buttons,
aimed at the receiver, and select *Next*: the code received last counts, so
pressing a button a few times on the way is fine. It starts from heating at
22 °C, changes one setting at a time (the modes, the temperatures up and
down, the fan speeds), checks each other mode at another temperature and fan
speed, and ends with off. A code of another length than the first, e.g.
received in part, is asked for again. Swing, timers and other settings stay
as they are on the remote, and the remote sends them so.

ir2irlingo then makes the remote, with a feature for each setting and the
remote's checksums, so that it sends combinations not recorded too, and checks
that it sends each recorded code. The remote becomes a climate entity, see
[Air conditioners](#air-conditioners). Its *Configure* records all the
settings again, records one state again or one with a new value (e.g. a fan
speed), changes the carrier, shares the remote or deletes it.

The receiver must take an air conditioner's whole code: up to 600 marks and
spaces, with pauses of up to 35 ms between its frames. irlingo's ready-made
firmware does since 3.14.0; with your own ESPHome configuration, give the
`remote_receiver` `idle: 40ms`, and on an ESP32 `rmt_symbols: 320` (on other
chips `buffer_size: 4kB`), see [firmware/esp32-ir.yaml](../firmware/esp32-ir.yaml).

#### Changing a recorded remote

A recorded remote's entry has *Configure* (Settings → Devices & services →
irlingo → the remote → ⚙):

- **Record more keys**, with the same steps as recording: their buttons are
  added.
- **Record a key again**, e.g. one received badly: it keeps its name and
  button.
- **Rename a key**: its button keeps its entity id, so automations and
  dashboards using it keep working; actions sending the key by name, as
  `remote.send_command`, need the new name.
- **Delete keys**, and their buttons.
- **Change the carrier**: frequency and duty cycle.
- **Share the remote**: the *Share* button opens the
  [sharing form](https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml)
  in a new tab, with the remote's manufacturer, model, type and keys filled
  in, and the capture file too: as it is when it fits in the link (about 15
  keys), else compressed (about 45 keys), else the dialog shows it to copy
  into the form. Home Assistant sends nothing itself: submit the form on
  GitHub, signing in if asked. A GitHub Action then makes a pull request
  adding the remote, so that it comes in a later release, or answers which
  of irlingo's remotes already sends the codes.
- **Delete the remote**, its buttons and the entry. Its files are moved to
  `config/irlingo/deleted/<manufacturer>`, from where they can be restored by
  hand.

The capture file is the remote's source: each change rewrites it, makes the
remote from it again as recording does, and reloads the remote. irlingo's
own remotes with keys, and its air conditioners, have *Configure* too, to improve them: see
[Improving one of irlingo's remotes](#improving-one-of-irlingos-remotes).

When irlingo has a remote sending the same codes as a recorded one, e.g. once
a shared remote is in a release, Settings → Repairs offers to use irlingo's
instead: the buttons keep their entity ids, and the recorded files are moved
to `config/irlingo/deleted`.

#### The carrier

The IR LED blinks at the carrier frequency during each mark, on for the duty
cycle's share of each period. The receivers above remove the carrier, so
irlingo fills the two in, and you can change them before the remote is made:

- **Measured**, when the receiver's device has carrier sensors: irlingo's
  ready-made ESP32 firmware with a TSMP receiver, see
  [Measuring the carrier](#measuring-the-carrier). The values are the median
  of all key presses, the frequency to the kHz.
- **Otherwise the manufacturer's**: the frequency and duty cycle most of
  irlingo's remotes of the manufacturer use, e.g. 36 kHz for Philips (RC5,
  RC6) and 40 kHz for Sony, and 38 kHz and 50 % for a manufacturer it has no
  remotes of.

Devices accept a few kHz off; if a key tested does not work, record the
remote again at another frequency. Emitters in Home Assistant send their own
duty cycle; the remote file keeps the remote's, for irlingo's other ways of
sending.

#### Measuring the carrier

A TSMP98000 (or TSMP58000) learning receiver passes the carrier on, one pulse
per cycle. On GPIO14 of an ESP32 with irlingo's ready-made firmware, next to
the IR receiver module on GPIO27, it measures every code received; the wiring
is that of the [ircapture recorder](recording.md#wiring), so one board serves
both. The device then has two sensors, *IR carrier frequency* and *IR carrier
duty cycle*, which recording reads. With your own ESPHome configuration, copy
the `ir_carrier` receiver and the two sensors from
[firmware/esp32-ir.yaml](../firmware/esp32-ir.yaml): any sensor of device
class frequency on the receiver's device, and one in % named duty cycle, are
used. The frequency is accurate to about 0.1 kHz; the duty cycle is an
estimate.

### Improving one of irlingo's remotes

Many of irlingo's remotes were converted from LIRC files: they may lack keys
your remote has, send a key the device ignores, or have no measured carrier.
With a receiver, *Configure* on a remote of irlingo's with keys improves it:

- **Record keys**: press each key twice, as when recording a remote. A key
  the remote already sends is suggested with its name: keep it to confirm
  the key. Name a key the remote lacks to add it, or give a key that does
  not work the remote's name for it to correct its code. With carrier
  sensors ([Measuring the carrier](#measuring-the-carrier)), the carrier
  measured is filled in, to 100 Hz, and replaces the remote's when it
  differs by 1 kHz or 10 % duty cycle or more.
- **Share the improvements**: as *Share the remote* above, with the issue
  titled *Improved remote*. irlingo's GitHub then proposes the improved remote
  for the next release, and keeps the keys recorded as a test
  (`tests/improvements`), so later changes cannot lose them.
- **Undo the improvements**: use irlingo's remote again. The improved remote
  and the keys recorded are moved to `config/irlingo/deleted/<manufacturer>`.

An air conditioner's remote of irlingo's is improved by states instead: in
*Record a state*, choose the mode, temperature and fan speed you will set the
remote to (type a value the lists lack, e.g. a fan speed TURBO), then set it.
A state the remote sends right is confirmed. When another of irlingo's
remotes sends every state recorded, in its own names, e.g. another variant of
the manufacturer's remote, irlingo offers to use it instead. Otherwise a value
the remote lacks is added to its setting, and a code it sends otherwise is
corrected for the fewest settings that hold for all states recorded; its
checksums are computed again.

Nothing is removed from a remote: other devices may use the keys yours does
not have. A new or corrected key is written with the remote's own symbols,
as a variant of the remote, or as the key's code in a remote converted from
LIRC. The improved remote is kept in `config/irlingo/remotes` and takes the
place of irlingo's for every remote of that name, e.g. two TVs of the same
model, and their buttons follow. Once a release's remote sends every key
recorded, e.g. after the improvement was shared, the improved copy is
removed and irlingo's used again.

## Entities

Each remote becomes a device with:

| Entity | For | |
|--------|-----|-|
| `climate` | air conditioner remotes | the mode, target temperature and fan speed, see [Air conditioners](#air-conditioners) |
| `button` | remotes with keys | one per key, e.g. *KEY_POWER*, named as in the remote file |
| `button` | air conditioners with buttons | one per `KEEP`/`TOGGLE` feature, e.g. *Swing*, see [Toggle buttons](#toggle-buttons) |
| `remote` | every remote | `remote.send_command`, see below |

The entities are unavailable while the emitter is. Remotes with a toggle bit
send the other code every other press, as the real remote does; which one is
next is kept across restarts.

## A dashboard card

The action `irlingo.dashboard_card` builds a card for a remote, with the ids its
entities have:

- an air conditioner gets a thermostat card with its modes and fan speeds;
- a remote with keys gets its keys laid out as on the remote: power, mute and
  input, volume and channel, the arrows around OK, the numbers, the play keys
  and the colour keys, in an order fitting its [types](remote-format.md#types)
  (a player's play keys first), and its other keys in a list below.

Developer tools → Actions → *irlingo: Dashboard card*, choose the remote and
perform the action. The response is the card: copy it with the copy button, then
on the dashboard: Edit → Add card → Manual, and paste it. Change the card as you
like; it is an ordinary card and does not change when the remote does.

![A thermostat card for a heat pump and a TV card with its keys](home-assistant-cards.png)

*A heat pump's thermostat card as the action makes it, and a TV card whose keys were
rearranged by hand.*

## Sending from automations

`remote.send_command` sends keys by name, or any feature values of the remote
as `NAME=VALUE` pairs:

```yaml
action: remote.send_command
target:
  entity_id: remote.living_room_tv_remote
data:
  command:
    - KEY_POWER
    - KEY_VOLUMEUP
  num_repeats: 1
  delay_secs: 0.4
```

```yaml
action: remote.send_command
target:
  entity_id: remote.bedroom_ac_remote
data:
  command: "power=ON mode=HEAT temperature=21 fan=AUTO"
```

The feature names and values of a remote are listed by `irlingo --remote NAME
--help`, on the remote's page on the [irlingo website](https://mortenmathiasen.github.io/irlingo/), or in its file in
[conf/remotes](https://github.com/mortenmathiasen/irlingo/tree/master/conf/remotes).

## Air conditioners

![A heat pump in a summer house, set from a tablet](remote-sommerhus.png)

Remotes with a `mode` feature become climate entities. The modes are guessed
from the remote's values (HEAT, COOL, DRY, FAN, AUTO and OFF), and a `power`
feature with ON and OFF gives the *off* mode. `temperature` gives the target
temperature, rounded to the nearest value the remote has, and `fan` the fan
speeds: AUTO becomes *auto*, the other values are offered by name. A target in
a gap between the remote's temperatures goes on to the next one in the
direction it was changed, so a thermostat card's arrows step from 10 to 16 °C
and back when the remote has nothing in between.

Every change sends one code with the mode, the temperature and the fan speed,
as the real remote does. The state is assumed: it is the last one sent, since
an air conditioner does not report back. It follows every code the remote
sends, also with `remote.send_command` from an automation, and shows the mode,
temperature and fan speed the code holds. When the remote's overrides send
another fan speed than the one asked for, e.g. in a Panasonic heat pump's
8/10 °C frost mode, the card shows the one sent. After a restart the last state comes
back without anything being sent, so a restart does not switch the air
conditioner.

On a dashboard, a thermostat card with the mode and fan speed as drop-down
lists:

```yaml
type: thermostat
entity: climate.bedroom_ac
features:
  - type: climate-hvac-modes
    style: dropdown
  - type: climate-fan-modes
    style: dropdown
```

### Toggle buttons

Some air conditioners have buttons that switch a setting on or off rather
than set it, e.g. swing on Coolix remotes or turbo on Midea's: the remote sends
the button as a message of its own after the settings, and does not know
whether the setting is on. irlingo's remotes have such a feature with the
values `KEEP` and `TOGGLE`, and the integration gives it a button entity, e.g.
*Swing*: pressing it sends the climate entity's settings followed by the
button, as the real remote does, and leaves the climate entity's state as it
was.

## Limitations

- Recording an air conditioner needs a code per state in the form of one
  setting changed from the first state; settings that change each other in
  ways those codes do not show (e.g. Panasonic's 8/10 °C frost mode) are sent
  as recorded only. Remotes pausing more than 100 ms within a code are not
  recorded whole.
- The infrared emitter must send the code's carrier frequency, as most do.
  The duty cycle is the emitter's own.
- Codes needing more than 1024 pulses and spaces, e.g. some remotes made with
  `ir2irlingo --fallback`, cannot be sent, as with the irlingo command.

## The ESPHome component or the integration?

Both send the same codes, built by the same encoder. They differ in where the
remotes live:

| | [ESPHome component](esphome.md) | Integration |
|-|------------------|-------------|
| Remotes | built into the ESP32's firmware | in Home Assistant |
| Emitter | an ESP32, ESP8266, RP2040 or Tuya IR blaster running ESPHome | any infrared emitter entity: ESPHome, Broadlink and others |
| Set up in | YAML, then a firmware install per change | the user interface; a new remote needs no firmware install |
| Without Home Assistant | works: schedules, buttons, a web page, see [Without Home Assistant](esphome.md#without-home-assistant) | does not work |
| Without a network | schedules and buttons on the ESP32 still send | does not work |
| Air conditioners | `climate` entities, mapped without configuration for 353 air conditioner remotes | `climate` entities for remotes with a `mode` feature |
| Other remotes | a `button` per key you configure, `irlingo.send` in automations | a `button` per key, `remote.send_command` |
| Remotes on the device | limited by its flash, see [Memory and limits](esphome.md#memory-and-limits) | every irlingo remote, and your own |

Choose:

- **The integration** when Home Assistant is always there: setup is quickest,
  every remote is available without a firmware install, and it works with
  emitters you already have.
- **The ESPHome component** when the device must work on its own: without Home
  Assistant, without a network connection, or with timers on the device.
- **Both** on one ESP32, as in
  [An ESP32 with ESPHome](#an-esp32-with-esphome): the remotes that must work
  on their own in the firmware, the rest from the integration.

## An emitter in another place

The emitter does not have to be on Home Assistant's network: a common
microcontroller in a summer house can connect home through a WireGuard tunnel, see
[A microcontroller in another place](remote-location.md).
