# ESPHome's air conditioners in irlingo

Which irlingo remote sends what each of [ESPHome](https://esphome.io/)'s IR climate platforms sends, and each protocol of its `heatpumpir` platform, as of ESPHome 2026.12.1: 38 of 47 platforms and models, and 45 of 55 protocols. This page is written by [tools/esphome_codes.py](../tools/esphome_codes.py) from the remotes' descriptions.

## Moving a climate entity to irlingo

With irlingo's ESPHome component the same air conditioner is one entry under `irlingo:`, and its climate entity has the remote's settings, also those the ESPHome platform lacks. The remote is also in Home Assistant's irlingo integration and on the command line. The climate entity of an ESPHome platform, e.g.

```yaml
climate:
  - platform: gree
    model: yan
    name: Living room
    sensor: room_temperature
```

becomes, with the remote of the tables below:

```yaml
external_components:
  - source: github://mortenmathiasen/irlingo
    components: [irlingo]

irlingo:
  - id: living_room
    remote: gree/hvac_gree_yan_esphome

climate:
  - platform: irlingo
    remote_id: living_room
    name: Living room
    sensor: room_temperature
```

The `remote_transmitter` stays. See [ESPHome](esphome.md) for the component's settings, e.g. the version after `@`, and for mapping the remote's features to the climate entity.

## IR climate platforms

| Platform | Model | irlingo remote |
|----------|-------|----------------|
| `airton` |  | none yet |
| `ballu` |  | `ballu/hvac_ballu_ykr` |
| `coolix` |  | `midea/hvac_midea_coolix` |
| `daikin` |  | `daikin/hvac_daikin_esphome` |
| `daikin_arc` |  | none yet |
| `daikin_brc` |  | `daikin/hvac_daikin_brc` |
| `delonghi` |  | `delonghi/hvac_delonghi` |
| `emmeti` |  | `emmeti/hvac_emmeti` |
| `friedrich` |  | `fujitsu/hvac_fujitsu_awyz` |
| `fujitsu_general` | `ARRAH2E` | `fujitsu/hvac_fujitsu_awyz` |
| `fujitsu_general` | `ARREW4E` | `fujitsu/hvac_fujitsu_arrew4e` |
| `gree` | `generic` | `gree/hvac_gree_esphome` |
| `gree` | `yan` | `gree/hvac_gree_yan_esphome` |
| `gree` | `yaa` | `gree/hvac_gree_yaa_esphome` |
| `gree` | `yac` | `gree/hvac_gree_yac_esphome` |
| `gree` | `yac1fb9` | `gree/hvac_gree_yac1fb9` |
| `gree` | `yb1fa` | `gree/hvac_gree_yb1fa` |
| `gree` | `yx1ff` | `gree/hvac_gree_yx1ff` |
| `gree` | `yag` | `gree/hvac_gree_yag` |
| `gree` | `yaw1f` | `gree/hvac_gree_yaw1f` |
| `gree` | `yaa1fb8` | `gree/hvac_gree_yaa1fb8` |
| `hitachi_ac344` |  | none yet |
| `hitachi_ac424` |  | `hitachi/hvac_hitachi_ac424` |
| `islandaire` |  | `islandaire/hvac_islandaire` |
| `midea_ir` |  | none yet |
| `mistral_ir` |  | `mistral/hvac_mistral` |
| `mitsubishi` |  | `mitsubishi/hvac_mitsubishi_esphome` |
| `noblex` |  | `noblex/hvac_noblex` |
| `panasonic_ir` | `DKE` | `panasonic/hvac_panasonic_dke_esphome` |
| `panasonic_ir` | `JKE` | `panasonic/hvac_panasonic_jke_esphome` |
| `panasonic_ir` | `LKE` | `panasonic/hvac_panasonic_lke_esphome` |
| `panasonic_ir` | `NKE` | `panasonic/hvac_panasonic_nke_esphome` |
| `panasonic_ir` | `CKP` | `panasonic/hvac_panasonic_ckp_esphome` |
| `panasonic_ir` | `RKR` | `panasonic/hvac_panasonic_rkr` |
| `panasonic_ir` | `PKE` | `panasonic/hvac_panasonic_jke` |
| `pd_pioneer_ir` |  | `pioneer/hvac_pd_pioneer` |
| `remko_ar715` |  | `remko/hvac_remko_ar715` |
| `samsung` |  | none yet |
| `siemens_ira211` |  | none yet |
| `toshiba` | `GENERIC` | `toshiba/hvac_toshiba_esphome` |
| `toshiba` | `RAC-PT1411HWRU-C` | none yet |
| `toshiba` | `RAC-PT1411HWRU-F` | none yet |
| `toshiba` | `RAS-2819T` | `toshiba/hvac_toshiba_ras_2819t` |
| `toshiba` | `RAS-B10N3KV2` | `toshiba/hvac_toshiba_esphome` |
| `toshiba` | `RAS-25J2KVSG-ND` | none yet |
| `toshiba` | `SEIYA` | `toshiba/hvac_toshiba_seiya` |
| `whynter` |  | `whynter/hvac_whynter` |

Without `model:`, `fujitsu_general` is `ARRAH2E`, `panasonic_ir` `JKE` and `toshiba` `GENERIC`; `gree` needs one.

A platform without a remote: ir2irlingo could not derive one that sends all its codes; a remote recorded from the real remote control is welcome, see [Recording a remote](recording.md). irlingo's `tcl/hvac_tcl112` is written from Home Assistant's infrared-protocols instead, and not compared with ESPHome's `tcl112` platform; irlingo's `whirlpool/hvac_whirlpool_dg11j1_3a` is written from Home Assistant's infrared-protocols instead, and not compared with ESPHome's `whirlpool` platform.

## heatpumpir protocols

ESPHome's `heatpumpir` platform sends with the [arduino-heatpumpir](https://github.com/ToniA/arduino-heatpumpir) library; its `protocol` names the air conditioner. irlingo's remotes send what the library sends.

| Protocol | irlingo remote |
|----------|----------------|
| `aux` | `aux/hvac_aux` |
| `ballu` | `ballu/hvac_ballu` |
| `carrier_mca` | `carrier/hvac_carrier_mca` |
| `carrier_nqv` | `carrier/hvac_carrier_nqv` |
| `daikin_arc417` | `daikin/hvac_daikin_arc417` |
| `daikin_arc480` | `daikin/hvac_daikin_arc480` |
| `daikin` | `daikin/hvac_daikin` |
| `electroluxyal` | `electrolux/hvac_electrolux_yal` |
| `fuego` | `fuego/hvac_fuego` |
| `fujitsu_awyz` | `fujitsu/hvac_fujitsu_awyz` |
| `gree` | `gree/hvac_gree` |
| `greeya` | `gree/hvac_gree_yaa` |
| `greeyan` | `gree/hvac_gree_yan` |
| `greeyac` | `gree/hvac_gree_yac` |
| `greeyt` | `gree/hvac_gree_yt` |
| `greeyap` | none yet |
| `hisense_aud` | `hisense/hvac_hisense_aud` |
| `hitachi` | `hitachi/hvac_hitachi` |
| `hyundai` | `hyundai/hvac_hyundai` |
| `ivt` | `ivt/hvac_ivt` |
| `midea` | `midea/hvac_midea` |
| `mitsubishi_fa` | `mitsubishi/hvac_mitsubishi_fa` |
| `mitsubishi_fd` | `mitsubishi/hvac_mitsubishi_fd` |
| `mitsubishi_fe` | `mitsubishi/hvac_mitsubishi_fe` |
| `mitsubishi_heavy_fdtc` | `mitsubishi_heavy/hvac_mitsubishi_heavy_fdtc` |
| `mitsubishi_heavy_zj` | `mitsubishi_heavy/hvac_mitsubishi_heavy_zj` |
| `mitsubishi_heavy_zm` | `mitsubishi_heavy/hvac_mitsubishi_heavy_zm` |
| `mitsubishi_heavy_zmp` | none yet |
| `mitsubishi_heavy_kj` | `mitsubishi/hvac_mitsubishi_kj` |
| `mitsubishi_msc` | `mitsubishi/hvac_mitsubishi_msc` |
| `mitsubishi_msy` | `mitsubishi/hvac_mitsubishi_msy` |
| `mitsubishi_sez` | `mitsubishi/hvac_mitsubishi_sez` |
| `panasonic_ckp` | `panasonic/hvac_panasonic_ckp` |
| `panasonic_dke` | `panasonic/hvac_panasonic_dke` |
| `panasonic_eke` | `panasonic/hvac_panasonic_eke` |
| `panasonic_jke` | `panasonic/hvac_panasonic_jke` |
| `panasonic_lke` | `panasonic/hvac_panasonic_lke` |
| `panasonic_nke` | `panasonic/hvac_panasonic_nke` |
| `samsung_aqv` | `samsung/hvac_samsung_aqv` |
| `samsung_fjm` | `samsung/hvac_samsung_fjm` |
| `sharp` | `sharp/hvac_sharp` |
| `toshiba_daiseikai` | `toshiba/hvac_toshiba_daiseikai` |
| `toshiba` | `toshiba/hvac_toshiba` |
| `zhlt01` | `zh/hvac_zhlt01` |
| `nibe` | `nibe/hvac_nibe` |
| `carrier_qlima_1` | none yet |
| `carrier_qlima_2` | none yet |
| `samsung_aqv12msan` | none yet |
| `zhjg01` | `zh/hvac_zhjg01` |
| `airway` | none yet |
| `bgh_aud` | none yet |
| `panasonic_altdke` | none yet |
| `philco_phs32` | `philco/hvac_philco_phs32` |
| `vaillantvai8` | none yet |
| `r51m` | none yet |

A protocol without a remote is one the recorder in [tools/heatpumpir](../tools/heatpumpir) does not record yet, though ESPHome uses the same library version, 1.0.42; see [Air conditioners supported by arduino-heatpumpir](remotes.md#air-conditioners-supported-by-arduino-heatpumpir).
