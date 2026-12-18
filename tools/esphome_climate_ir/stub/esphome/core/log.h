// Stub of ESPHome's logging for esphome_climate_ir_capture: logs nothing.
#pragma once
#define ESPHOME_LOG_TAG(name, text) [[maybe_unused]] static const char *const name = text
#define ESP_LOGV(...) ((void) 0)
#define ESP_LOGD(...) ((void) 0)
#define ESP_LOGI(...) ((void) 0)
#define ESP_LOGW(...) ((void) 0)
#define ESP_LOGE(...) ((void) 0)
#define ESP_LOGCONFIG(...) ((void) 0)
