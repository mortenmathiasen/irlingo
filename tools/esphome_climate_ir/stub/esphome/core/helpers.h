// Stub of the ESPHome helpers the climate_ir platforms use, for esphome_climate_ir_capture.
#pragma once
#include <cinttypes>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include "esphome/core/optional.h"

#define PROGMEM
#define ESPHOME_ALWAYS_INLINE inline
#define ONOFF(b) ((b) ? "ON" : "OFF")

namespace esphome {
template<typename T> T clamp(T value, T low, T high) { return value < low ? low : (high < value ? high : value); }
inline uint8_t progmem_read_byte(const uint8_t *addr) { return *addr; }
inline uint8_t sum_bytes(const uint8_t *data, size_t len) {
  uint8_t sum = 0;
  for (size_t i = 0; i < len; i++)
    sum += data[i];
  return sum;
}
}  // namespace esphome
