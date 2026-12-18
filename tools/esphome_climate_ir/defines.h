// The ESPHome configuration esphome_climate_ir_capture is built with: the
// host platform, with the components the IR climate platforms use. ESPHome
// generates this file for a device; CMakeLists.txt copies it over the one in
// the copy of ESPHome's sources it builds.
#pragma once
#define USE_HOST
#define USE_BINARY_SENSOR
#define USE_CLIMATE
#define USE_SENSOR
#define USE_SWITCH
#define USE_SELECT
#define USE_TOSHIBA_RAS_25J2KVSG_ND
#define USE_ESPHOME_HOST_MAC_ADDRESS {0x02, 0x00, 0x00, 0x00, 0x00, 0x01}
#define ESPHOME_THREAD_MULTI_ATOMICS
#define ESPHOME_LOOP_MAX_SLEEP_MS 2000
#define ESPHOME_WDT_FEED_INTERVAL_MS 1000
#define ESPHOME_COMPONENT_COUNT 16
#define ESPHOME_ENTITY_BINARY_SENSOR_COUNT 1
#define ESPHOME_ENTITY_CLIMATE_COUNT 1
#define ESPHOME_ENTITY_SENSOR_COUNT 1
#define ESPHOME_ENTITY_SWITCH_COUNT 8
#define ESPHOME_ENTITY_SELECT_COUNT 8
#define REMOTE_BASE_DUMPER_COUNT 1
#define REMOTE_BASE_LISTENER_COUNT 1
