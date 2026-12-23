# irlingo with openHAB

> Tried with openHAB 5.3, version 4.2.0.202612220728 of the ESPHome binding and
> an ESP8266 (a LOLIN NodeMCU): a Sony TV reacted to the buttons, and the thermostat sent
> the Panasonic air conditioner's codes, not tried on an air conditioner. The
> [MQTT alternative](#alternative-mqtt) was tried with a simulated device.

irlingo's remotes work in [openHAB](https://www.openhab.org/) through a common
microcontroller running [ESPHome](https://esphome.io/): an air conditioner or
heat pump becomes a thermostat, and a TV's keys become switches. The remotes
are in the device's firmware, which builds the infrared codes itself. openHAB
connects directly to the device; Home Assistant is not needed.

```mermaid
flowchart LR
  O[openHAB<br>ESPHome binding] -->|Wi-Fi| E[ESP32<br>ESPHome + irlingo]
  E -->|infrared| A[Air conditioner]
  E -->|infrared| T[TV]
```

- [What you need](#what-you-need)
- [1. Connect an IR LED](#1-connect-an-ir-led)
- [2. Find your remotes](#2-find-your-remotes)
- [3. Install the firmware](#3-install-the-firmware)
- [4. Add the device to openHAB](#4-add-the-device-to-openhab)
- [5. Items](#5-items)
- [6. A sitemap and a rule](#6-a-sitemap-and-a-rule)
- [Changing or adding a remote](#changing-or-adding-a-remote)
- [On an ESP8266](#on-an-esp8266)
- [Recording and sharing a remote](#recording-and-sharing-a-remote)
- [Alternative: MQTT](#alternative-mqtt)
- [Troubleshooting](#troubleshooting)

## What you need

- openHAB 4.2 or newer.
- An ESP32 with an IR LED, within sight of the device it controls. Other
  microcontrollers work too, see [Supported chips](esphome.md#supported-chips);
  a [Tuya IR blaster](tuya-ir-blaster.md) needs no soldering. An ESP8266 has
  little memory, see [On an ESP8266](#on-an-esp8266).
- A computer with ESPHome 2026.11 or newer, see
  [Installing ESPHome](https://esphome.io/guides/installing_esphome), and a
  USB cable for the first installation.

## 1. Connect an IR LED

See [Connecting an IR LED](hardware.md#common-microcontrollers). The example
below uses GPIO4.

**Ready for the next step** when the LED sends, see
[Checking that the LED sends](hardware.md#checking-that-the-led-sends); or
check it in step 3, from the device's web page.

## 2. Find your remotes

Search the manufacturer or model on the
[irlingo website](https://mortenmathiasen.github.io/irlingo/). Each remote's
page shows its name, e.g. `panasonic/hvac_panasonic`, and its keys. If yours is
missing, see [Recording and sharing a remote](#recording-and-sharing-a-remote).

## 3. Install the firmware

1. Save [examples/esphome-openhab.yaml](examples/esphome-openhab.yaml) in an
   empty folder. It has a Panasonic air conditioner and a Sony TV.
2. Next to it, make `secrets.yaml` with your Wi-Fi and a key for the
   connection, made with `openssl rand -base64 32`:

   ```yaml
   wifi_ssid: "your network"
   wifi_password: "its password"
   api_key: "the key"
   ```

3. Replace the remotes and keys with your own:

   ```yaml
   irlingo:
     - id: aircon
       remote: panasonic/hvac_panasonic
     - id: tv
       remote: sony/RM-ED011

   climate:
     - platform: irlingo
       remote_id: aircon
       name: Air conditioner

   button:
     - platform: irlingo
       remote_id: tv
       name: TV power
       features: {key: KEY_POWER}
   ```

   openHAB's channels are named after `name`, so choose the names now. For
   another board or pin, change `board` and `pin`. More settings are in
   [irlingo on ESPHome](esphome.md#configuration).
4. Connect the ESP32 with USB and install:

   ```
   esphome run esphome-openhab.yaml
   ```

**Ready for the next step** when `http://irlingo.local/` shows the air
conditioner and the buttons, and they work from there. If the page opens but
the device does not react, look at the LED and its circuit, not at openHAB.

## 4. Add the device to openHAB

1. Install the *ESPHome* binding from openHAB's community marketplace, in the
   add-on store. It is made by the openHAB community, not by irlingo, see
   [its page](https://community.openhab.org/t/146849) and
   [documentation](https://github.com/seime/openhab-esphome). Install openHAB's
   own *Bluetooth Binding* too: the ESPHome binding does not start without it,
   also when you do not use Bluetooth.
2. openHAB finds the device by itself: open *Settings → Things → Inbox* and
   accept `irlingo`, with the thing ID `irlingo`, which the items below use.
3. Open the thing and enter the `api_key` from `secrets.yaml` as its
   encryption key.

Or as a file, `things/irlingo.things`:

```
Thing esphome:device:irlingo "irlingo" [ deviceId="irlingo", hostname="irlingo.local", encryptionKey="the key" ]
```

If openHAB cannot find `irlingo.local`, give the device a fixed address in your
router and use that as `hostname`.

**Ready for the next step** when the thing is *ONLINE*. Its channels then
appear by themselves:

| Channel | Item type | Values |
|---------|-----------|--------|
| `air_conditioner#mode` | String | the remote's modes: `OFF`, `HEAT`, `COOL`, `DRY`, `FAN_ONLY`, and `HEAT_COOL` for the remote's AUTO |
| `air_conditioner#target_temperature` | Number:Temperature | the nearest temperature the remote has is sent |
| `air_conditioner#fan_mode` | String | `AUTO` |
| `air_conditioner#custom_fan_mode` | String | the remote's own fan speeds, e.g. `MEDIUM` or `VERYFAST` |
| `tv_power` and the other buttons | Switch | `ON` sends the key; the switch goes back to `OFF` |

The fan speed has two channels because ESPHome keeps its standard speeds and a
remote's own apart. Setting one replaces the other: with one of the remote's own
speeds, `custom_fan_mode` shows it and `fan_mode` shows `ON`.

## 5. Items

In the user interface, use the thing's *Channels → Add Equipment to Model*. Or
as a file, `items/irlingo.items`:

```
String             AC_Mode        "Mode"                   { channel="esphome:device:irlingo:air_conditioner#mode" }
Number:Temperature AC_Temperature "Temperature [%.0f °C]"  { channel="esphome:device:irlingo:air_conditioner#target_temperature" }
String             AC_FanAuto     "Fan auto"               { channel="esphome:device:irlingo:air_conditioner#fan_mode" }
String             AC_FanSpeed    "Fan speed"              { channel="esphome:device:irlingo:air_conditioner#custom_fan_mode" }
Switch             TV_Power       "TV power"               { channel="esphome:device:irlingo:tv_power" }
Switch             TV_VolumeUp    "TV volume up"           { channel="esphome:device:irlingo:tv_volume_up" }
Switch             TV_VolumeDown  "TV volume down"         { channel="esphome:device:irlingo:tv_volume_down" }
Switch             TV_Mute        "TV mute"                { channel="esphome:device:irlingo:tv_mute" }
```

## 6. A sitemap and a rule

`sitemaps/irlingo.sitemap`:

```
sitemap irlingo label="Infrared" {
    Frame label="Air conditioner" {
        Switch   item=AC_Mode mappings=[OFF="Off", HEAT="Heat", COOL="Cool"]
        Setpoint item=AC_Temperature minValue=16 maxValue=30 step=1
        Selection item=AC_FanSpeed
        Switch   item=AC_FanAuto mappings=[AUTO="Auto"]
    }
    Frame label="TV" {
        Switch item=TV_Power      mappings=[ON="Power"]
        Switch item=TV_VolumeDown mappings=[ON="−"]
        Switch item=TV_VolumeUp   mappings=[ON="+"]
        Switch item=TV_Mute       mappings=[ON="Mute"]
    }
}
```

`rules/irlingo.rules`, heating at 21 °C every Friday at 16:00:

```
rule "Heat before the weekend"
when
    Time cron "0 0 16 ? * FRI"
then
    AC_Temperature.sendCommand(21)
    AC_Mode.sendCommand("HEAT")
end
```

An air conditioner's code carries all its settings. The binding collects
commands given within a moment into one, so the rule sends one code, not two.

## Changing or adding a remote

Change the YAML and run `esphome run esphome-openhab.yaml` again, now over
Wi-Fi. New buttons and thermostats appear as channels when the device is back
online. If you change a `name`, its channel gets a new name too, and the item
must be linked again.

To upgrade irlingo, change the version after `@` in `external_components`.

## On an ESP8266

A NodeMCU works (tested), and a Wemos D1 mini should too, with the IR LED on
`D2` (GPIO4). It has room for one remote, see the measurements in
[irlingo on ESPHome](esphome.md#on-an-esp8266); for an air conditioner and a TV
use an ESP32. In the example:

- replace the `esp32:` section:

  ```yaml
  esp8266:
    board: d1_mini
  ```

- leave out `web_server:`, to save memory, and `non_blocking`, which only the
  ESP32 has
- keep one remote under `irlingo:`, with its thermostat or buttons.

Without `web_server:` the device has no web page, so try the remote from
openHAB.

## Recording and sharing a remote

Recording does not need Home Assistant. With an IR receiver on the ESP32 and a
PC, follow [Path 3: ESPHome and a PC](recording.md#path-3-esphome-and-a-pc);
with a Raspberry Pi, [Path 2](recording.md#path-2-raspberry-pi).

Use your own remote at once with `file` instead of `remote`:

```yaml
irlingo:
  - id: tv
    file: my-tv.json
```

and [share it](recording.md#sharing-a-recorded-remote), so that others with the
same device find it in irlingo's next release.

## Alternative: MQTT

With an MQTT broker already running, ESPHome's
[MQTT client](https://esphome.io/components/mqtt/) can connect the device
instead, with add-ons from openHAB itself. In the YAML, replace the `api:`
section:

```yaml
mqtt:
  broker: 192.168.1.10
  username: !secret mqtt_username
  password: !secret mqtt_password
```

Remove `api:` when nothing uses it: ESPHome restarts the device every 15
minutes when nobody connects to it, unless its `reboot_timeout` is `0s`.

In openHAB, install the *MQTT Binding* and the *Home Assistant Binding*, and
add your broker as a thing. The second add-on only reads the message format
ESPHome uses to announce itself; Home Assistant is not involved. The device
then appears in the inbox. The channels differ from the ones above:

| Channel | Item type | Values |
|---------|-----------|--------|
| `air_conditioner#mode` | String | in lower case: `off`, `heat`, `cool`, `heat_cool` ... |
| `air_conditioner#temperature` | Number:Temperature | |
| `air_conditioner#fan-mode` | String | `auto` and the remote's own speeds, in one channel |
| `tv_power` and the other buttons | String | `PRESS` sends the key |

The same `mqtt:` section connects the device to other systems with MQTT, e.g.
Node-RED, ioBroker or Domoticz.

## Troubleshooting

- **The device is not in the inbox:** openHAB and the device must be on the
  same network, with mDNS between them. In Docker, openHAB needs
  `network_mode: host`. Or add the thing as a file, with the device's address.
- **The ESPHome binding is installed but finds nothing, and its things stay
  uninitialized:** install the *Bluetooth Binding* too, see step 4.
- **The thing stays offline:** compare the encryption key with `api_key` in
  `secrets.yaml`, and look at the thing's status text.
- **openHAB shows a setting the air conditioner does not have:** infrared has no
  reply, so openHAB shows what was sent last. It does not see the original
  remote control being used, or a code that did not arrive.
- **The device does not react:** try it from `http://irlingo.local/`. If that
  does not work either, see [Troubleshooting](troubleshooting.md).
- **Heat is refused, or a mode is missing:** the thermostat has only the modes
  of the remote you chose; another of the manufacturer's remotes may fit better.
