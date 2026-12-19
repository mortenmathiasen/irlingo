# A Tuya IR blaster as emitter

Cheap Tuya Wi-Fi IR blasters, sold as "AI Universal remote", "Smart IR" or
"IR remote control", have a Beken BK7231N chip that ESPHome supports. With
ESPHome on it, the blaster runs the [irlingo ESPHome component](esphome.md)
or serves as the infrared emitter for the
[Home Assistant integration](home-assistant.md), like any other microcontroller with an IR LED,
but in a finished case with several IR LEDs and its own USB supply. It sends
to anything with an IR receiver that irlingo has a remote for: TVs,
receivers and stereos, set-top boxes, projectors, fans, air conditioners and
heat pumps, lights, curtains and more.

![A round black Tuya IR blaster, about 6 cm across and USB powered, sending infrared to a TV, a stereo, a heat pump, a fan and anything else with an IR receiver](tuya-ir-blaster.svg)

They cost a few euros, e.g. this
[Tuya Wi-Fi IR remote on AliExpress](https://www.aliexpress.com/item/1005007804859733.html):
a round black puck, 63 × 63 × 24 mm, with Wi-Fi on 2.4 GHz. Listings rarely
say which chip is inside, and newer batches may have another chip or newer
firmware, see [The tested device](#the-tested-device).

This guide replaces the factory firmware over Wi-Fi, without opening the case
or soldering, using [tuya-cloudcutter](https://github.com/tuya-cloudcutter/tuya-cloudcutter).
It was tested on two units of the same model, described below; other units
may differ.

> **The pins that matter:** on both tested units the IR LEDs are driven by
> **P7**, not P26 as the factory configuration and the cloudcutter profile
> say, and the IR receiver is on **P8**, not P24. See
> [The IR pin: P7, not P26](#the-ir-pin-p7-not-p26).

## Ready-made firmware

Since irlingo 3.14.0, each release has ready-made firmware for this blaster:
an infrared emitter on P7 and a receiver on P8 for the
[Home Assistant integration](home-assistant.md), with no configuration to
write. It is built from [firmware/tuya-ir-blaster.yaml](../firmware/tuya-ir-blaster.yaml).
The steps are also on [Install an IR blaster or an ESP32]({W}).

1. **Flash it**, in one of two ways:
   - **With cloudcutter, instead of Kickstart:** download
     `irlingo-tuya-ir-blaster-<version>.ug.bin` from the
     [latest release](https://github.com/mortenmathiasen/irlingo/releases/latest)
     into cloudcutter's `custom-firmware` folder. In
     [2. Factory firmware to ESPHome Kickstart](#2-factory-firmware-to-esphome-kickstart),
     choose to flash custom firmware and pick that file.
   - **From Kickstart:** on a blaster that already runs ESPHome Kickstart,
     open its web page, e.g. `http://kickstart-bk7231n-tuya.local`, and upload
     `irlingo-tuya-ir-blaster-<version>.uf2` as a firmware update.
2. **Wi-Fi:** after Kickstart, nothing to do: the blaster keeps the network
   you gave Kickstart and joins it by itself. Firmware without networks of
   its own, as Kickstart and this one, shares the Wi-Fi saved on the device.
   Flashed straight from cloudcutter, the blaster knows no network yet: it
   opens a hotspot named after itself, e.g. `ir-blaster-a1b2c3`. Join it with
   a phone; a page asks for your 2.4 GHz network and its password.
3. **Home Assistant** discovers it: Settings → Devices & services → *Add*.
   Its *IR emitter* and *IR receiver* show up; add remotes with the
   [integration](home-assistant.md#adding-a-remote), or find and record them
   with the receiver.

The blue LED shows how far the blaster has come:

| LED | Meaning |
|-----|---------|
| fast blink | the setup hotspot is open, waiting for Wi-Fi settings |
| slow blink | connecting to Wi-Fi, or Wi-Fi lost |
| steady | on Wi-Fi, but Home Assistant is not connected yet |
| off | connected to Home Assistant |

ESPHome Builder then offers to *adopt* the blaster. Adopt it only to change
its configuration, e.g. to put remotes on the blaster itself with the irlingo
ESPHome component: the adopted configuration includes irlingo's, so it keeps
following irlingo's releases. Later firmware updates go over Wi-Fi from
ESPHome Builder, or by uploading a newer `.uf2` on the blaster's web page.

The rest of this guide sets the blaster up by hand, with a configuration of
your own.

- [Ready-made firmware](#ready-made-firmware)
- [The tested device](#the-tested-device)
- [1. Check that the device can be flashed](#1-check-that-the-device-can-be-flashed)
- [2. Factory firmware to ESPHome Kickstart](#2-factory-firmware-to-esphome-kickstart)
- [3. Kickstart to ESPHome with irlingo](#3-kickstart-to-esphome-with-irlingo)
- [The IR pin: P7, not P26](#the-ir-pin-p7-not-p26)
- [Configuration](#configuration)
- [Notes on the BK7231N](#notes-on-the-bk7231n)
- [Finding the IR pins on another unit](#finding-the-ir-pins-on-another-unit)

## The tested device

| | |
|-|-|
| Sold as | Tuya universal IR remote ("AI Universal remote", "Smart IR") |
| Chip and module | Beken **BK7231N**, module **CB3S** |
| Factory firmware | 2.0.0, cloudcutter profile `oem_bk7231n_irbox_mol_ty` |
| ESPHome board | `generic-bk7231n-qfn32-tuya` |
| IR transmit pin | **P7**, active high (tested) |
| IR receive pin | **P8**, active low (tested); not P24 as the factory configuration says. Not needed for sending |
| Blue LED | **P24**, active high (tested); the factory configuration's `infrr=24` is the LED, not the receiver |

Other BK7231N IR blasters are similar, but the pins can differ from unit to
unit: if yours does not send, find the pin as in
[Finding the IR pin on another unit](#finding-the-ir-pins-on-another-unit).
Blasters with a BK7231T or RTL8720CF chip need other firmware images, and
newer factory firmware may be patched against cloudcutter.

## 1. Check that the device can be flashed

cloudcutter works only for factory firmware versions it has a profile for.
To find the version before flashing:

- In the [Tuya IoT Platform](https://iot.tuya.com/), with the device linked to
  a cloud project and an active IoT Core subscription (the free trial is
  enough; an expired one gives error `28841002`), use *Cloud → API Explorer*
  to call:
  - `GET /v2.0/cloud/thing/{device_id}/firmware`, *Get Update Information*
  - `GET /v2.0/cloud/thing/{device_id}`, *Query Device Details*
- Note the firmware version and the chip or module of each module, and look
  them up in cloudcutter's device list. Both tested units matched
  `oem-bk7231n-irbox-mol-ty-2.0.0`.

Use only these read-only calls: a call that starts or schedules a firmware
update can install a version cloudcutter cannot flash. Keep the project's
access secret to yourself.

Without this check, cloudcutter's profile list (step 2) also shows which
devices it knows; picking the wrong profile simply fails.

## 2. Factory firmware to ESPHome Kickstart

ESPHome Kickstart is a minimal ESPHome firmware that can be updated over the
air. cloudcutter installs it through a weakness in the factory firmware, by
pretending to be the Tuya cloud.

**You need** a computer running Linux natively, since cloudcutter moves the
Wi-Fi adapter into a container, which only works there:

- A Raspberry Pi Zero 2 W, 3 or 4 with Raspberry Pi OS Lite works, using its
  built-in Wi-Fi; see cloudcutter's
  [instructions for the Raspberry Pi](https://github.com/tuya-cloudcutter/tuya-cloudcutter/blob/main/HOST_SPECIFIC_INSTRUCTIONS.md).
- On a Windows or Mac PC, start Linux from a live USB stick, e.g. Ubuntu.
  Docker Desktop and WSL2 cannot hand the Wi-Fi adapter over; a virtual
  machine may work if a USB Wi-Fi adapter is passed through to it.
- Without Linux, the only way is flashing over the module's serial port,
  e.g. with ltchiptool, which means opening the case.

The Linux computer needs:

- a Wi-Fi adapter that supports access point mode; a wired network connection
  alongside it is fine,
- Docker or Podman, and `iw` (the script says what is missing),
- [tuya-cloudcutter](https://github.com/tuya-cloudcutter/tuya-cloudcutter),
  with the Kickstart image for the BK7231**N** in its `custom-firmware/`
  directory, e.g. `ESPHome-kickstart-bk7231n-tuya-2026-10-06.ota.ug.bin`.
  There are separate images for the BK7231T and the RTL8720CF.

**Flash:**

```bash
cd tuya-cloudcutter
sudo ./tuya-cloudcutter.sh -w wlo1 -r -f ESPHome-kickstart-bk7231n-tuya-2026-10-06.ota.ug.bin
```

- `-w`: the Wi-Fi adapter, as `iw dev` lists it.
- `-r`: reset the saved Wi-Fi state first, to avoid stale state.
- `-f`: the firmware file name in `custom-firmware/`, without a path.
- When asked how to choose the device, pick **By firmware version and name**,
  then **2.0.0 - BK7231N** and the profile **`oem_bk7231n_irbox_mol_ty`**. The
  profile is fetched online; *From device-profiles* lists only profiles in the
  local `device-profiles/` folder, which does not include it.

**Pairing mode:** the script waits for the device's setup access point, which
it opens only in pairing mode, with its LED blinking fast. The blaster has no
obvious button; the reset button is small and recessed. Power it on and hold
the button until the LED blinks fast. If the script keeps scanning or stops
at "waiting for AP", the device did not enter pairing mode: reset it again.

**Be patient during the update.** The blaster first downloads the whole
image, shown as `send complete, request range: bytes=0-…`, and then writes it
while it reports its progress. The progress can stay at a low number, e.g.
7%, for many minutes and creep up a few percent at a time. Do not stop the
script with Ctrl+C: on the second tested unit an interrupted run left the
factory firmware in place, and the next run, left alone, succeeded. Wait for:

```
Flashing should be complete.  It takes about 15 seconds for the device to reboot and verify the flash was valid.
```

The device then restarts with Kickstart by itself; there is no need to unplug
it. The script also prints the device's MAC address, useful for finding it on
the network later.

**Get the Wi-Fi adapter back.** cloudcutter moves the adapter into its
container, and after the script ends it may not come back: `iw dev` lists no
interface. Reload the driver, here for an Intel adapter:

```bash
sudo modprobe -r iwlmvm iwlwifi
sudo modprobe iwlwifi
```

Run the two commands separately: chained with `&&`, the reload may not
happen and the adapter stays gone. Restarting the computer also works.

## 3. Kickstart to ESPHome with irlingo

Kickstart knows no Wi-Fi yet, so it opens an open access point, named
`kickstart-bk7231n-tuya` on the tested units, about a minute after it
starts. The first start after flashing can take a minute or two longer.

1. Join `kickstart-bk7231n-tuya` with a phone; a setup page opens, or browse
   to `http://192.168.4.1`. Choose your 2.4 GHz network and enter its
   password.
2. If the access point is still there a minute later, unplug the blaster for
   ten seconds. On the second tested unit Kickstart joined Wi-Fi only after
   this restart.
3. Kickstart shows up on the network as `kickstart-bk7231n-tuya.local`, and in
   ESPHome Builder as a device to adopt. The router's client list shows its
   address, or look for the MAC address cloudcutter printed.
4. Create the device's configuration, see [Configuration](#configuration).
5. Install it over the network: ESPHome Builder → the device → *Install* →
   *Wirelessly*. If the device is not discovered, set
   `wifi: use_address:` to Kickstart's IP address for this first install.
6. The device restarts with ESPHome and irlingo; its entities show up in Home
   Assistant through the ESPHome integration.

Keep the default ports, 6053 for the API and 8892 for firmware updates, in
this first configuration. ESPHome Builder uploads to the port the *new*
configuration names, while Kickstart listens on 8892, so a configuration with
another `ota:` port cannot be installed over Kickstart. Change ports, if
needed, in a later update.

Later changes are ordinary ESPHome updates over Wi-Fi; cloudcutter is no
longer needed.

## The IR pin: P7, not P26

The factory configuration and the cloudcutter profile give `infre=26` (IR
send) and `infrr=24` (IR receive). On both tested units the sending pin is
wrong: P26, steady or with a 38 kHz carrier, gives no infrared at all. P7
lights the IR LEDs, seen as a faint purple glow through a phone camera, and
`remote_transmitter` on P7 controls real devices:

```yaml
remote_transmitter:
  id: ir_tx
  pin: P7                    # the IR LEDs; not P26
  carrier_duty_percent: 50%
```

P7 is active high, so the transmitter needs no `inverted:`.

## Configuration

A configuration with irlingo's remotes on the blaster, here a TV button and a
heat pump as a climate entity as examples; any other remote works the same way, and the `infrared` emitter for the
[Home Assistant integration](home-assistant.md). Keep the parts you need:

```yaml
esphome:
  name: ir-blaster
  friendly_name: IR blaster

bk72xx:
  board: generic-bk7231n-qfn32-tuya

logger:
api:
  encryption:
    key: !secret api_key
ota:
  - platform: esphome
wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password
  ap:
    ssid: IR blaster Fallback Hotspot
captive_portal:

external_components:
  - source: github://mortenmathiasen/irlingo@v3.15.1
    components: [irlingo]

remote_transmitter:
  id: ir_tx
  pin: P7                    # the IR LEDs on the tested units
  carrier_duty_percent: 50%

# The emitter for the Home Assistant integration
infrared:
  - platform: ir_rf_proxy
    name: IR emitter
    remote_transmitter_id: ir_tx

# irlingo's remotes on the blaster itself
irlingo:
  - id: tv
    remote: sony/RM-ED011
  - id: heatpump
    remote: panasonic/hvac_panasonic

button:
  - platform: irlingo
    remote_id: tv
    name: TV power
    features: {key: KEY_POWER}
  - platform: irlingo
    remote_id: tv
    name: TV volume up
    features: {key: KEY_VOLUMEUP}

climate:
  - platform: irlingo
    remote_id: heatpump
    name: Heat pump
    fixed: {option: AUTO, updown: AUTO, leftright: AUTO}
    visual: {min_temperature: 16, max_temperature: 30}
```

The blaster's built-in receiver is on P8. With it as an infrared receiver,
Home Assistant can find your remote from a key you press, or record a remote
irlingo does not have, see
[Finding or recording a remote with a receiver](home-assistant.md#finding-or-recording-a-remote-with-a-receiver).
Add the `remote_receiver`, and the receiver to the `infrared:` list:

```yaml
remote_receiver:
  id: ir_rx
  pin:
    number: P8  # the IR receiver; not P24 as the factory configuration says
    inverted: true
    mode:
      input: true
      pullup: true
  tolerance: 25%

infrared:
  - platform: ir_rf_proxy
    name: IR emitter
    remote_transmitter_id: ir_tx
  - platform: ir_rf_proxy
    name: IR receiver
    receiver_frequency: 38kHz
    remote_receiver_id: ir_rx
```

To see the codes in the device's log too, add `dump: all` to
`remote_receiver`. On the tested unit, P24 received nothing; watching every
free pin as a `gpio` binary sensor while pressing a remote showed the
receiver's output on P8 alone, as in
[Finding the IR pins on another unit](#finding-the-ir-pins-on-another-unit).

**Check it:** point the blaster at the TV and press *TV power* in Home
Assistant. On both tested units, switching the TV on and off with the irlingo
component worked once the transmitter was on P7. The configuration above,
with the `infrared` emitter, compiles to 14% RAM and 67% flash. The emitter
works with the integration too: a heat pump's climate card in Home Assistant
sends through it.

ESPHome Builder's editor in the browser can break the indentation of pasted
text. Editing `/config/esphome/ir-blaster.yaml` with the File editor or
Terminal app is more reliable; then install from ESPHome Builder.

## Notes on the BK7231N

- On the BK7231N, ESPHome's `remote_transmitter` makes the carrier in
  software. Use a recent ESPHome, 2026.9 or newer; older versions may fail to
  compile `remote_transmitter` for it. CI compiles irlingo for the BK7231N,
  see [Supported chips](esphome.md#supported-chips).
- `non_blocking: true` is not supported on the BK7231N; leave it out.
- Firmware updates over the network use port 8892 on the BK7231N, not 3232
  as on the ESP32.
- **WireGuard** works, as in [A microcontroller in another place](remote-location.md):
  Home Assistant reached the blaster through the tunnel, but only with
  `netmask: 255.255.255.0` in `wireguard:`. Without it the handshake succeeds,
  yet the blaster sends its replies over Wi-Fi instead of through the tunnel,
  and Home Assistant reports "Unable to connect to the ESPHome device".
- One button press is a very short burst, easy to miss through a phone
  camera. Test against the real device, or keep the pin on as in the next
  section.

## Finding the IR pins on another unit

If a blaster sends nothing with a plausible configuration, find the pin of its
IR LEDs:

1. Install a test configuration with every usable pin as a `gpio` switch:
   P0, P1, P7, P8, P9, P10, P11, P14, P16, P17, P20, P21, P22, P23, P24, P26
   and P28. Leave out P6 (reset) and P12 and P13 (flash).
2. Point a phone camera at the blaster's IR window and turn the switches on
   one at a time, for a few seconds each. The pin that makes the window glow
   is the IR LEDs' pin; often it is faintly visible to the eye too.
   - To automate it, an `interval` with a global counter can turn each pin on
     for about 4 seconds and log `### STEP n : P<x>` with `ESP_LOGW`, so the
     log tells which pin lit.
   - If no single pin lights it, try pairs, since some units switch the LEDs
     through a second enable pin, and a 38 kHz carrier, since an LED behind a
     capacitor does not light from a steady level.
3. Set `remote_transmitter: pin:` to that pin. Add `inverted: true` only if a
   steady low, not high, lights the LEDs.

With many switches, ids like `a0`, `a1`, … avoid an ESPHome quirk with ids
whose names start alike, such as `s1` and `s16`.

### The receiver's pin

To find the pin of the built-in receiver, install a test configuration with
each free pin as a `gpio` binary sensor that logs its changes, leaving out the
transmitter's pin:

```yaml
binary_sensor:
  - platform: gpio
    pin:
      number: P8
      mode:
        input: true
        pullup: true
    name: Pin test P8
    internal: true
    on_state:
      - logger.log:
          level: WARN
          format: "### PIN P8 -> %d"
          args: [x]
  # ... the same for P9, P10, P11, P14, P16, P17, P20, P21, P22, P23, P24, P26, P28
```

Open the log and press keys on a remote pointed at the blaster. The
receiver's pin is the one that changes, in bursts, while a key is pressed; it
rests at 1 and drops to 0 for a code, so use it with `inverted: true`. On the
tested unit that was P8 alone.
