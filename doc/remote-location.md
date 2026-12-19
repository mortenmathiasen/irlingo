# A microcontroller in another place

A common microcontroller with an IR LED can sit on another network than Home Assistant's, e.g.
in a summer house, and still be controlled from Home Assistant at home. Only
the microcontroller is needed there: it connects home through a
[WireGuard](https://www.wireguard.com/) tunnel, and Home Assistant reaches it
through that tunnel. This works the same for the
[ESPHome component](esphome.md) and for an emitter used by the
[Home Assistant integration](home-assistant.md).

A Tuya IR blaster flashed with ESPHome works here as well as an ESP32, see
[A Tuya IR blaster as emitter](tuya-ir-blaster.md); this was tested with one,
side by side with an ESP32 in the same tunnel.
Its BK7231N chip needs two differences, both marked below: `netmask` in the
`wireguard` part, and port 8892 instead of 3232 for firmware updates. Where
this guide says ESP32, read the blaster.

The guide uses an ESP32. ESPHome's `wireguard` also runs on the other ESP32
chips and the ESP8266, but not on the RP2040, nor on the ESP32-H2, which
connects over Thread without the IPv4 that `wireguard` needs.

Tested with Home Assistant 2026.11 and 2026.12 on Home Assistant OS, the
community WireGuard app 0.14 and ESPHome 2026.11.

- [How it works](#how-it-works)
- [At home: the WireGuard app](#at-home-the-wireguard-app)
  - [Several devices in one tunnel](#several-devices-in-one-tunnel)
- [On the ESP32](#on-the-esp32)
  - [Starting from the ready-made firmware](#starting-from-the-ready-made-firmware)
  - [Several Wi-Fi networks](#several-wi-fi-networks)
  - [Test the tunnel over a phone hotspot](#test-the-tunnel-over-a-phone-hotspot)
- [In Home Assistant](#in-home-assistant)
- [Moving the ESP32](#moving-the-esp32)
- [Troubleshooting](#troubleshooting)

## How it works

```
summer house                         home
ESP32 ── Wi-Fi ── router ── internet ── router (UDP 51820) ── Home Assistant
172.27.66.2  ═════════ WireGuard tunnel ═════════  WireGuard app 172.27.66.1
```

- The ESP32 opens the tunnel and keeps it open, so nothing needs to be set up
  on the summer house's router.
- At home, the router forwards UDP port 51820 to Home Assistant, and a
  dynamic DNS name, e.g. from [DuckDNS](https://www.duckdns.org/), finds the
  home's public address.
- The WireGuard app runs in its own container, not on Home Assistant's
  network, so Home Assistant cannot reach the tunnel's addresses directly.
  The app therefore forwards the ESPHome ports, 6053 (API) and 3232 (firmware
  updates), from its own address to the ESP32. Home Assistant connects to the
  app's host name, `a0d7b954-wireguard`, and ends up on the ESP32.

Pick tunnel addresses outside every network involved; `172.27.66.0/24` is an
example. If the home network is e.g. `10.0.0.0/8`, a tunnel in `10.x` would
clash with it.

If Tailscale is installed too, the two do not conflict: they use different
interfaces and addresses.

## At home: the WireGuard app

1. Forward UDP port 51820 on the home router to Home Assistant's address.
2. Install the *WireGuard* app from the community app repository (Settings →
   Apps), and configure it, with your own host name:

   ```yaml
   server:
     host: myhome.duckdns.org
     addresses:
       - 172.27.66.1
     dns: []
     post_up: >-
       iptables -A FORWARD -i %i -j ACCEPT;
       iptables -A FORWARD -o %i -j ACCEPT;
       iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE;
       iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 6053 -j DNAT --to-destination 172.27.66.2;
       iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 3232 -j DNAT --to-destination 172.27.66.2;
       iptables -t nat -A POSTROUTING -o %i -j MASQUERADE
     post_down: >-
       iptables -D FORWARD -i %i -j ACCEPT;
       iptables -D FORWARD -o %i -j ACCEPT;
       iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE;
       iptables -t nat -D PREROUTING -i eth0 -p tcp --dport 6053 -j DNAT --to-destination 172.27.66.2;
       iptables -t nat -D PREROUTING -i eth0 -p tcp --dport 3232 -j DNAT --to-destination 172.27.66.2;
       iptables -t nat -D POSTROUTING -o %i -j MASQUERADE
   peers:
     - name: ir-summerhouse
       addresses:
         - 172.27.66.2
       allowed_ips: []
       client_allowed_ips:
         - 172.27.66.0/24
   ```

   Peer names may hold letters, digits and `-`, not `_`.
3. Start the app. It writes the peer's configuration to
   `/ssl/wireguard/ir-summerhouse/client.conf`, e.g. readable with the File
   editor app. Its `PrivateKey` is the ESP32's private key; the `PublicKey`
   under `[Peer]` is the server's public key.

**A Tuya IR blaster or another BK72xx device** receives firmware updates on
port 8892, not 3232: use 8892 in the two `--dport 3232` lines.

One forwarded port pair serves one ESP32. For more devices, see
[Several devices in one tunnel](#several-devices-in-one-tunnel).

### Several devices in one tunnel

Each device gets a peer of its own, with its own tunnel address and its own
ports, so several devices work side by side, on the same Wi-Fi or in
different places. Tested with a Tuya IR blaster and an ESP32 receiver:

| Device | Peer address | API port | OTA port |
|-|-|-|-|
| Tuya IR blaster (BK7231N) | 172.27.66.2 | 6053 | 8892 |
| ESP32 receiver | 172.27.66.3 | 6054 | 3232 |

- **Pick the OTA ports so that each device keeps its default.** A BK72xx
  listens on 8892 and an ESP32 on 3232, so a blaster and an ESP32 need no
  change. Two devices of the same kind need different OTA ports, and an OTA
  port cannot be changed over the network: ESPHome Builder uploads to the
  port the *new* configuration names, while the device still listens on the
  old one. Install such a change once over USB.
- **Change the API port instead where two would clash.** Set it with
  `api: port: 6054` on the device and connect Home Assistant to that port.
  The API port does not affect firmware updates, so this installs over the
  network.
- **Forward each pair to its peer** in `post_up`, and the same lines with
  `-D` in `post_down`:

  ```
  iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 6053 -j DNAT --to-destination 172.27.66.2;
  iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 8892 -j DNAT --to-destination 172.27.66.2;
  iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 6054 -j DNAT --to-destination 172.27.66.3;
  iptables -t nat -A PREROUTING -i eth0 -p tcp --dport 3232 -j DNAT --to-destination 172.27.66.3;
  ```

- **Add the peer:**

  ```yaml
  peers:
    - name: ir-summerhouse
      addresses:
        - 172.27.66.2
      allowed_ips: []
      client_allowed_ips:
        - 172.27.66.0/24
    - name: ir-receiver
      addresses:
        - 172.27.66.3
      allowed_ips: []
      client_allowed_ips:
        - 172.27.66.0/24
      public_key: <the device's public key>
  ```

  The app writes keys for a new peer to `/ssl/wireguard/<name>/client.conf`
  when it starts. Or make the key pair yourself with
  `wg genkey | tee private.key | wg pubkey`, put the public key in the peer's
  `public_key`, and the private key in ESPHome Builder's secrets; then
  nothing needs to be copied out of the app.

Restarting the app briefly drops every tunnel; the devices make a new
handshake by themselves within a minute or two.

## On the ESP32

Add the summer house's Wi-Fi, the tunnel and a clock (WireGuard needs the
time), and tell ESPHome Builder to reach the device through the app:

```yaml
wifi:
  networks:
    - ssid: !secret wifi_ssid
      password: !secret wifi_password
    - ssid: "Summer house"
      password: !secret summerhouse_wifi_password
  use_address: a0d7b954-wireguard

time:
  - platform: sntp

wireguard:
  address: 172.27.66.2
  netmask: 255.255.255.0     # needed on a BK72xx, e.g. the Tuya IR blaster
  private_key: !secret wg_private_key
  peer_endpoint: myhome.duckdns.org
  peer_port: 51820
  peer_public_key: !secret wg_server_public_key
  peer_allowed_ips:
    - 172.27.66.0/24
  peer_persistent_keepalive: 25s
```

Put the keys from `client.conf` and the Wi-Fi password in ESPHome Builder's
secrets. With both networks listed, the ESP32 joins whichever is in range, so
it can be tested at home first: the tunnel comes up from the home network too.

The first install of the tunnel configuration goes over the home network.
If ESPHome Builder does not find the device, set `use_address` to its home
address for that install, and to `a0d7b954-wireguard` afterwards.

### Starting from the ready-made firmware

irlingo's [ready-made firmware](home-assistant.md#ready-made-firmware-no-configuration),
for a Tuya IR blaster or an ESP32, has no tunnel: WireGuard needs the
device's own address and keys and your home's address, which ESPHome builds
into the firmware, so one file for everyone cannot carry them. Add them after
flashing:

1. **Flash the ready-made firmware and set up Wi-Fi at home**, see
   [Ready-made firmware](tuya-ir-blaster.md#ready-made-firmware). Home
   Assistant discovers the device.
2. **Adopt it** in ESPHome Builder: *Adopt* on the discovered device. The
   adopted configuration includes irlingo's firmware as a package, at the
   release it came from, and adds an API encryption key and your Wi-Fi:

   ```yaml
   substitutions:
     name: ir-blaster-a1b2c3
     friendly_name: IR blaster a1b2c3
   packages:
     mortenmathiasen.irlingo-tuya-ir-blaster: github://mortenmathiasen/irlingo/firmware/tuya-ir-blaster.yaml@v3.15.2
   esphome:
     name: ${name}
     name_add_mac_suffix: false
     friendly_name: ${friendly_name}
   api:
     encryption:
       key: ...
   wifi:
     ssid: !secret wifi_ssid
     password: !secret wifi_password
   ```

3. **Add the tunnel below it**: the summer house's Wi-Fi, `use_address`,
   `time` and `wireguard` as [above](#on-the-esp32), replacing the adopted
   `wifi:` part with the `networks:` list. Keep `netmask` on the Tuya IR
   blaster.
4. **Install it** from ESPHome Builder while the device is still at home;
   the first install goes over the home network, as above.
5. **Move the device** and continue with [In Home Assistant](#in-home-assistant).

The package keeps the emitter, receiver and status LED of the ready-made
firmware, so the device works the same in Home Assistant, and a later
release only needs its tag (`@v3.15.2`) changed and an install through the
tunnel. The firmware's hotspot and web page stay too: if the device cannot
join any network listed, it opens its hotspot again.

### Several Wi-Fi networks

A device that moves between places can know all of their networks. With
several in range it joins the one with the highest `priority`; a phone's
hotspot makes a last resort before the fallback access point:

```yaml
wifi:
  networks:
    - ssid: "Summer house"
      password: !secret summerhouse_wifi_password
      priority: 20
    - ssid: !secret wifi_ssid                   # home
      password: !secret wifi_password
      priority: 10
    - ssid: "My iPhone"                         # hotspot, last resort
      password: !secret iphone_hotspot_password
      priority: 0
  ap:
    ssid: IR summerhouse Fallback Hotspot
  use_address: a0d7b954-wireguard
```

The device chooses when it connects, e.g. after a restart or a lost
connection; while connected it stays put. An iPhone's hotspot is named after
the phone (Settings → General → About → Name), and the device needs
*Maximize Compatibility* turned on for 2.4 GHz.

### Test the tunnel over a phone hotspot

At home the tunnel runs over the home network. A phone's hotspot, with the
phone's Wi-Fi turned off, sends it over mobile data instead, as in the
summer house:

1. Give the hotspot the highest priority for the test, e.g. `priority: 30`,
   and install through the tunnel. The device restarts and joins the hotspot.
2. Check its log in ESPHome Builder: the Wi-Fi part shows the hotspot's name
   and an address like `172.20.10.x`, and `wireguard` reports
   *Remote peer is online*. The home router no longer lists the device.
3. Send something from Home Assistant, e.g. a TV's power button.
4. Set the priority back and install again, which tests a firmware update
   over mobile data too.

The `netmask` is needed on a BK72xx chip, e.g. the Tuya IR blaster. Without it
the handshake succeeds, but the device sends its replies to Home Assistant over
Wi-Fi instead of through the tunnel, so Home Assistant cannot connect. An ESP32
routes by `peer_allowed_ips` and works without it; the netmask does no harm
there.

The ESP32 must find a 2.4 GHz network; most ESP32 chips cannot use 5 GHz.

## In Home Assistant

Point the ESPHome integration at the app: Settings → Devices & services →
ESPHome → the device → ⋮ → *Reconfigure*, host `a0d7b954-wireguard`, port
6053. Home Assistant then connects through the tunnel; the WireGuard app's log
shows the ESP32's latest handshake and its public address.

While the ESP32 is on the home network, Home Assistant discovers it by mDNS
and may set the host back to its address on the home network. To stop that,
turn mDNS off on the ESP32; it is not needed once the host is set by hand:

```yaml
mdns:
  disabled: true
```

ESPHome Builder may then show the device as offline although it works.
It may also show it as online when it is not: with `use_address` set to the
app, it sees the app, not the device. The integration's entities and the
app's handshakes tell the truth.

A device that Home Assistant does not use, e.g. a receiver for recording
remotes, needs no integration and can keep mDNS on. Its log is read through
the tunnel in ESPHome Builder (*Logs*), from anywhere. A computer at home
reaches it by mDNS while it is on the home network, but cannot reach the
tunnel addresses, which only exist inside the app.

## Moving the ESP32

1. Unplug it at home, soon after setting the host, so mDNS has no time to
   change it back.
2. Plug it in at the new place, and wait a minute or two for Wi-Fi, the clock
   and the tunnel.
3. Check the host in the integration (see above) and correct it if it holds a
   home network address.
4. Send something, e.g. from a dashboard card.

## Troubleshooting

- **The entities stay unavailable:** check the integration's host, then the
  WireGuard app's log for a recent handshake from the ESP32.
- **No handshake:** the ESP32 has no Wi-Fi or no clock yet, the home router
  does not forward UDP 51820, or the dynamic DNS name points to an old address.
  If the ESP32 cannot join a network, it opens its fallback hotspot (`ap:`) after
  a minute; check the network name, the password and that it is 2.4 GHz.
- **Handshakes, but Home Assistant reports "Unable to connect to the ESPHome
  device":** on a BK72xx device, e.g. the Tuya IR blaster, add
  `netmask: 255.255.255.0` to `wireguard:`, see [On the ESP32](#on-the-esp32).
- **Firmware updates fail with "No route to host" to a home network address:**
  ESPHome Builder remembers the address it last discovered. Restart the
  *ESPHome Device Builder* app; it then uses `use_address`.
- **A firmware update over the tunnel fails:** check that port 3232 is
  forwarded in `post_up`, or 8892 for a BK72xx device; the first install can
  always be done over USB, or over the home network.
- **Handshakes again after the app restarted, but the entities stay
  unavailable:** Home Assistant waits longer between attempts after many
  failures. Reload the device's ESPHome integration entry (⋮ → *Reload*).
- **The device left a phone's hotspot and does not come back:** when a
  hotspot it was on is turned off, the device may not rejoin another network
  by itself. Unplug it for ten seconds; it then picks the best network in
  range.
- **The first handshake comes a minute after boot:** the device needs Wi-Fi
  and the time first. A connection attempt from Home Assistant in that minute
  fails; try again.
