# irlingo in Home Assistant

The irlingo integration sends irlingo's remotes from Home Assistant, through
any infrared emitter Home Assistant has: an ESP32 with an IR LED running
ESPHome, a Tuya IR blaster flashed with ESPHome, a Broadlink remote, an SMLIGHT device and others, see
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

### An ESP32 with ESPHome

A Tuya Wi-Fi IR blaster ("AI Universal remote") flashed with ESPHome is a good
alternative to an ESP32, with no soldering: its IR LEDs are built in, on `P7`
instead of `GPIO4`, and `non_blocking` is left out. See
[A Tuya IR blaster as emitter](tuya-ir-blaster.md), which has the whole configuration.

1. Connect an IR LED to the ESP32, see
   [Connecting an IR LED](hardware.md#esp32-and-other-esphome-chips).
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
| [MQTT](https://www.home-assistant.io/integrations/infrared.mqtt/) | Anything that takes the code from an MQTT topic |

Only the ESPHome emitters are tested with irlingo.

A Tuya Wi-Fi IR blaster ("AI Universal remote") can become an ESPHome emitter
without soldering, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md).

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

## Installing

With [HACS](https://hacs.xyz/), which Home Assistant 2026.11 and newer have
built in as the Marketplace:

1. Search for *irlingo* in HACS and download it.
2. Restart Home Assistant.

Without HACS, download `irlingo-homeassistant.zip` from the
[latest release](https://github.com/mortenmathiasen/irlingo/releases/latest),
extract it into `config/custom_components/irlingo/` and restart Home Assistant.

The integration carries every irlingo remote (about 2.7 MB), so it needs no
internet access afterwards.

## Adding a remote

Settings → Devices & services → Add integration → *irlingo*:

1. Choose the manufacturer of your device. Or, to shorten the lists, filter
   the remotes by type of device first: an air conditioner, TV, set-top box,
   video or audio player, projector, PC, fan, light or other; the manufacturer
   and remote lists then hold only remotes of that type. The types of remotes
   converted from LIRC are guessed from their descriptions and keys, so if your
   remote is missing, start again without the filter.
2. Choose the remote, the infrared emitter that sends it, and optionally a
   name. Air conditioner remotes are named `hvac_*`, e.g. `daikin/hvac_daikin`
   (see [Setting an air conditioner](usage.md#setting-an-air-conditioner) for
   which model to choose).

Add the integration again for each device. Several devices can share one
emitter. To send a remote through another emitter, e.g. after replacing one,
choose *Reconfigure* in the remote's menu on the integration's page; its
entities keep their ids.

Your own remotes (from [lirc2irlingo or ir2irlingo](remotes.md)) can be added by
copying them into `config/custom_components/irlingo/remotes/<manufacturer>/`;
they then show up in the list. An update of the integration replaces that
directory, so keep a copy.

## Entities

Each remote becomes a device with:

| Entity | For | |
|--------|-----|-|
| `climate` | air conditioner remotes | the mode, target temperature and fan speed, see [Air conditioners](#air-conditioners) |
| `button` | remotes with keys | one per key, e.g. *KEY_POWER*, named as in the remote file |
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
--help`, or in its file in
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

## Limitations

- Sending only: the integration does not learn codes. To add a remote, convert
  or record it with irlingo's tools, see [Managing remotes](remotes.md).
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
| Air conditioners | `climate` entities, mapped without configuration for 52 air conditioner remotes | `climate` entities for remotes with a `mode` feature |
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

The emitter does not have to be on Home Assistant's network: an ESP32 or
Tuya IR blaster in a summer house can connect home through a WireGuard tunnel, see
[An ESP32 in another place](remote-location.md).
