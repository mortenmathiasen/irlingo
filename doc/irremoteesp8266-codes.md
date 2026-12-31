# IRremoteESP8266's air conditioners in irlingo

Which irlingo remote sends what each air conditioner protocol of [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) sends, as of version 2.9.0: 76 of the 91 protocols and models, 51 of them with a remote derived from the library, the others with another irlingo remote that sends the same codes for each mode, temperature and fan speed. This page is written by [tools/irremoteesp8266_codes.py](../tools/irremoteesp8266_codes.py) from the remotes' descriptions.

The protocol names are the library's, which [Tasmota](https://tasmota.github.io/docs/Tasmota-IR/) also uses: the `Vendor` of an `IRhvac` command, e.g. `{"Vendor":"COOLIX"}`, is the protocol below. Where the library knows several models of a protocol, the model is the one it names. A Tasmota device with an IR LED can send irlingo's codes, see [Tasmota](home-assistant.md#tasmota).

| Protocol | Model | irlingo remote |
|----------|-------|----------------|
| `LG` | `GE6711AR2853M` | `lg/hvac_lg_ge6711ar2853m` |
| `LG` | `AKB75215403` | `lg/hvac_lg_ge6711ar2853m` (sends the same codes) |
| `LG` | `AKB74955603` | none yet |
| `LG` | `AKB73757604` | none yet |
| `LG` | `LG6711A20083V` | `lg/hvac_lg_ge6711ar2853m` (sends the same codes) |
| `COOLIX` |  | `midea/hvac_midea` (sends the same codes) |
| `DAIKIN` |  | `daikin/hvac_daikin` (sends the same codes) |
| `KELVINATOR` |  | `hyundai/hvac_hyundai` (sends the same codes) |
| `MITSUBISHI_AC` |  | `mitsubishi/hvac_mitsubishi` |
| `GREE` | `YAW1F` | `noblex/hvac_noblex` (sends the same codes) |
| `GREE` | `YBOFB` | `hyundai/hvac_hyundai` (sends the same codes) |
| `GREE` | `YX1FSF` | `hyundai/hvac_hyundai` (sends the same codes) |
| `ARGO` | `SAC_WREM2` | none yet |
| `ARGO` | `SAC_WREM3` | `argo/hvac_argo_sac_wrem3` |
| `TROTEC` |  | `trotec/hvac_trotec` |
| `TOSHIBA_AC` | `A` | `toshiba/hvac_toshiba_a` |
| `TOSHIBA_AC` | `B` | `toshiba/hvac_toshiba_a` (sends the same codes) |
| `FUJITSU_AC` | `ARRAH2E` | `fujitsu/hvac_fujitsu_arrah2e` |
| `FUJITSU_AC` | `ARDB1` | `fujitsu/hvac_fujitsu_ardb1` |
| `FUJITSU_AC` | `ARREB1E` | `fujitsu/hvac_fujitsu_arrah2e` (sends the same codes) |
| `FUJITSU_AC` | `ARJW2` | `fujitsu/hvac_fujitsu_ardb1` (sends the same codes) |
| `FUJITSU_AC` | `ARRY4` | `fujitsu/hvac_fujitsu_arrah2e` (sends the same codes) |
| `FUJITSU_AC` | `ARREW4E` | `fujitsu/hvac_fujitsu_arrew4e_irremoteesp8266` |
| `MIDEA` |  | none yet |
| `HAIER_AC` |  | `haier/hvac_haier` |
| `HITACHI_AC` |  | `hitachi/hvac_hitachi_irremoteesp8266` |
| `HITACHI_AC1` | `R_LT0541_HTA_A` | `hitachi/hvac_hitachi_ac1_r_lt0541_hta_a` |
| `HITACHI_AC1` | `R_LT0541_HTA_B` | `hitachi/hvac_hitachi_ac1_r_lt0541_hta_b` |
| `HAIER_AC_YRW02` |  | `haier/hvac_haier_yrw02` |
| `WHIRLPOOL_AC` | `DG11J13A` | `whirlpool/hvac_whirlpool_dg11j13a` |
| `WHIRLPOOL_AC` | `DG11J191` | `whirlpool/hvac_whirlpool_dg11j191` |
| `SAMSUNG_AC` |  | `samsung/hvac_samsung` |
| `ELECTRA_AC` |  | `electra/hvac_electra` |
| `PANASONIC_AC` | `LKE` | `panasonic/hvac_panasonic` (sends the same codes) |
| `PANASONIC_AC` | `NKE` | `panasonic/hvac_panasonic` (sends the same codes) |
| `PANASONIC_AC` | `DKE` | `panasonic/hvac_panasonic` (sends the same codes) |
| `PANASONIC_AC` | `JKE` | `panasonic/hvac_panasonic` (sends the same codes) |
| `PANASONIC_AC` | `CKP` | `panasonic/hvac_panasonic` (sends the same codes) |
| `PANASONIC_AC` | `RKR` | `panasonic/hvac_panasonic` (sends the same codes) |
| `LG2` |  | `lg/hvac_lg_ge6711ar2853m` (sends the same codes) |
| `DAIKIN2` |  | `daikin/hvac_daikin2` |
| `VESTEL_AC` |  | `vestel/hvac_vestel` |
| `TECO` |  | `teco/hvac_teco` |
| `TCL112AC` | `TAC09CHSD` | `tcl/hvac_tcl112ac_tac09chsd` |
| `TCL112AC` | `GZ055BE1` | `tcl/hvac_tcl112ac_tac09chsd` (sends the same codes) |
| `MITSUBISHI_HEAVY_88` |  | `mitsubishi_heavy/hvac_mitsubishi_heavy_zj` (sends the same codes) |
| `MITSUBISHI_HEAVY_152` |  | `mitsubishi_heavy/hvac_mitsubishi_heavy_152` |
| `DAIKIN216` |  | `daikin/hvac_daikin216` |
| `SHARP_AC` | `A907` | none yet |
| `SHARP_AC` | `A705` | none yet |
| `SHARP_AC` | `A903` | none yet |
| `GOODWEATHER` |  | `goodweather/hvac_goodweather` |
| `DAIKIN160` |  | `daikin/hvac_daikin_arc417` (sends the same codes) |
| `NEOCLIMA` |  | `neoclima/hvac_neoclima` |
| `DAIKIN176` |  | `daikin/hvac_daikin_brc` (sends the same codes) |
| `DAIKIN128` |  | `daikin/hvac_daikin128` |
| `AMCOR` |  | `amcor/hvac_amcor` |
| `DAIKIN152` |  | `daikin/hvac_daikin152` |
| `MITSUBISHI136` |  | `mitsubishi/hvac_mitsubishi136` |
| `MITSUBISHI112` |  | `mitsubishi/hvac_mitsubishi112` |
| `HITACHI_AC424` |  | `hitachi/hvac_hitachi_ac424_irremoteesp8266` |
| `DAIKIN64` |  | `daikin/hvac_daikin64` |
| `AIRWELL` |  | `airwell/hvac_airwell` |
| `DELONGHI_AC` |  | `delonghi/hvac_delonghi` (sends the same codes) |
| `CARRIER_AC64` |  | `carrier/hvac_carrier_ac64` |
| `HITACHI_AC344` |  | `hitachi/hvac_hitachi_ac344` |
| `CORONA_AC` |  | none yet |
| `SANYO_AC` |  | `sanyo/hvac_sanyo` |
| `VOLTAS` | `FULL` | `voltas/hvac_voltas_full` |
| `VOLTAS` | `122LZF` | `voltas/hvac_voltas_122lzf` |
| `TRANSCOLD` |  | `transcold/hvac_transcold` |
| `TECHNIBEL_AC` |  | `technibel/hvac_technibel` |
| `MIRAGE` | `KKG9AC1` | `mirage/hvac_mirage_kkg9ac1` |
| `MIRAGE` | `KKG29AC1` | none yet |
| `PANASONIC_AC32` |  | `panasonic/hvac_panasonic_ac32` |
| `ECOCLIM` |  | `ecoclim/hvac_ecoclim` |
| `TRUMA` |  | `truma/hvac_truma` |
| `HAIER_AC176` | `V9014557_A` | none yet |
| `HAIER_AC176` | `V9014557_B` | none yet |
| `TEKNOPOINT` |  | `tcl/hvac_tcl112ac_tac09chsd` (sends the same codes) |
| `KELON` |  | `hisense/hvac_hisense_kelon` |
| `TROTEC_3550` |  | `trotec/hvac_trotec_3550` |
| `SANYO_AC88` |  | `sanyo/hvac_sanyo_ac88` |
| `RHOSS` |  | `rhoss/hvac_rhoss` |
| `AIRTON` |  | none yet |
| `HITACHI_AC264` |  | `hitachi/hvac_hitachi_ac264` |
| `HITACHI_AC296` |  | none yet |
| `HAIER_AC160` |  | none yet |
| `BOSCH144` |  | `bosch/hvac_bosch144` |
| `YORK` |  | none yet |
| `EUROM` |  | `eurom/hvac_eurom` |

A protocol without a remote: `york`: the library cannot send it as an air conditioner (IRac has no York case); the others: ir2irlingo could not derive a remote that sends all their codes and stays small, e.g. where settings interact in more ways than a sample of codes shows. A remote recorded from the real remote control is welcome, see [Recording a remote](recording.md).

How the remotes were derived: [Air conditioners from IRremoteESP8266](remotes.md#air-conditioners-from-irremoteesp8266).
