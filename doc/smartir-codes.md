# SmartIR's code files in irlingo

Which irlingo remote sends the codes of each of [SmartIR](https://github.com/smartHomeHub/SmartIR)'s code files (MIT license), made by `tools/smartir2irlingo.py`; see [irlingo compared with SmartIR](smartir.md). Several files with the same codes share a remote; a file whose codes irlingo already had uses that remote.

## Air conditioners

| SmartIR | Manufacturer | Models | irlingo remote |
|---|---|---|---|
| 1000 | Toyotomi | AKIRA GAN/GAG-A128 VL | `electrolux/hvac_electrolux_yal` |
| 1001 | Toyotomi | AKIRA GAN/GAG-A135FW-M | `toyotomi/hvac_akira_gan_gag_a135fw_m_smartir1001` |
| 1002 | Toyotomi | IZURU TRN-XXXXX | `emmeti/hvac_emmeti` |
| 1020 | Panasonic | CS-CE7HKEW, CS-CE9HKEW, CS-CE12HKEW, CS-PC24MKF, CS-C24PKF | `panasonic/hvac_panasonic` |
| 1021 | Panasonic | CS-RE9GKE, CS-RE12GKE, CS-RE9PKR, CSCU-Z25TKR | `panasonic/hvac_panasonic` |
| 1022 | Panasonic | CS-Z25TK | `panasonic/hvac_panasonic` |
| 1023 | Panasonic | CS-HE9JKE, CS-HE12JKE, CS-HE9LKE | `panasonic/hvac_panasonic` |
| 1024 | Panasonic | CS-MRE7MKE | `panasonic/hvac_panasonic` |
| 1025 | Panasonic | CS-E18FKR | `panasonic/hvac_panasonic` |
| 1026 | Panasonic | CS-PC12QKT | `panasonic/hvac_panasonic` |
| 1027 | Panasonic | CS-SA9CKP, CS-E12CKP | `panasonic/hvac_cs_sa9ckp_smartir1027` |
| 1028 | Panasonic | CS-U9RKR, CS-U12RKR | `panasonic/hvac_panasonic` |
| 1029 | Panasonic | CS-LJ22~LJ90BA2(YA2) | `panasonic/hvac_panasonic` |
| 1030 | Panasonic | CS-E12JKDW | `panasonic/hvac_panasonic` |
| 1031 | Panasonic | SRK25ZMP-S, SRK35ZMP-S, SRK45ZMP-S | `panasonic/hvac_srk25zmp_s_srk35zmp_s_srk45zmp_s_smartir1031` |
| 1032 | Panasonic | CS-CU-HU18YKYF | `panasonic/hvac_panasonic` |
| 1033 | Panasonic | CS-UZ34VKE | `panasonic/hvac_panasonic` |
| 1034 | Panasonic | CS-MKS7NKU, CS-MKS9NKU, CS-MKS12NKU | `panasonic/hvac_cs_mks7nku_smartir1034` |
| 1035 | Panasonic | CW-HU70ZA (tested; remote ACXA75C20160), CW-HU90ZA, CW-HU120ZA, CW-HU180ZA, CW-HU70AA, CW-HU90AA, CW-HU120AA, CW-HU180AA, CW-HZ70AA, CW-HZ90AA, CW-HZ180AA | `panasonic/hvac_cw_hu70za_tested_remote_acxa75c20160_smartir1035` |
| 1040 | Ggeneral Electric | Unknown | `ge/hvac_unknown_smartir1040` |
| 1041 | Ggeneral Electric | AE1PH09IWF, AE0PH09IWO, AE1PH12IWF, AE0PH12IWO, AE4PH18IWF, AE4PH18IWF, AE5PH18IWO | `hyundai/hvac_hyundai` |
| 1042 | Ggeneral Electric | ASHA09LCC | `fujitsu/hvac_ar_ry4_smartir1294` |
| 1043 | General Electric | ASWX09LECA | `ge/hvac_aswx09leca_smartir1043` |
| 1044 | General Electric | AHD08LXW1 | `ge/hvac_ahd08lxw1_smartir1044` |
| 1060 | LG | R09AWN, R24AWN, E09EK | `lg/hvac_lg` |
| 1061 | LG | Unknown | `lg/hvac_unknown_smartir1061` |
| 1062 | LG | P12RK, A06AWV | `lg/hvac_lg` |
| 1063 | LG | P12EP1 | `lg/hvac_p12ep1_smartir1063` |
| 1064 | LG | Unknown | `lg/hvac_lg` |
| 1065 | LG | LG080EC, LG100EC, LG150EC, LG200EC | `lg/hvac_lg080ec_smartir1065` |
| 1066 | LG | LA090HYV, LA120HYV, LAN090HYV, LAN120HYV | `lg/hvac_p12ep1_smartir1063` |
| 1067 | LG | W12TCM | `lg/hvac_lg` |
| 1068 | LG | AKB74295303 | `friedrich/hvac_cp12g10b_smartir3200` |
| 1069 | LG | AKB74295304 | `lg/hvac_p12ep1_smartir1063` |
| 1070 | LG | PC09SQ NSJ | `lg/hvac_p12ep1_smartir1063` |
| 1080 | Hitachi | RAC-50HK1 | `hitachi/hvac_rac_50hk1_smartir1080` |
| 1081 | Hitachi | RAC-10EH1, RAC-18EH1, RAS-10EH1, RAS-10EH3, RAS-18EH1 | `hitachi/hvac_ras_25yha_smartir1082` |
| 1082 | Hitachi | RAS-25YHA, RAS-35YHA | `hitachi/hvac_ras_25yha_smartir1082` |
| 1083 | LG | RAS-32CNH2 | `lg/hvac_ras_32cnh2_smartir1083` |
| 1084 | Hitachi | RAS-DX18HDK, RAK-35RPC | `hitachi/hvac_ras_dx18hdk_smartir1084` |
| 1085 | Hitachi | RPA24B3BL | `hitachi/hvac_rpa24b3bl_smartir1085` |
| 1086 | Hitachi | RAC-28NK1, RAC-36NK1 | `hitachi/hvac_rac_28nk1_smartir1086` |
| 1087 | Hitachi | RAS-E25YHAB, RAS-E35YHAB, RAS-E50YHAB | `hitachi/hvac_ras_e25yhab_smartir1087` |
| 1088 | Hitachi | RAF-25REX, RAF-35REX, RAF-50REX | `hitachi/hvac_raf_25rex_smartir1088` |
| 1089 | Hitachi | RAK-35RXE | `hitachi/hvac_rak_35rxe_smartir1089` |
| 1090 | Hitachi | RAK-50RPE | `hitachi/hvac_rak_50rpe_smartir1090` |
| 1091 | Hitachi | HSPE2700FCINV, HSPE3200FCINV, HSPE5400FCINV, HSPE6400FCINV | `hitachi/hvac_hspe2700fcinv_smartir1091` |
| 1092 | Hitachi | RAS-E14HB | `hitachi/hvac_ras_e14hb_smartir1092` |
| 1093 | Hitachi | RMC324EAD | `hitachi/hvac_rmc324ead_smartir1093` |
| 1100 | Daikin | FTXS25CVMB, FTXS35CVMB, FTXS60BVMB, FVXS25BVMB | `daikin/hvac_arc433b51_smartir5120` |
| 1101 | Daikin | FTXS20LVMA, FTXS25LVMA, FTXS35LVMA, FTXS46LVMA, FTXS50LVMA, FTXS60LVMA, FTXS71LVMA, FTXS85LVMA, FTXS95LVMA, FVXS50FV1B, FTXL35J2V1B, FTXM25UVMA, FTXM35UVMA, FTXD25DVMA, FTXS35G2V1B, FTXM71UVMA, FTM09PV2S, FTXM35QVMA | `daikin/hvac_daikin` |
| 1102 | Daikin | FTV20AXV14 | `daikin/hvac_ftv20axv14_smartir1102` |
| 1103 | Daikin | Unknown | `daikin/hvac_unknown_smartir1103` |
| 1104 | Daikin | TF25DVM | `daikin/hvac_tf25dvm_smartir1104` |
| 1105 | Dalkin | FTX12NMVJU | `daikin/hvac_ftx12nmvju_smartir1105` |
| 1106 | Daikin | ATX20KV1B, ATX25KV1B, ATX35KV1B | `daikin/hvac_atx20kv1b_smartir1106` |
| 1107 | Daikin | FTX25JAV1NB | `daikin/hvac_daikin_arc417` |
| 1108 | Daikin | FTXG25EV1BS, FTXG35EV1BS, FTXG35EV1BW, FTXV25WVMA | `daikin/hvac_daikin` |
| 1109 | Daikin | BRC4C158 | `daikin/hvac_daikin_brc` |
| 1110 | Daikin | FTC15NV14, FTC20NV14, FTC25NV14, FTC35NV14 | `daikin/hvac_dtxf35tvma_smartir1117` |
| 1111 | Daikin | FTE09NV25 | `daikin/hvac_daikin_arc417` |
| 1112 | Daikin | ATKC09TV2S, FTKQ12TV2S | `daikin/hvac_atkc09tv2s_smartir1112` |
| 1113 | Daikin | FTXV35AV1B | `electrolux/hvac_electrolux_yal` |
| 1114 | Daikin | FTXM35UVMZ | `daikin/hvac_ftxm35uvmz_smartir1114` |
| 1115 | Daikin | ftxb-c | `daikin/hvac_ftxb_c_smartir1115` |
| 1116 | Daikin | FCQ100KAVEA | `daikin/hvac_daikin_brc` |
| 1117 | Daikin | DTXF35TVMA, FTX18UVJU, FTX24UVJU | `daikin/hvac_dtxf35tvma_smartir1117` |
| 1118 | Daikin | ARC452A21, FTXS09LVJU, FTXS12LVJU, FTXS15LVJU, FTXS18LVJU, FTXS24LVJU | `daikin/hvac_daikin` |
| 1119 | Daikin | FTXS60FVMA | `daikin/hvac_arc433b51_smartir5120` |
| 1120 | Mitsubishi Electric | MSZ-GL25VGD, MSZ-GL35VGD, MSZ-GL42VGD, MSZ-GL50VGD, MSZ-GL60VGD, MSZ-GL71VGD, MSZ-GL80VGD | `mitsubishi/hvac_msz_gl25vgd_smartir1120` |
| 1121 | Mitsubishi Electric | MSZ-GA25VA, MSZ-GA35VA | `mitsubishi/hvac_msz_ga25va_smartir1121` |
| 1122 | Mitsubishi | MSZ-AP50VGKD, MSZ-AP60VGKD | `mitsubishi/hvac_msz_ap50vgkd_smartir1122` |
| 1123 | Mitsubishi Electric | SRK25ZSX-SRC25ZSX | `mitsubishi/hvac_srk25zsx_src25zsx_smartir1123` |
| 1124 | Mitsubishi | MSZ-SF25VE3, MSZ-SF35VE3, MSZ-SF42VE3, MSZ-SF50VE3, MSZ-AP15VGD, MSZ-AP20VG, MSZ-AP20VGD, MSZ-AP25VGD, MSZ-AP60VGD2, MSZ-AP60VGKD2, MSZ-AP71VGD2, MSZ-AP71VGKD2, MSZ-AP80VGD2, MSZ-AP80VGKD2 | `mitsubishi/hvac_msz_sf25ve3_smartir1124` |
| 1125 | Mitsubishi Electric | MLZ-KP25VF, MLZ-KP35VF, MLZ-KP50VF | `mitsubishi/hvac_mlz_kp25vf_smartir1125` |
| 1126 | Mitsubishi Electric | MSX09-NV II, MSH-07RV, MSH-12RV, MS-24RV | `fedders/hvac_fsf12tc1w_smartir3700` |
| 1127 | Mitsubishi Electric | MSZ-HJ25VA | `mitsubishi/hvac_msz_hj25va_smartir1127` |
| 1128 | Mitsubishi Electric | MSZ-HJ25VA, MSZ-HJ35VA | `mitsubishi/hvac_msz_hj25va_smartir1128` |
| 1129 | Mitsubishi Electric | MSZ-GE22VA, MSZ-EF12NAW | `mitsubishi/hvac_msz_ge22va_smartir1129` |
| 1130 | Mitsubishi Electric | MS-SGD18VC | `mitsubishi/hvac_ms_sgd18vc_smartir1130` |
| 1131 | Mitsubishi Electric | PAR-FL32MA | `mitsubishi/hvac_par_fl32ma_smartir1131` |
| 1132 | Mitsubishi Electric | MSC-A12YV | `mitsubishi/hvac_msc_a12yv_smartir1132` |
| 1133 | Mitsubishi Electric Starmex | MSXY-FN10VE, MSXY-FN07VE, MSXY-FN13VE, MSXY-FN18VE | `mitsubishi/hvac_msxy_fn10ve_smartir1133` |
| 1134 | Mitsubishi Electric | MG-GN18VF, MS-GN18VF, MS-GN13VF | `mitsubishi/hvac_mg_gn18vf_smartir1134` |
| 1135 | Mitsubishi | MSZ-GE60VAD, MSZ-GE71VAD, MSZ-GE80VAD | `mitsubishi/hvac_msz_ge60vad_smartir1135` |
| 1136 | Mitsubishi Electric | MSXY-FP10VG, MSXY-FP13VG, MSXY-FP18VG | `mitsubishi/hvac_msxy_fp10vg_smartir1136` |
| 1137 | Mitsubishi Electric | MSZ-HR25VF, MSZ-HR35VF | `mitsubishi/hvac_msz_hr25vf_smartir1137` |
| 1138 | Mitsubishi Electric | Remote KM09D/166901 | `mitsubishi/hvac_remote_km09d_166901_smartir1138` |
| 1139 | Mitsubishi | MLZ-KP09NA2, MLZ-KP18NA2 | `mitsubishi/hvac_mlz_kp09na2_smartir1139` |
| 1140 | Actron | Unknown | `carrier/hvac_carrier_mca` |
| 1141 | Mitsubishi Electric | MSZ-AP25VDG2, MSZ-AP25VDKG2, MSZ-AP35VDG2, MSZ-AP35VDKG2, MSZ-AP42VDG2, MSZ-AP42VDKG2, MSZ-AP50VDG2, MSZ-AP50VDKG2 | `mitsubishi/hvac_msz_ap25vdg2_smartir1141` |
| 1142 | Mitsubishi Electric | MSY-GE13VA, MSY-GE15VA, MSY-GE15VE | `mitsubishi/hvac_msy_ge13va_smartir1142` |
| 1143 | Mitsubishi Electric | MSZ-FH Remote SG15C | `mitsubishi/hvac_msz_fh_remote_sg15c_smartir1143` |
| 1160 | Carrier | Unknown | `carrier/hvac_carrier_mca` |
| 1161 | Carrier | 40GKX-024RB | `carrier/hvac_40gkx_024rb_smartir1161` |
| 1162 | Carrier | 42TVGS024-703 | `toshiba/hvac_toshiba_daiseikai` |
| 1163 | Carrier | 40MAQB12B--3, 40MAQB18B--3 | `blueridge/hvac_rg57a4_smartir2220` |
| 1164 | Carrier | 42LUVH025N-1 | `carrier/hvac_carrier_mca` |
| 1165 | Carrier | 42P250HX, 53P250HX | `carrier/hvac_42p250hx_smartir1165` |
| 1166 | Carrier | CS-A121N | `carrier/hvac_cs_a121n_smartir1166` |
| 1180 | Gree | GWH12-KF-K3DNA5G-I | `electrolux/hvac_electrolux_yal` |
| 1181 | Gree | Unknown | `electrolux/hvac_electrolux_yal` |
| 1182 | Gree | GMV-R45G/NaB-K | `hyundai/hvac_hyundai` |
| 1183 | Gree | Gree Smart inverter models. WiFi off. Health on. Swing modes: [swing]_[led] | `emmeti/hvac_emmeti` |
| 1184 | Gree | GWH09KF, GC-EAF09HR | `electrolux/hvac_electrolux_yal` |
| 1185 | Gree | KFR-50LW, YAP1F2 | `electrolux/hvac_electrolux_yal` |
| 1186 | Gree | GWH18ACD-D3DNA 1M | `emmeti/hvac_emmeti` |
| 1187 | Gree | Unknown model | `emmeti/hvac_emmeti` |
| 1188 | Gree | VIR18HP230V1AH | `gree/hvac_vir18hp230v1ah_smartir1188` |
| 1189 | Gree | Gree YAY1F1 Remote | `gree/hvac_gree_yay1f1_remote_smartir1189` |
| 1190 | Gree | Y812A, KFR-25G, NaJ31-K | `gree/hvac_y812a_smartir1190` |
| 1191 | Gree | GMV5 GMV-ND45T/A-T | `gree/hvac_gree_yx1ff` |
| 1200 | Tosot | T09H-SJ | `tosot/hvac_t09h_sj_smartir1200` |
| 1220 | Sungold | Unknown | `blueridge/hvac_rg57a4_smartir2220` |
| 1240 | Consul | Unknown | `consul/hvac_unknown_smartir1240` |
| 1241 | Consul | CBV12CBBNA, CBY12DBBNA | `consul/hvac_cbv12cbbna_smartir1241` |
| 1260 | Toshiba | RAS-13NKV-E / RAS-13NAV-E, RAS-13NKV-A / RAS-13NAV-A, RAS-16NKV-E / RAS-16NAV-E, RAS-16NKV-A / RAS-16NAV-A, RAS-M10SKV-E | `toshiba/hvac_toshiba_daiseikai` |
| 1261 | Toshiba | WH-TA05NE, WH-TA11EJ | `toshiba/hvac_toshiba_daiseikai` |
| 1262 | Toshiba | RAC-PD0812CRRU, RAC-PD1013CWRU, RAC-PD1213CWRU, RAC-PD1414CWRU | `blueridge/hvac_rg57a4_smartir2220` |
| 1263 | Toshiba | RAS-B07J2KVSG-E, RAS-B07J2KVG-E, RAS-B10J2KVSG-E, RAS-B13J2KVSG-E, RAS-B10SKVP-E | `toshiba/hvac_toshiba_esphome` |
| 1264 | Toshiba | RAS-13SKVR-A | `toshiba/hvac_toshiba_daiseikai` |
| 1265 | Toshiba | RAS-25SKVP2-ND, RAS-35SKVP2-ND | `toshiba/hvac_ras_25skvp2_nd_smartir1265` |
| 1280 | Fujitsu | AR-RBE1E | `ge/hvac_aswx09leca_smartir1043` |
| 1281 | Fujitsu | Unknown | `fujitsu/hvac_unknown_smartir1281` |
| 1282 | Fujitsu | AR-JW11 | none: not an infrared code (Broadlink type 0x24, e.g. a radio remote's) |
| 1283 | Fujitsu | AR-AB5 | `fujitsu/hvac_ar_ab5_smartir1283` |
| 1284 | Fujitsu | AR-REG1U | `fujitsu/hvac_ar_reg1u_smartir1284` |
| 1285 | Fujitsu | AR-RCE1E, AR-REG1U with AGU9RLF, AR-PZ2 | `fujitsu/hvac_ar_ry4_smartir1294` |
| 1286 | Fujitsu | AR-JE5 | `fujitsu/hvac_ar_je4_smartir1299` |
| 1287 | Fujitsu | ASYG-LMCE, AR-REB1E, AR-REM7E, AR-REW3E, AR-REW2E | `fujitsu/hvac_ar_ry4_smartir1294` |
| 1288 | Fujitsu | AR-AB8 | `fujitsu/hvac_ar_ab8_smartir1288` |
| 1289 | Fujitsu | AR-REW1E | `fujitsu/hvac_ar_rew1e_smartir1289` |
| 1290 | Fujitsu | AR-RFL7J | `fujitsu/hvac_ar_rfl7j_smartir1290` |
| 1291 | Fujitsu | AR-REF1E | `fujitsu/hvac_ar_ref1e_smartir1291` |
| 1292 | Fujitsu | ASYG18LF, AR-RY12 | `fujitsu/hvac_asyg18lf_smartir1292` |
| 1293 | Fujitsu | ASYG07LM, ASYG09LM, AR-REB1E | `fujitsu/hvac_asyg07lm_smartir1293` |
| 1294 | Fujitsu | AR-RY4 | `fujitsu/hvac_ar_ry4_smartir1294` |
| 1295 | Fujitsu | AR-REG1U, ASMG18CMCA | `fujitsu/hvac_fujitsu_awyz` |
| 1296 | Fujitsu | AR-RY4 | `fujitsu/hvac_ar_ry4_smartir1296` |
| 1297 | Fujitsu | AR-RY13 | `ge/hvac_aswx09leca_smartir1043` |
| 1298 | Fujitsu | ASTG18LVCB | `ge/hvac_aswx09leca_smartir1043` |
| 1299 | Fujitsu | AR-JE4 | `fujitsu/hvac_ar_je4_smartir1299` |
| 1300 | Sharp | AY-B22DM | `sharp/hvac_ay_b22dm_smartir1300` |
| 1301 | Sharp | AY-X13BE | `sharp/hvac_ay_x13be_smartir1301` |
| 1302 | Sharp | AY-XP30EJ | `sharp/hvac_ay_xp30ej_smartir1302` |
| 1320 | Haier | HSU12Xc7-W, 2XC7-G | `haier/hvac_hsu12xc7_w_smartir1320` |
| 1321 | Haier | Top-Tech 14 | `haier/hvac_top_tech_14_smartir1321` |
| 1322 | Haier | HSU-09HPL03/R03 | `haier/hvac_hsu_09hpl03_r03_smartir1322` |
| 1340 | Tadiran | Unknown | `tadiran/hvac_tac_297_smartir1345` |
| 1341 | Tadiran | TAC490 | `tadiran/hvac_tac490_smartir1341` |
| 1342 | Tadiran | Tadiran-10i/15i/inv220a | `emmeti/hvac_emmeti` |
| 1343 | Tadiran | Alpha Series | `emmeti/hvac_emmeti` |
| 1344 | Tadiran | Remote Control YB1FA, Tadiran Inverter | `gree/hvac_gree_yx1ff` |
| 1345 | Tadiran | TAC 297 | `tadiran/hvac_tac_297_smartir1345` |
| 1346 | Tadiran | TAC 297H V3.2 | `tadiran/hvac_tac_297h_v3_2_smartir1346` |
| 1347 | Tadiran | WK-CU-0903 (Remote), Tadiran Spirit | `tadiran/hvac_tac_297h_v3_2_smartir1346` |
| 1360 | Springer | Split Hi Wall Maxiflex | none: not an infrared code (Broadlink type 0x3c, e.g. a radio remote's) |
| 1380 | Midea | Unknown | `carrier/hvac_carrier_mca` |
| 1381 | Midea | Unknown | `carrier/hvac_carrier_mca` |
| 1382 | Midea | MSY-12HRDN1 | `carrier/hvac_carrier_mca` |
| 1383 | Midea | KFR-35G | `carrier/hvac_carrier_mca` |
| 1384 | Midea | MSMACU-18HRFN1-QRD0GW | `carrier/hvac_carrier_mca` |
| 1385 | Midea | R11HG/E | `carrier/hvac_carrier_mca` |
| 1386 | Midea | KFR-32GW | `carrier/hvac_carrier_mca` |
| 1387 | Midea | RG70E/BGEF (Remote) | `carrier/hvac_carrier_mca` |
| 1388 | Midea | 42MAQA09S5 | `carrier/hvac_carrier_mca` |
| 1389 | Midea | MAP05R1WWT | `carrier/hvac_carrier_mca` |
| 1390 | Midea | RG52C1/BGE (Remote) | `carrier/hvac_carrier_mca` |
| 1391 | Midea | RG58E3/BGEF | `carrier/hvac_carrier_mca` |
| 1392 | Midea | MPD-12CRN7 | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 1393 | Midea | MPPHB-09CRN7-QB6-N | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 1394 | Midea | RG70C/BGEF (Remote) | `carrier/hvac_carrier_mca` |
| 1395 | Midea | RG10B(D1)/BGEFU1 (Remote) | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 1396 | Midea | MI2-56GDN1 | `carrier/hvac_carrier_mca` |
| 1397 | Midea | RG51G5/CEU1 | `blueridge/hvac_rg57a4_smartir2220` |
| 1400 | Samsung | Unknown | `samsung/hvac_ar18hsfsawkneu_ver_01_smartir1408` |
| 1401 | Samsung | AR\*\*HSF/JFS\*\* | none: a Broadlink code too short to be one |
| 1402 | Samsung | AR\*\*TSHGAWK | `gree/hvac_gree_yx1ff` |
| 1403 | Samsung | AR\*\*TXHZ\*\*\* | `samsung/hvac_ar18hsfsawkneu_ver_01_smartir1408` |
| 1404 | Samsung | AR\*\*TSHZ\*\*\*\* | `samsung/hvac_ar_tshz_smartir1404` |
| 1405 | Samsung | AR\*\*TSHQBURN | `carrier/hvac_carrier_mca` |
| 1406 | Samsung | AQV12PWD | none: codes of Xiaomi (Raw) cannot be decoded |
| 1407 | Samsung | AR\*\*NXWS\*\*\* | `samsung/hvac_ar_nxws_smartir1407` |
| 1408 | Samsung | AR18HSFSAWKNEU Ver.01 | `samsung/hvac_ar18hsfsawkneu_ver_01_smartir1408` |
| 1409 | Samsung | AR12NXFPEWQN | `samsung/hvac_ar12nxfpewqn_smartir1409` |
| 1410 | Samsung | RG10A/BGEF (Remote) | `samsung/hvac_rg10a_bgef_remote_smartir1410` |
| 1411 | Samsung | ARxxKSF | `samsung/hvac_ar_tshz_smartir1404` |
| 1420 | Sintech | KFR-34GW | `sintech/hvac_kfr_34gw_smartir1420` |
| 1440 | Akai | Unknown | `akai/hvac_unknown_smartir1440` |
| 1441 | Akai | TEM-26CHSAAK5, TEM-70CHSAAK5, TEM-26CHSAKA5, TEM-35CHSAKA, TEM-50CHSAKA, TEM-35CHSABH, TEM-35CHSF | `mitsubishi/hvac_mitsubishi_msc` |
| 1460 | Alliance | Unknown | `carrier/hvac_carrier_mca` |
| 1480 | Junkers | Excellence | `junkers/hvac_excellence_smartir1481` |
| 1481 | Junkers | Excellence | `junkers/hvac_excellence_smartir1481` |
| 1500 | Sanyo | Unknown | `sanyo/hvac_unknown_smartir1500` |
| 1501 | Sanyo | SAP-KR124EHEA | `sanyo/hvac_sap_kr124ehea_smartir1501` |
| 1520 | Hisense | Unknown | `fujitsu/hvac_fujitsu_awyz` |
| 1521 | Hisense | Unknown | `hisense/hvac_unknown_smartir1521` |
| 1522 | Hisense | DGR11R2, DG11L1-12 | `hisense/hvac_dgr11r2_smartir1522` |
| 1523 | Hisense | RCH-RZY1-0 | `hisense/hvac_rch_rzy1_0_smartir1523` |
| 1524 | Hisense | DG11J1-99 | `hisense/hvac_dg11j1_99_smartir1524` |
| 1540 | Whirlpool | SPIS412L | `whirlpool/hvac_spis412l_smartir1540` |
| 1541 | Whirlpool | ABM859/G | `whirlpool/hvac_abm859_g_smartir1541` |
| 1542 | Whirlpool | SPIS412L | `whirlpool/hvac_spis412l_smartir1542` |
| 1560 | Tadiran | WIND 3P | `tadiran/hvac_tac_297_smartir1345` |
| 1580 | Chigo | Unknown | `chigo/hvac_unknown_smartir1580` |
| 1581 | Chigo | ZH/TY-01 | `chigo/hvac_zh_ty_01_smartir1581` |
| 1582 | Chigo | ZH/TT-14 | `chigo/hvac_zh_tt_14_smartir1582` |
| 1600 | Beko | BEVCA 120 | `beko/hvac_bevca_120_smartir1600` |
| 1601 | Beko | BPAK 120 | `beko/hvac_bpak_120_smartir1601` |
| 1602 | Beko | BXK 120 | `beko/hvac_bxk_120_smartir1602` |
| 1603 | Beko | BXEU 090 | `beko/hvac_bxeu_090_smartir1603` |
| 1604 | Beko | BPEU 120 | `carrier/hvac_carrier_mca` |
| 1620 | Tornado | Super - Inverter A, i, Inverter, Inverter A, Super Design, Super Plasma, Gold i, Multi ON-OFF, Multi Inverter, Super Gold i, Plasma Gold | `carrier/hvac_carrier_mca` |
| 1621 | Tornado | Super Legend 40 | `tornado/hvac_super_legend_40_smartir1621` |
| 1622 | Tornado | Master-22 X | `tornado/hvac_master_22_x_smartir1622` |
| 1623 | Tornado | Inverter VRF | `tornado/hvac_inverter_vrf_smartir1623` |
| 1624 | Tornado | Super Legend 40 | `tornado/hvac_super_legend_40_smartir1621` |
| 1625 | Tornado | Inverter VRF BOX | `tornado/hvac_inverter_vrf_box_smartir1625` |
| 1626 | Tornado | MASTER-35 X 1PH | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1627 | Tornado | MASTER-12A PLUS | `tornado/hvac_master_12a_plus_smartir1627` |
| 1640 | FUJIKO | Unknown | `haier/hvac_hsu12xc7_w_smartir1320` |
| 1660 | ROYAL | 08HPN1T1 | `carrier/hvac_carrier_mca` |
| 1661 | ROYAL | RC-G25HN | `hyundai/hvac_hy6inv_smartir2661` |
| 1680 | Mitsubishi Heavy | SRK25ZJ-S1, SRK13CRV-S1 | `mitsubishi_heavy/hvac_srk25zj_s1_smartir1680` |
| 1681 | Mitsubishi Heavy | SRK71ZK-S | `mitsubishi_heavy/hvac_srk71zk_s_smartir1681` |
| 1682 | Mitsubishi Heavy | SRKM25H, SRK40HBE, RKS502A502, RKS502A503 | `mitsubishi_heavy/hvac_srkm25h_smartir1682` |
| 1683 | Mitsubishi Heavy | DXK12ZMA-S | `mitsubishi_heavy/hvac_dxk12zma_s_smartir1683` |
| 1684 | Mitsubishi Heavy Industries | DXK24ZRA | `mitsubishi_heavy/hvac_dxk24zra_smartir1684` |
| 1685 | Mitsubishi Heavy | SRK50ZS-S, SRK-2824T | `mitsubishi_heavy/hvac_srk50zs_s_smartir1685` |
| 1686 | Mitsubishi Heavy | SRK20ZSA-W, SRK25ZSA-W, SRK35ZSA-W, SRK50ZSA-W | `mitsubishi_heavy/hvac_srk20zsa_w_smartir1686` |
| 1687 | Mitsubishi Heavy | SRK35ZJX-S, SRK20ZJX-S | `mitsubishi_heavy/hvac_srk35zjx_s_smartir1687` |
| 1688 | Mitsubishi Heavy | SRK25ZSP-W, SRK35ZSP-W, SRK45ZSP-W | `mitsubishi_heavy/hvac_srk25zsp_w_smartir1688` |
| 1689 | Mitsubishi Heavy | DXK12ZSA-W | `mitsubishi_heavy/hvac_dxk12zsa_w_smartir1689` |
| 1690 | Mitsubishi Heavy | FDUM VF2 | `mitsubishi_heavy/hvac_fdum_vf2_smartir1690` |
| 1691 | Mitsubishi Heavy | SRK71ZRA-W | `mitsubishi_heavy/hvac_srk71zra_w_smartir1691` |
| 1692 | Mitsubishi Heavy | DXK12Z3-S, DXK09Z5-S, DXK15Z5-S | `mitsubishi_heavy/hvac_dxk12z3_s_smartir1692` |
| 1693 | Mitsubishi Heavy | SRK71ZEA-S1 | `mitsubishi_heavy/hvac_srk71zea_s1_smartir1693` |
| 1700 | Electrolux | EACS/I-HAT/N3 | `carrier/hvac_carrier_mca` |
| 1701 | Electrolux | EACS-HA | `emmeti/hvac_emmeti` |
| 1702 | Electrolux | QI/QE09F, QI/QE09R, QI/QE12F, QI/QE12R, QI/QE18F, QI/QE18R, QI/QE22F, QI/QE22R, XI/XE09F, XI/XE09R, XI/XE12F, XI/XE12R, XI/XE18F, XI/XE18R, XI/XE22F, XI/XE22R | none: not an infrared code (Broadlink type 0x40, e.g. a radio remote's) |
| 1703 | Electrolux | EXP26U758CW | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1704 | Electrolux | EPI12LEIWI | `carrier/hvac_carrier_mca` |
| 1705 | Electrolux | EACM-10 HR/N3 | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1706 | Electrolux | EXP34U338HW | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1720 | Erisson | EC-S07T2 | `mitsubishi/hvac_mitsubishi_msc` |
| 1740 | Kelvinator | KSV25HRG | `carrier/hvac_carrier_mca` |
| 1741 | Kelvinator | KSV26CRC, KSV26HRC, KSV35CRC, KSV35HRC, KSV53HRC, KSV62HRC, KSV70CRC, KCV70HRC, KSV80HRC | `kelvinator/hvac_ksv26crc_smartir1741` |
| 1760 | Daitsu | DS12U-RV | `carrier/hvac_carrier_mca` |
| 1761 | Daitsu | DS-9KIDT | `daitsu/hvac_ds_9kidt_smartir1761` |
| 1762 | Daitsu | ASD9KI-DT | `daitsu/hvac_asd9ki_dt_smartir1762` |
| 1763 | Daitsu | DOS12KIDB | `emmeti/hvac_emmeti` |
| 1764 | Daitsu | DS-12KIDC(WD) | `emmeti/hvac_emmeti` |
| 1780 | Trotec | YX1F6 | `trotec/hvac_yx1f6_smartir1780` |
| 1781 | Trotec | YX1F | `gree/hvac_gree_yx1ff` |
| 1782 | Trotec | RG57H3(B)/BGCEF-M, PAC 2100 X, PAC 2600 X | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 1800 | Ballu | YKR-K/002E | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1801 | Ballu | BSD/in-09HN1_20Y | `carrier/hvac_carrier_mca` |
| 1820 | Riello | WSI XN, RAR-3U4 | `riello/hvac_wsi_xn_smartir1820` |
| 1840 | Hualing | KFR-45GW/JNV, KFR-45G/JNV | `hualing/hvac_kfr_45gw_jnv_smartir1840` |
| 1860 | Simbio | Unknown | `galanz/hvac_gz_1002b_e3_smartir2520` |
| 1880 | Saunier Duval | 1 | `noblex/hvac_noblex` |
| 1881 | Hermann Saunier Duval | Genia Fan | `carrier/hvac_carrier_mca` |
| 1900 | TCL | TAC-12CHSD/XA21I | `tcl/hvac_tac_12chsd_xa21i_smartir1900` |
| 1901 | TCL | TAC-12CHSD/XA71IN | `tcl/hvac_tac_12chsd_xa71in_smartir1901` |
| 1920 | Aokesi | Unknown | `aokesi/hvac_unknown_smartir1920` |
| 1940 | Electra | Unknown | `electra/hvac_unknown_smartir1940` |
| 1941 | Electra | Unknown | `carrier/hvac_carrier_mca` |
| 1942 | Electra | Electra Classic | none: not an infrared code (Broadlink type 0x80, e.g. a radio remote's) |
| 1943 | Electra | Unknown | `carrier/hvac_carrier_mca` |
| 1944 | Electra | Electra Platinum Plus Inverter | `carrier/hvac_carrier_mca` |
| 1945 | Electra | Electra | `electra/hvac_unknown_smartir1940` |
| 1946 | Electra | RC-3 | `electra/hvac_unknown_smartir1940` |
| 1947 | Electra | Electra | `electra/hvac_electra_smartir1947` |
| 1948 | Electra | Classic 10 | `electra/hvac_classic_10_smartir1948` |
| 1960 | AUX | Unknown | `aokesi/hvac_unknown_smartir1920` |
| 1961 | AUX | AUX FREEDOM AUX-09FH | `aux/hvac_aux_freedom_aux_09fh_smartir1961` |
| 1962 | AUX | iClima ICI-09A | `aux/hvac_iclima_ici_09a_smartir1962` |
| 1963 | AUX | Kendal Split Inverter | `aux/hvac_aux_freedom_aux_09fh_smartir1961` |
| 1964 | AUX | HMASW-H09A4 | `korel/hvac_ksal2_09dceh_smartir2580` |
| 1980 | Fuji | Unknown | `fujitsu/hvac_ar_je4_smartir1299` |
| 2000 | Aeronik | ASO-12IL, ASI-12IL | `emmeti/hvac_emmeti` |
| 2020 | Ariston | A-IFWHxx-IGX | `carrier/hvac_carrier_mca` |
| 2040 | Pioneer | WYS018GMFI17RL, WYS009GMFI17RL, CB018GMFILCFHD, CB012GMFILCFHD | `blueridge/hvac_rg57a4_smartir2220` |
| 2041 | Pioneer | WT018GLFI19HLD | `pioneer/hvac_wt018glfi19hld_smartir2041` |
| 2060 | Dimplex | GDPAC12RC | `mitsubishi/hvac_msc_a12wv_smartir5140` |
| 2080 | Sendo | SND-18/IK | `korel/hvac_ksal2_09dceh_smartir2580` |
| 2100 | Mirage | Magnum Inverter 19 | `carrier/hvac_carrier_mca` |
| 2120 | Technibel | MPAF13A0R5IAA | `technibel/hvac_mpaf13a0r5iaa_smartir2120` |
| 2140 | Unionaire | Artify | `unionaire/hvac_artify_smartir2140` |
| 2160 | Lennox | 2018, 2019 | none: not an infrared code (Broadlink type 0x24, e.g. a radio remote's) |
| 2161 | Lennox | LNMTE026V2 | `carrier/hvac_carrier_mca` |
| 2162 | Lennox | LNINVE052, LNINVC052 | `gree/hvac_gree_yx1ff` |
| 2180 | Hokkaido | LA09-DUAL H1 | `hokkaido/hvac_la09_dual_h1_smartir2180` |
| 2200 | IGC | RAK-12NH, RAK-18NH | `igc/hvac_rak_12nh_smartir2200` |
| 2220 | Blueridge | RG57A4, BGEFU1 | `blueridge/hvac_rg57a4_smartir2220` |
| 2240 | DeLonghi | PAC N82ECO, PAC AN111 | `delonghi/hvac_pac_n82eco_smartir2240` |
| 2241 | DeLonghi | PAC EM77 | `delonghi/hvac_pac_em77_smartir2241` |
| 2242 | DeLonghi | PAC AN140HPEW | `delonghi/hvac_pac_an140hpew_smartir2242` |
| 2243 | DeLonghi | DL3000 | `mitsubishi/hvac_msc_a12wv_smartir5140` |
| 2244 | DeLonghi | PAC AN112 | `delonghi/hvac_pac_an140hpew_smartir2242` |
| 2260 | Profio | Unknown | `profio/hvac_unknown_smartir2260` |
| 2280 | Hantech | A018-12KR2 | `hantech/hvac_a016_09kr2_a_smartir2281` |
| 2281 | Hantech | A016-09KR2/A | `hantech/hvac_a016_09kr2_a_smartir2281` |
| 2300 | Zanussi | ZH/TT-02 | `chigo/hvac_zh_ty_01_smartir1581` |
| 2301 | Zanussi | ZACS/I-07 HPF/A17/N1 | `gree/hvac_gree_yx1ff` |
| 2320 | Whynter | ARC-08WB, ARC-10WB, ARC-126MD, ARC-126MDB, ARC-148MS | `carrier/hvac_carrier_mca` |
| 2321 | Whynter | ARC-12S, ARC-12SD, ARC-122DS, ARC-141BG, ARC-143MX, ARC-101CW | `whynter/hvac_whynter` |
| 2322 | Whynter | ARC-14S | `whynter/hvac_arc_14s_smartir2322` |
| 2340 | Vortex | VOR-12C3/407 | `vortex/hvac_vor_12c3_407_smartir2340` |
| 2360 | Flouu | Unknown | `gree/hvac_gree_yaa1fb8` |
| 2380 | BAXI | Unknow, Vortex (YKR-H/009E remote) | none: not an infrared code (Broadlink type 0x80, e.g. a radio remote's) |
| 2400 | Yamatsu | YAM-12KDA, AUS-07C53R013L24 | `yamatsu/hvac_yam_12kda_smartir2400` |
| 2420 | VS | Unknown | `vs/hvac_unknown_smartir2420` |
| 2440 | Vaillant | ClimaVair VAI 8-025 | `emmeti/hvac_emmeti` |
| 2460 | FanWorld | FW6-3000 | `aux/hvac_aux_freedom_aux_09fh_smartir1961` |
| 2480 | Rotenso | Ukura, Maze (remote) | `carrier/hvac_carrier_mca` |
| 2500 | Endesa | DGR11 | `hisense/hvac_dgr11r2_smartir1522` |
| 2520 | Galanz | GZ-1002B-E3 | `galanz/hvac_gz_1002b_e3_smartir2520` |
| 2540 | Audinac | SP3500 | `audinac/hvac_sp3500_smartir2540` |
| 2560 | Mistral | MPAC15CY28 | `mistral/hvac_mpac15cy28_smartir2560` |
| 2580 | KOREL | KSAL2-09DCEH | `korel/hvac_ksal2_09dceh_smartir2580` |
| 2600 | Equation | RCH-143 | `equation/hvac_rch_143_smartir2600` |
| 2620 | Komeco | Unknown | `carrier/hvac_carrier_mca` |
| 2640 | Fisher | FPR-91DE4-R, FPR-121DE4-R, FPR-141DE4-R | `fisher/hvac_fpr_91de4_r_smartir2640` |
| 2641 | Fisher | FSOAI-SU-90AE2 | `carrier/hvac_carrier_mca` |
| 2642 | Fisher | FSACME-XF18CIBN | `fisher/hvac_fsacme_xf18cibn_smartir2642` |
| 2660 | Hyundai | HSE09PH5V | `hyundai/hvac_hse09ph5v_smartir2660` |
| 2661 | Hyundai | HY6INV | `hyundai/hvac_hy6inv_smartir2661` |
| 2662 | Hyndai | H-ARI22-09H | `korel/hvac_ksal2_09dceh_smartir2580` |
| 2663 | Hyundai | HR12XP5AS | `hyundai/hvac_hr12xp5as_smartir2663` |
| 2664 | Hyundai | HTAC XA71-I | `daitsu/hvac_ds_9kidt_smartir1761` |
| 2680 | Apton | AFC-100T | `carrier/hvac_carrier_mca` |
| 2700 | Kolin | RC-M7B1 (remote), KSA-D201, KSA-D252, KSA-D562, KSA-D912, KSA-D202, KSA-D322, KSA-D632, KSA-20D, KSA-D362, KSA-D682, KSA-25D, KSA-D452, KSA-D782 | `kolin/hvac_rc_m7b1_remote_smartir2700` |
| 2720 | AEG | AXP35U538CW | `korel/hvac_ksal2_09dceh_smartir2580` |
| 2740 | Bosch | 5000i | `samsung/hvac_rg10a_bgef_remote_smartir1410` |
| 2760 | Tristar | AC-5400 | `tristar/hvac_ac_5400_smartir2760` |
| 2780 | Xiaomi | KFR-35G/F3C1 | `xiaomi/hvac_kfr_35g_f3c1_smartir2780` |
| 2800 | ELGIN | HVQI18B2IA | `korel/hvac_ksal2_09dceh_smartir2580` |
| 2801 | ELGIN | HVQI12B2FB | `carrier/hvac_carrier_mca` |
| 2820 | Pearl | EXGC24FCBC1 | `pearl/hvac_exgc24fcbc1_smartir2820` |
| 2840 | HTW | HTWS035IX21D2-R32-I | `carrier/hvac_carrier_mca` |
| 2860 | Senville | SENA/12HF/IZ | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 2861 | Senville (F-native, RG66A2/BGEFU1) | SENA/09HF/I, SENA/12HF/I, SENA/18HF/I, SENA/24HF/I | `senville/hvac_sena_09hf_i_smartir2861` |
| 2880 | Bora | 18SRA-HE | `bora/hvac_18sra_he_smartir2880` |
| 2900 | Goodman | MSH123E21AXAA, MST183E20ACAA, RG57E1/BGEU1 (remote) | `midea/hvac_rg10b_d1_bgefu1_remote_smartir1395` |
| 2920 | Best | BSTS18CNE2 | `daitsu/hvac_ds_9kidt_smartir1761` |
| 2940 | SAGA | SAGA-A-22(CH) | `saga/hvac_saga_a_22_ch_smartir2940` |
| 2960 | EcoAir | Split Type Wall Air Conditioner | `blueridge/hvac_rg57a4_smartir2220` |
| 2980 | Agratto | ECST12FR4-02, ECST19QFIR4-02 | `agratto/hvac_ecst12fr4_02_smartir2980` |
| 3000 | Philco | Philco AC | `philco/hvac_philco_ac_smartir3000` |
| 3020 | Klasse | DOZ-S06JT | `klasse/hvac_doz_s06jt_smartir3020` |
| 3040 | Viessmann | Vitoclima 300-S | `emmeti/hvac_emmeti` |
| 3060 | HappyTree | TAC-12CHSD/XA81 | `happytree/hvac_tac_12chsd_xa81_smartir3060` |
| 3080 | Voltas | VOLTAS INV/AC 1.5T 183V MZJ3 3S | `voltas/hvac_voltas_inv_ac_1_5t_183v_mzj3_3s_smartir3080` |
| 3100 | Cecotec | EnergySilence 12000 AirClima (05290) | `cecotec/hvac_energysilence_12000_airclima_05290_smartir3100` |
| 3120 | Cooper & Hunter | CH-S07XN7T, CH-S09XN7T, CH-S12XN7T, CH-S18XN7T, CH-S24XN7T, CH-S30XN7T, YAP1F | `emmeti/hvac_emmeti` |
| 3140 | Argo | Ulisse13 | `argo/hvac_ulisse13_smartir3140` |
| 3160 | AquaThermal | LM AURI-12 | `aquathermal/hvac_lm_auri_12_smartir3160` |
| 3180 | Devanti | WAC-05C-WH | `daitsu/hvac_ds_9kidt_smartir1761` |
| 3200 | Friedrich | CP12G10B | `friedrich/hvac_cp12g10b_smartir3200` |
| 3220 | Mundoclima | MUPR-09-H9A, MUPR-12-H9A, MUPR-18-H9A, MUPR-24-H9A, MUPR-09-H5A, MUPR-12-H5A, MUPR-18-H5A, MUPR-24-H5A | `mundoclima/hvac_mupr_09_h9a_smartir3220` |
| 3240 | Casper | SC-09FS32 | `casper/hvac_sc_09fs32_smartir3240` |
| 3241 | Casper | GC-09IS35 | `casper/hvac_gc_09is35_smartir3241` |
| 3280 | Sigma | SGS32H13NE | `emmeti/hvac_emmeti` |
| 3300 | PARKAIR | DI-A | `parkair/hvac_di_a_smartir3300` |
| 3320 | Chunlan | KFR-25GW/VW (CH-9) | `chunlan/hvac_kfr_25gw_vw_ch_9_smartir3320` |
| 3340 | Wide | WDS12ECO | `wide/hvac_wds12eco_smartir3340` |
| 3360 | Kaden | KS09, KS12, KS18, KS24, KS28 | `carrier/hvac_carrier_mca` |
| 3380 | Zephir | DualSplit | `korel/hvac_ksal2_09dceh_smartir2580` |
| 3400 | Silvercrest | SMK 7000 B2 | `silvercrest/hvac_smk_7000_b2_smartir3400` |
| 3420 | FlinQ | FQC8151 | `flinq/hvac_fqc8151_smartir3420` |
| 3440 | Winia | WRW07CSW, WRW11CSW | `winia/hvac_wrw07csw_smartir3440` |
| 3460 | Danby | Unknown model | `blueridge/hvac_rg57a4_smartir2220` |
| 3480 | Hommer | AKIRA GAN/GAG-A128 VL | `electrolux/hvac_electrolux_yal` |
| 3500 | Rinnai | Enduro 13, Dynamo 15, Avenger 25 | none: a code of 1292 marks and spaces, more than irlingo sends (1024) |
| 3520 | Elco | Classic | `elco/hvac_classic_smartir3520` |
| 3540 | Mystery | MTH12CT-W3D2 | `mystery/hvac_mth12ct_w3d2_smartir3540` |
| 3560 | Trane | MAMHWUN18A1N0AA | `cecotec/hvac_energysilence_12000_airclima_05290_smartir3100` |
| 3580 | Eurotools | KF-25 GW/XC, KF-25GW/XC, Eurotool KF-25 GW/XC, Eurotools KF-25 GW/XC | `eurotools/hvac_kf_25_gw_xc_smartir3580` |
| 3600 | Riello | AARIA START | `riello/hvac_aaria_start_smartir3600` |
| 3620 | ECA | ECA | `eca/hvac_eca_smartir3620` |
| 3640 | Olimpia Splendid | Unico (LCD remote, 11-byte IR protocol) | `olimpia/hvac_unico_lcd_remote_11_byte_ir_protocol_smartir3640` |
| 3641 | Olimpia Splendid | Unico Master (short 71-bit IR protocol) | `olimpia/hvac_unico_master_short_71_bit_ir_protocol_smartir3641` |
| 3660 | Teco | Teco AC | none: not an infrared code (Broadlink type 0x24, e.g. a radio remote's) |
| 3680 | Kaysun | RG10B(D)/BGEF (Remote) | `carrier/hvac_carrier_mca` |
| 3700 | Fedders | FSF12TC1W | `fedders/hvac_fsf12tc1w_smartir3700` |
| 4060 | LG | G09LH | none: codes of Xiaomi (Raw) cannot be decoded |
| 4100 | Daikin | FTXS25CVMB, FTXS35CVMB, FTXS60BVMB, FVXS25BVMB | none: codes of Xiaomi (Raw) cannot be decoded |
| 4124 | Mitsubishi Electric | MSZ-SF25VE3, MSZ-SF35VE3, MSZ-SF42VE3, MSZ-SF50VE3, MSZ-AP20VG, MSZ-AP25VGD | none: codes of Xiaomi (Raw) cannot be decoded |
| 4129 | Mitsubishi Electric | DXK18Z1-S | none: codes of Xiaomi (Raw) cannot be decoded |
| 4180 | Gree | Unknown | none: codes of Xiaomi (Raw) cannot be decoded |
| 4181 | Gree | YB1FA | none: codes of Xiaomi (Raw) cannot be decoded |
| 4285 | Fujitsu | AR-RCE1E | none: codes of Xiaomi (Raw) cannot be decoded |
| 4380 | Midea | MCD-24HRN1-Q1 | none: codes of Xiaomi (Raw) cannot be decoded |
| 4381 | Midea | RG70C1/BGEF | none: codes of Xiaomi (Raw) cannot be decoded |
| 4580 | Chigo | Unknown | none: codes of Xiaomi (Raw) cannot be decoded |
| 4581 | Chigo | ZH/LW-03 | none: codes of Xiaomi (Raw) cannot be decoded |
| 4800 | TechnoLux | KFR-25GW/F | none: codes of Xiaomi (Raw) cannot be decoded |
| 5120 | Daikin | ARC433B51 | `daikin/hvac_arc433b51_smartir5120` |
| 5121 | Daikin | FTKQ25SAVMV | `daikin/hvac_atkc18tv2s_smartir5124` |
| 5122 | Daikin | FWT02GATNMV1, FWT03GATNMV1, FWT04GATNMV1, FWT05GATNMV1, FWT06GATNMV1 | `daikin/hvac_fwt02gatnmv1_smartir5122` |
| 5123 | Daikin | ATXB25C2V1B, ATXB35C2V1B, ARC470A1 | `daikin/hvac_daikin` |
| 5124 | Daikin | ATKC18TV2S | `daikin/hvac_atkc18tv2s_smartir5124` |
| 5125 | Daikin | ARC478A51 | `daikin/hvac_arc478a51_smartir5125` |
| 5126 | Daikin | FTXF20D5V1B, FTXF25D5V1B, FTXF35D5V1B, FTXF42D5V1B | `daikin/hvac_daikin` |
| 5127 | Daikin | ATXB50CV1B, GS02 (Remote) | `daikin/hvac_atxb50cv1b_smartir5127` |
| 5140 | Mitsubishi Electric | MSC-A12WV | `mitsubishi/hvac_msc_a12wv_smartir5140` |
| 5520 | Hisense | AS-07UR4SYDD815G | `hisense/hvac_as_07ur4sydd815g_smartir5520` |
| 7032 | Panasonic | A75C428 (Remote) (Not Tested), A75C443 (Remote), A75C559 (Remote) (Not Tested), A75C598 (Remote) (Not Tested) | `panasonic/hvac_a75c428_remote_not_tested_smartir7032` |
| 7062 | LG | P12RK | `lg/hvac_lg` |
| 7065 | LG | LG080EC, LG100EC, LG150EC, LG200EC | `lg/hvac_lg080ec_smartir7065` |
| 7124 | Mitsubishi | MSZ-SF25VE3, MSZ-SF35VE3, MSZ-SF42VE3, MSZ-SF50VE3, MSZ-AP20VG, MSZ-AP25VGD | `mitsubishi/hvac_msz_sf25ve3_smartir7124` |
| 7260 | Toshiba | RAS-18NKV-E / RAS-18NAV-E | none: a code too short to be one |
| 7285 | Fujitsu | AR-RCE1E | none: the codes have more than 62 kinds of mark/space pairs |
| 7290 | FUJITSU | AR-JE8 | none: the remote does not send 123 of 262 codes, e.g. mode COOL, temperature 22, fan AUTO |
| 7300 | SHARP | AH-AP9GMY | `sharp/hvac_ah_ap9gmy_smartir7300` |
| 7386 | Midea | KFR-32GW | `midea/hvac_kfr_32gw_smartir7386` |
| 7401 | Yamato | M-HW12 | `carrier/hvac_carrier_mca` |
| 7523 | Hisense | DGR11R2 | `hisense/hvac_dgr11r2_smartir1522` |
| 7740 | Kelvinator | KSV25HWH | `kelvinator/hvac_ksv25hwh_smartir7740` |
| 7741 | Family | 12WIFI | `family/hvac_12wifi_smartir7741` |
| 8700 | Kolin | KAG-145RSINV | `emmeti/hvac_emmeti` |
| 8720 | Viomi | KF-26GW/Y4PF5-A5 | none: the remote does not send 161 of 161 codes, e.g. mode DRY, temperature 25, fan LOW |
| 8800 | Sigma | SGS32H13NE | `emmeti/hvac_emmeti` |

## TVs and media players

| SmartIR | Manufacturer | Models | irlingo remote |
|---|---|---|---|
| 1000 | Philips | 26PFL560H | `philips/42pfl3007h_60_smartir1001` |
| 1001 | Philips | 42PFL3007H/60, 37PF9641D/10 | `philips/42pfl3007h_60_smartir1001` |
| 1002 | Philips | 47PFG4109/77 | `philips/RC4302_RC4302-TV` |
| 1003 | Philips | 32PFS6908/12, Philips 32PFS6908/12 | `philips/RC4302_RC4302-TV` |
| 1020 | Sony | KDL-46HX800 | `medion/MD_41666` |
| 1040 | LG | 22MT47DC | `aopen/RC-R470` |
| 1041 | LG | LH6235D | `kenwood/RC-R0311E` |
| 1042 | LG | 43UM7510PSB, OLED55B8SSC | `lg/AKB73715601` |
| 1043 | LG | 32LC2R | `lg/MKJ39170805` |
| 1060 | Samsung | UE40F6500, UE40H7000SL | `samsung/AA59-00489A` |
| 1061 | Samsung | UE40C6000, UE40D6500, UE32H5500, UE22D5000 | `samsung/00077A` |
| 1062 | Samsung | UE40C6000, UE40D6500, UE32H5500, UE22D5000 | `samsung/AA59-00489A` |
| 1063 | Samsung | UN55JU7500 | `samsung/AA59-00489A` |
| 1064 | Samsung | QE49Q7FAM | `samsung/qe49q7fam_smartir1064` |
| 1065 | Samsung | QE65Q67RAUXRU | `samsung/qe49q7fam_smartir1064` |
| 1080 | Insignia | NS-42D510NA15 | `emerson/TV` |
| 1100 | Toshiba | 42C3530D | `toshiba/CT-90325` |
| 1120 | Yamaha | Unknown | `yamaha/RAV322` |
| 1121 | Yamaha | HTR-3065, RX-V373, RX-V373BL, RX-V375, RX-V375BL, YHT-497, YHT-497BL | `yamaha/RAV294` |
| 1122 | Yamaha | VR50590 | `yamaha/AX-960` |
| 1123 | Yamaha | AS201 | `yamaha/as201_smartir1123` |
| 1124 | Yamaha | YAS-109 | `yamaha/yas_109_smartir1124` |
| 1140 | RME | ADI-2 DAC FS | `digital_stream/DTX9900` |
| 1160 | Logitech | Z906 | `logitech/z906` |
| 1161 | Logitech | Z-5500 | `anysee/DVB-T` |
| 1162 | Logitech | Z-5450 | `anysee/DVB-T` |
| 1180 | TCL | 55EP640 | `tcl/43s6500fs_smartir1181` |
| 1181 | TCL | 43S6500FS, 32A325 | `tcl/43s6500fs_smartir1181` |
| 1200 | Pace | TDS850NNZ, TDC850NF | `att/U-Verse` |
| 1220 | Silver | MEO | `silver/meo_smartir1220` |
| 1240 | TurboX | TXV-2420 | `oki/v19b_led4_smartir1300` |
| 1260 | Thomson | 40FA3203 | `rca/D770_tv` |
| 1280 | Grunding | GSB-810 | `freecom/unknown-1` |
| 1300 | OKI | V19B-LED4 | `oki/v19b_led4_smartir1300` |
| 1320 | Sky | SkyQ black, SkyQ mini | `sky/skyq_black_smartir1320` |
| 1340 | Bauhn | Aldi | `bauhn/aldi_smartir1340` |
| 1360 | OPTOMA | HD27 | `optoma/hd27_smartir1360` |
| 1380 | Xiaomi | MiBox, MItv | `xiaomi/mibox_smartir1380` |
| 1400 | Pioneer | X-CM56 | `pioneer/AXD-7305` |
| 1420 | JBL | Cinema SB160 | `jbl/cinema_sb160_smartir1420` |
| 1421 | JBL | jblbar20aioblkep | `harman_kardon/AVR10` |
| 1440 | Andersson | L4223FDC PVR | `philips/RC-5` |
| 1460 | Edifier | R1280DB | `edifier/r1280db_smartir1460` |
| 1461 | Edifier | R2000DB | `edifier/r1280db_smartir1460` |
| 1480 | Kanto | YU6 | `amstrad/DX3070` |
| 1500 | Onkyo | TX-SR508, TX-SR700 | `onkyo/tx_sr508_smartir1500` |
| 1520 | JVC | RX-5022R | `jvc/CA_E33` |
| 1540 | Epson | MG-850HD | `epson/12807990` |
| 1580 | Dialog | J-103BF | `dialog/j_103bf_smartir1580` |
| 1600 | Kivi | 40F600GU | `onkyo/RC-104C` |
| 1620 | Sharp | LC-32LE700E, LC-32LE700S, LC-40LE700E, LC-40LE700S, LC-46LE700E, LC-46LE700S, LC-52LE700E, LC-52LE700S, LC-32LX700E, LC-40LX700E, LC-46LX700E, LC-32LU700E, LC-32LU700S, LC-40LU700E, LC-40LU700S, LC-46LU700E, LC-46LU700S, LC-32LE705E, LC-32LE705S, LC-40LE705E, LC-40LE705S, LC-46LE705E, LC-46LE705S, LC-52LE705E, LC-52LE705S, LC-32LX705E, LC-40LX705E, LC-46LX705E, LC-32LU705E, LC-32LU705S, LC-40LU705E, LC-40LU705S, LC-46LU705E, LC-46LU705S | `sharp/GA538WJSA` |
| 1640 | Noblex | Noblex 32LC818H, Sansei TLS1032H, Admiral TLC3200A, Fisher FTL320H, Recco RLCD32H10 | `noblex/noblex_32lc818h_smartir1640` |
| 1660 | Denon | AVR-X2200W, RC-1192 | `denon/avr_x2200w_smartir1660` |
| 7020 | Sony | KDL46EX620, RM-YD063 | `sony/KV_32LS35E` |
| 7060 | Samsung | UA32EH5000M | `samsung/00077A` |
| 7460 | ZTE | B860H | `zte/b860h_smartir7460` |
| 8100 | Cambridge Audio | AXR100 | `cambridge_audio/axr100_smartir8100` |
| 9999 | Yamaha | AX-380 | `yamaha/AX-960` |

## Fans

| SmartIR | Manufacturer | Models | irlingo remote |
|---|---|---|---|
| 1000 | Kaze | Unknown | none: not an infrared code (Broadlink type 0xb2, e.g. a radio remote's) |
| 1020 | Acorn | Unknown | none: not an infrared code (Broadlink type 0xb2, e.g. a radio remote's) |
| 1040 | Lucci Air | Aria | `lucci_air/aria_smartir1040` |
| 1041 | Lucci Air | Whitehaven DC | none: not an infrared code (Broadlink type 0xb1, e.g. a radio remote's) |
| 1060 | Super Fan | Super Fan A1 | `super_fan/super_fan_a1_smartir1060` |
| 1080 | Harbor Breeze | A25-TX001-R1 | none: not an infrared code (Broadlink type 0x78, e.g. a radio remote's) |
| 1081 | Harbor Breeze | A25-TX025 | none: not an infrared code (Broadlink type 0x78, e.g. a radio remote's) |
| 1100 | Pacific | Unknown | `pacific/unknown_smartir1100` |
| 1120 | Europace | Unknown | `europace/unknown_smartir1120` |
| 1140 | SMC | SP486, SP483 | `smc/sp486_smartir1140` |
| 1160 | Atomberg | Efficio | `atomberg/efficio_smartir1160` |
| 1170 | Atomberg | Renesa | `atomberg/efficio_smartir1160` |
| 1171 | Atomberg | Renesa Wall Fan | `atomberg/efficio_smartir1160` |
| 1180 | Argo | Standy | `argo/standy_smartir1180` |
| 1200 | DCG | Unknown | `dcg/unknown_smartir1200` |
| 1220 | Mitsubishi | C56-RW5 | `mitsubishi/c56_rw5_smartir1220` |
| 1240 | Mallory | Air Timer TS+ | `mallory/air_timer_ts_plus_smartir1240` |
| 1260 | Hyundai | Unknown | `hyundai/unknown_smartir1260` |
| 1280 | Taobao | XH-MD, XH-FS | none: not an infrared code (Broadlink type 0xb1, e.g. a radio remote's) |
| 1300 | Westinghouse | GFC-52V-L | `westinghouse/gfc_52v_l_smartir1300` |
| 1320 | ThreeSixty Fans | Kira | none: not an infrared code (Broadlink type 0xb2, e.g. a radio remote's) |
| 7040 | Lucci Air | Aria | `lucci_air/aria_smartir7040` |

## Lights

| SmartIR | Manufacturer | Models | irlingo remote |
|---|---|---|---|
| 1000 | Iris Ohyama | LEDHCL-R2 | `iris_ohyama/ledhcl_r2_smartir1000` |
| 1020 | NEC | RE0201-CH1 | `nec/re0201_ch1_smartir1020` |
| 1021 | NEC | RE0201-CH2 | `nec/re0201_ch2_smartir1021` |
| 1040 | Toshiba | FRC-199T | none: a command without a code |
| 1060 | Takizumi | TLR-002 | `takizumi/tlr_002_smartir1060` |
| 1080 | Silvercrest | 14135502L | `apex/AD-600A` |
| 1100 | Taobao | XH-MD, XH-FS | none: not an infrared code (Broadlink type 0xb1, e.g. a radio remote's) |
| 1120 | Westinghouse | GFC-52V- | none: OFF: 1096 marks and spaces, more than irlingo sends (1024) |
