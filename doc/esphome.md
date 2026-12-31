# irlingo on ESPHome

irlingo can run on a common microcontroller (see
[Supported chips](#supported-chips)) as an [ESPHome](https://esphome.io/)
external component. The remotes are the same JSON files as on the Raspberry Pi, and the
same C code encodes them, so a remote sends the same code on both.

Since irlingo 3.1.0. The component sends codes from automations (`irlingo.send`),
and gives Home Assistant buttons and air conditioner (climate) entities. See
[the plan](esphome-plan.md) for what is next.

irlingo 3.3.0 adds builds for the ESP32-S3, -C3, -C6, ESP8266 and RP2040 (see
[Supported chips](#supported-chips)), and 44 more air conditioner remotes, 47
in all, which the climate platform maps without configuration.

Home Assistant can also send irlingo's remotes itself, through a microcontroller that
only has an IR transmitter: see [irlingo in Home Assistant](home-assistant.md),
and [The ESPHome component or the integration?](home-assistant.md#the-esphome-component-or-the-integration)
for which to choose.

- [Requirements](#requirements)
- [Supported chips](#supported-chips)
- [Configuration](#configuration)
- [Sending codes](#sending-codes)
- [Buttons](#buttons)
- [Air conditioners](#air-conditioners)
- [Remotes](#remotes)
- [Toggle bits](#toggle-bits)
- [Without Home Assistant](#without-home-assistant)
- [With the Home Assistant integration](#with-the-home-assistant-integration)
- [Memory and limits](#memory-and-limits)
- [Troubleshooting](#troubleshooting)

## Requirements

- A common microcontroller board with an IR LED circuit, see
  [Connecting an IR LED](hardware.md), or a Tuya IR blaster with a BK7231N,
  which has its IR LEDs built in and is flashed over Wi-Fi without soldering,
  see [A Tuya IR blaster as emitter](tuya-ir-blaster.md). The classic ESP32 and the ESP8266 are tested; other chips
  compile, see [Supported chips](#supported-chips). To test the board first,
  see [Testing with a visible LED](hardware.md#testing-with-a-visible-led).
- ESPHome 2026.11 or newer.
- Internet access when compiling: ESPHome fetches the component, with the
  remotes, from the irlingo repository on GitHub.

## Supported chips

The component uses only ESPHome's `remote_transmitter`, so it builds for every
chip that has it. CI compiles it for these, with an air conditioner climate
entity, a button and the `irlingo.send` action
([tests/esphome/platforms](../tests/esphome/platforms)):

| Chip | Example board | Status | RAM / flash in the CI build |
|------|---------------|--------|-----------------------------|
| ESP32 | ESP32-DevKitC | tested on hardware | 13% / 15% |
| ESP32-S2 | ESP32-S2-Saola-1 | compiles, not yet tested | 35% / 13% |
| ESP32-S3 | ESP32-S3-DevKitC-1 | compiles, not yet tested | 16% / 15% |
| ESP32-C2 | ESP32-C2-DevKitM-1 | compiles, not yet tested; sends in software | 27% / 12% |
| ESP32-C3 | ESP32-C3-DevKitM-1 | compiles, not yet tested | 17% / 15% |
| ESP32-C5 | ESP32-C5-DevKitC-1 | compiles, not yet tested | 20% / 15% |
| ESP32-C6 | ESP32-C6-DevKitC-1 | compiles, not yet tested | 13% / 14% |
| ESP32-C61 | ESP32-C61-DevKitC-1 | compiles, not yet tested; sends in software | 22% / 14% |
| ESP32-H2 | ESP32-H2-DevKitM-1 | compiles, not yet tested; no Wi-Fi | 23% / 15% |
| ESP32-P4 | ESP32-P4-Function-EV-Board | compiles, not yet tested; no Wi-Fi of its own | 12% / 17% |
| RP2040 | Raspberry Pi Pico W | compiles, not yet tested; sends in software | 29% / 35% |
| ESP8266 | NodeMCU, Wemos D1 mini | tested on hardware (a LOLIN NodeMCU) with a TV; sends in software; little memory | 57% / 29% |
| BK7231N | Tuya IR blaster (CB3S) | tested on hardware, see [A Tuya IR blaster as emitter](tuya-ir-blaster.md) | 12% / 24% |

The RAM figures are static use when compiling. Each remote also takes about
1.4 times its file size from the heap at start-up (see
[Memory and limits](#memory-and-limits)): 16 KB for `hvac_panasonic`, about
8 KB for a typical air conditioner remote. The ESP32 family has room for
several remotes. The ESP8266 has room for one, see
[On an ESP8266](#on-an-esp8266). If you try a
chip marked "not yet tested", please
[report](https://github.com/mortenmathiasen/irlingo/issues) whether it works.

The ESP32-H2 has no Wi-Fi; it reaches Home Assistant over Thread, with
ESPHome's [openthread](https://esphome.io/components/openthread/) component
and a Thread border router. The ESP32-P4 has no radio; it uses Ethernet, or
the ESP32-C6 that boards such as the Function EV Board carry for Wi-Fi
(ESPHome's `esp32_hosted`).

Most ESP32 chips send with their RMT peripheral, which times the IR signal in
hardware. The ESP32-C2 and -C61 have none, so on them, as on the ESP8266 and
the RP2040, ESPHome switches the pin in software. This works, but a busy chip,
e.g. during Wi-Fi traffic, can disturb the timing of long codes such as an
air conditioner's.

The chip is set as for any ESPHome device:

```yaml
esp32:                       # any ESP32 chip: the board decides which
  board: esp32-s3-devkitc-1
  framework:
    type: esp-idf
```

```yaml
esp8266:
  board: d1_mini
```

```yaml
rp2040:
  board: rpipicow
```

```yaml
bk72xx:
  board: generic-bk7231n-qfn32-tuya
```

The pins differ per chip, see
[Common microcontrollers](hardware.md#common-microcontrollers).

## Configuration

A complete example is [examples/esphome-irlingo.yaml](examples/esphome-irlingo.yaml).
The parts for irlingo:

```yaml
external_components:
  - source: github://mortenmathiasen/irlingo@v4.2.0
    components: [irlingo]

remote_transmitter:
  id: ir_tx
  pin: GPIO4
  carrier_duty_percent: 50%

irlingo:
  - id: aircon
    remote: panasonic/hvac_panasonic
  - id: tv
    file: my-remotes/livingroom-tv.json
```

The version after `@` keeps the component and its remotes fixed; change it to
upgrade. To use a copy of the repository instead, e.g. with your own changes:

```yaml
external_components:
  - source:
      type: local
      path: /home/pi/irlingo/components
    components: [irlingo]
```

Coming from one of ESPHome's IR climate platforms (`climate_ir`, e.g. `gree`
or `heatpumpir`)? [ESPHome's air conditioners in irlingo](esphome-codes.md)
gives the irlingo remote that sends the same codes.

Each entry under `irlingo:` is one remote:

| Setting | Meaning |
|---------|---------|
| `id` | the name automations use for it |
| `remote` | a remote in `conf/remotes`, e.g. `sony/RM-ED011`, or only its file name, e.g. `RM-ED011`, when that is unique. The [irlingo website](https://mortenmathiasen.github.io/irlingo/) finds it, and its page for each remote shows this YAML |
| `file` | instead of `remote`: your own remote file, relative to the YAML file, e.g. one made with [ir2irlingo](remotes.md) |
| `transmitter_id` | the `remote_transmitter` to send with; needed only when there are several |

The carrier duty cycle is set on the `remote_transmitter`
(`carrier_duty_percent`), not by the remote's `dutycycle`; 50% suits almost all
remotes.

## Sending codes

The `irlingo.send` action sends a code, with the features you would give the
`irlingo` command as `--feature name=value`:

```yaml
on_...:
  - irlingo.send:
      remote_id: aircon
      features:
        mode: HEAT
        temperature: "21"
```

- Values are text: quote numbers, e.g. `"21"`.
- Features you leave out keep the remote's template, as with the command.
- Feature names and fixed values are checked when compiling, e.g.
  `Remote panasonic/hvac_panasonic has no feature mode=TURBO (values: AUTO, HEAT, COOL, FAN, OFF)`.
- A value can come from a lambda, e.g. `key: !lambda 'return std::string("Power");'`.
  It is checked on the device; an unknown value is logged and nothing is sent.

Some devices only react when a code is sent several times. Remotes using
Sony's protocol already repeat their codes (see
[Converting a LIRC configuration](remotes.md#converting-a-lirc-configuration)); for others, `repeat` sends the code
several times, with `wait_time` between the end of one and the start of the
next:

```yaml
  - irlingo.send:
      remote_id: projector
      features:
        key: KEY_POWER
      repeat:
        times: 3
        wait_time: 25ms
```

The action works in any ESPHome automation: `on_boot`, a button's `on_press`,
`interval`, or a Home Assistant action through ESPHome's
[native API](https://esphome.io/components/api/).

## Buttons

A button sends a code with fixed features when pressed, from Home Assistant or
with ESPHome's `button.press` action:

```yaml
button:
  - platform: irlingo
    remote_id: tv
    name: TV power
    features:
      key: Power
```

A button takes `repeat` too, as `irlingo.send` does.

## Air conditioners

A climate entity turns an air conditioner remote into a thermostat in Home
Assistant. Every change sends one code with the features of the mode, the
target temperature and the fan speed:

```yaml
climate:
  - platform: irlingo
    remote_id: aircon
    name: Living room air conditioner
    fixed: {option: AUTO, updown: AUTO, leftright: AUTO}
```

For most remotes that is all: the mapping is guessed from the remote's
features. That includes all of irlingo's air conditioner remotes, e.g.
`daikin/hvac_daikin` or `mitsubishi/hvac_mitsubishi_fd`; see the
[list](usage.md#setting-an-air-conditioner).

| Home Assistant | Guessed from |
|----------------|--------------|
| Modes | the `mode` feature: `AUTO` becomes heat/cool, `HEAT` heat, `COOL` cool, `DRY` dry, `FAN` fan only, `OFF` off |
| Off | `mode: OFF`, or a `power` feature with `ON` and `OFF` (the other modes then also send `power: ON`) |
| Target temperature | the `temperature` feature's numeric values; the nearest one is sent |
| Fan speed | the `fan` feature: `AUTO` becomes auto, the other values are offered by their names |

Settings, all optional:

| Setting | Meaning |
|---------|---------|
| `modes` | Home Assistant modes (`off`, `heat_cool`, `cool`, `heat`, `dry`, `fan_only`, `auto`) and the features each sends, e.g. `heat: {mode: HEAT, power: ON}` |
| `temperature` | the feature for the target temperature, if it is not called `temperature` |
| `fan` | the feature for the fan speed, if it is not called `fan` |
| `fixed` | features sent with every code, e.g. the vanes |
| `sensor` | a sensor giving the current room temperature |

```yaml
climate:
  - platform: irlingo
    remote_id: carrier
    name: Bedroom air conditioner
    modes:
      cool: {mode: COOL, power: ON}
      heat: {mode: HEAT, power: ON}
      off: {power: OFF}
    fixed: {vertical: AUTO, horizontal: AUTO}
    sensor: bedroom_temperature
```

The modes and their features are checked when compiling. After a restart the
entity shows its last state again without sending it, so a restart does not
switch the air conditioner. An IR remote cannot tell whether the air
conditioner received a code, so Home Assistant shows what was sent last.

Avoid `/` in names (e.g. "A/C"): ESPHome replaces it and from version 2027.7
rejects it.

## Remotes

The remotes you list are built into the firmware, without their test vectors.
On every send the device parses the remote, applies the features, overrides,
variants and checksums, and turns the code into pulses for
`remote_transmitter`, as the `irlingo` command does on Linux. The log shows the
code (at level `DEBUG`) and how many pulses were sent.

## Toggle bits

Remotes with a toggle bit (see [Toggle bits](remotes.md)) send a different code
on every other press. The component remembers which code is next in the device's
flash, so it survives restarts and reflashing. ESPHome writes such values to
flash at most once a minute (its `preferences: flash_write_interval`), so a press
just before a power cut can be forgotten.

## Without Home Assistant

The remotes are in the firmware and the device builds the codes itself, so
irlingo needs neither Home Assistant nor a network connection to send. Some
ways to use it on its own:

A web page on the device, at `http://<the device's address>/`, with its climate
entities and buttons:

```yaml
web_server:
  port: 80
```

A schedule, here heating at 21 °C every Friday at 16:00. Once the clock is set
it keeps running without a network connection:

```yaml
time:
  - platform: sntp
    id: sntp_time
    on_time:
      - days_of_week: FRI
        hours: 16
        minutes: 0
        seconds: 0
        then:
          - irlingo.send:
              remote_id: aircon
              features:
                mode: HEAT
                temperature: "21"
```

A push button between a GPIO pin and GND:

```yaml
binary_sensor:
  - platform: gpio
    pin:
      number: GPIO13
      mode: INPUT_PULLUP
      inverted: true
    name: Air conditioner off
    on_press:
      - irlingo.send:
          remote_id: aircon
          features:
            mode: "OFF"
```

ESPHome's [MQTT client](https://esphome.io/components/mqtt/) can replace
`api:` to control it from other systems, e.g. Node-RED. For openHAB, see
[irlingo with openHAB](openhab.md).

## With the Home Assistant integration

The [Home Assistant integration](home-assistant.md) sends irlingo's remotes
from Home Assistant through an infrared emitter entity. ESPHome's `infrared`
emitter can share the component's `remote_transmitter`, so one microcontroller does both:

```yaml
infrared:
  - platform: ir_rf_proxy
    name: IR emitter
    remote_transmitter_id: ir_tx
```

See [The ESPHome component or the integration?](home-assistant.md#the-esphome-component-or-the-integration)
for which remotes to put where.

## Memory and limits

Measured on an ESP32 with `panasonic/hvac_panasonic`:

| | |
|-|-|
| Flash for irlingo (code) | about 44 KB |
| Flash per remote | its size without test vectors: 12 KB for `hvac_panasonic`; most remotes 2-14 KB |
| Memory per remote | about 1.4 times the remote's size, 16 KB for `hvac_panasonic`: each remote is parsed once at start-up and kept, with buffers for its longest code |
| Memory while sending | none: sending allocates nothing |

The figures are without the remote's test vectors, which are left out of the
firmware. ESPHome warns about remotes over 64 KB. Remotes with hard-coded codes from
`ir2irlingo --fallback` can be megabytes, too large for a microcontroller.

### On an ESP8266

The ESP8266 has 80 KB of memory in all, and Wi-Fi and ESPHome use a good part
of it. A remote takes more there than on an ESP32: the chip copies the
remote's text from flash to memory when it starts, next to the parsed remote.
Measured on a NodeMCU with ESPHome 2026.11 and an encrypted `api:`:

| On the device | Free memory |
|---------------|-------------|
| no remotes, only an infrared emitter and receiver | about 42 KB at start-up |
| a TV (`sony/RM-ED011`, 4 KB) | about 30 KB in use |
| a large air conditioner remote (`panasonic/hvac_panasonic`, 13 KB) | about 6 KB in use: works, with little to spare |
| both | does not start: out of memory |

So put one remote on an ESP8266, without `web_server:`, and leave out
`non_blocking`, which only the ESP32 has. Most air conditioner remotes are less
than half the size of the Panasonic one. For several remotes, use an ESP32, or
let Home Assistant build the codes: as an
[infrared emitter](home-assistant.md#an-esp32-with-esphome) the ESP8266 needs
no remotes, and all of irlingo's are available.

## Troubleshooting

- **Nothing happens:** check the transmitter and LED with
  [Testing with a visible LED](hardware.md#testing-with-a-visible-led), and the
  log for `Sent ...` lines.
- **`Remote ... has no feature ...`:** use a feature and value the remote has.
  `irlingo --remote NAME --help` on Linux lists them, as does the error message.
- **`Unknown remote ...` or `... is ambiguous`:** use the remote's full name,
  `manufacturer/model`, as the [irlingo website](https://mortenmathiasen.github.io/irlingo/) or `irlingo --list`
  shows it.
- **`Field 'key' is being redacted`:** a warning from ESPHome 2026.11, which
  hides settings named like secrets in its output. Remotes converted from LIRC
  call their buttons `key`; the warning is harmless.
