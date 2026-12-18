// Stub of ESPHome's climate_ir base for esphome_climate_ir_capture: the
// state, the IR code tables and transmit_state(), without the component.
#pragma once
#include <cstddef>
#include <cstdint>
#include "esphome/components/climate/climate.h"
#include "esphome/components/remote_base/remote_base.h"
#include "esphome/core/helpers.h"
#include "esphome/core/optional.h"

namespace esphome::climate_ir {

struct IRCode {
  uint8_t value;
  uint8_t code;
};

inline int find_ir_code_index(const IRCode *table, size_t count, uint8_t key, bool match_code) {
  for (size_t i = 0; i < count; i++)
    if ((match_code ? table[i].code : table[i].value) == key)
      return (int) i;
  return -1;
}
template<size_t N> optional<IRCode> find_ir_code(const IRCode (&table)[N], uint8_t key, bool match_code) {
  const int index = find_ir_code_index(table, N, key, match_code);
  if (index < 0)
    return {};
  return table[index];
}
inline uint8_t lookup_ir_code(const IRCode *table, size_t count, uint8_t key, bool match_code, uint8_t fallback) {
  const int index = find_ir_code_index(table, count, key, match_code);
  if (index < 0)
    return fallback;
  return match_code ? table[index].value : table[index].code;
}
template<size_t N> uint8_t to_ir_code(const IRCode (&table)[N], uint8_t value, uint8_t fallback) {
  return lookup_ir_code(table, N, value, false, fallback);
}
template<typename T, size_t N> T from_ir_code(const IRCode (&table)[N], uint8_t code, T fallback) {
  return static_cast<T>(lookup_ir_code(table, N, code, true, static_cast<uint8_t>(fallback)));
}

class ClimateIR : public Component,
                  public climate::Climate,
                  public remote_base::RemoteReceiverListener,
                  public remote_base::RemoteTransmittable {
 public:
  ClimateIR(float minimum_temperature, float maximum_temperature, float temperature_step = 1.0f,
            bool supports_dry = false, bool supports_fan_only = false,
            climate::ClimateFanModeMask fan_modes = climate::ClimateFanModeMask(),
            climate::ClimateSwingModeMask swing_modes = climate::ClimateSwingModeMask(),
            climate::ClimatePresetMask presets = climate::ClimatePresetMask())
      : minimum_temperature_(minimum_temperature),
        maximum_temperature_(maximum_temperature),
        temperature_step_(temperature_step) {}

  /// What ESPHome does on a call from Home Assistant: update the state and send it
  void control(const climate::ClimateCall &call) override {
    if (call.get_mode().has_value())
      this->mode = *call.get_mode();
    if (call.get_target_temperature().has_value())
      this->target_temperature = *call.get_target_temperature();
    if (call.get_fan_mode().has_value())
      this->fan_mode = call.get_fan_mode();
    if (call.get_swing_mode().has_value())
      this->swing_mode = *call.get_swing_mode();
    this->transmit_state();
  }
  virtual void transmit_state() = 0;
  bool on_receive(remote_base::RemoteReceiveData data) override { return false; }

  float minimum_temperature_, maximum_temperature_, temperature_step_;
};

}  // namespace esphome::climate_ir
