// Stub of ESPHome's climate entity for esphome_climate_ir_capture: the state
// fields the climate_ir platforms read and write.
#pragma once
#include <cstdint>
#include <cmath>
#include <initializer_list>
#include "esphome/core/optional.h"

namespace esphome::climate {

enum ClimateMode : uint8_t {
  CLIMATE_MODE_OFF = 0,
  CLIMATE_MODE_HEAT_COOL = 1,
  CLIMATE_MODE_COOL = 2,
  CLIMATE_MODE_HEAT = 3,
  CLIMATE_MODE_FAN_ONLY = 4,
  CLIMATE_MODE_DRY = 5,
  CLIMATE_MODE_AUTO = 6,
};
enum ClimateFanMode : uint8_t {
  CLIMATE_FAN_ON = 0,
  CLIMATE_FAN_OFF = 1,
  CLIMATE_FAN_AUTO = 2,
  CLIMATE_FAN_LOW = 3,
  CLIMATE_FAN_MEDIUM = 4,
  CLIMATE_FAN_HIGH = 5,
  CLIMATE_FAN_MIDDLE = 6,
  CLIMATE_FAN_FOCUS = 7,
  CLIMATE_FAN_DIFFUSE = 8,
  CLIMATE_FAN_QUIET = 9,
};
enum ClimateSwingMode : uint8_t {
  CLIMATE_SWING_OFF = 0,
  CLIMATE_SWING_BOTH = 1,
  CLIMATE_SWING_VERTICAL = 2,
  CLIMATE_SWING_HORIZONTAL = 3,
};
enum ClimatePreset : uint8_t { CLIMATE_PRESET_NONE = 0 };

template<typename T> struct Mask {
  Mask() = default;
  Mask(std::initializer_list<T>) {}
  void insert(T) {}
  void erase(T) {}
};
using ClimateModeMask = Mask<ClimateMode>;
using ClimateFanModeMask = Mask<ClimateFanMode>;
using ClimateSwingModeMask = Mask<ClimateSwingMode>;
using ClimatePresetMask = Mask<ClimatePreset>;

class ClimateCall {
 public:
  optional<ClimateMode> get_mode() const { return mode; }
  optional<float> get_target_temperature() const { return target_temperature; }
  optional<ClimateFanMode> get_fan_mode() const { return fan_mode; }
  optional<ClimateSwingMode> get_swing_mode() const { return swing_mode; }
  optional<ClimatePreset> get_preset() const { return {}; }
  optional<ClimateMode> mode;
  optional<float> target_temperature;
  optional<ClimateFanMode> fan_mode;
  optional<ClimateSwingMode> swing_mode;
};

class Climate {
 public:
  virtual ~Climate() = default;
  void publish_state() {}
  ClimateMode mode{CLIMATE_MODE_OFF};
  float target_temperature{24};
  float current_temperature{NAN};
  optional<ClimateFanMode> fan_mode;
  ClimateSwingMode swing_mode{CLIMATE_SWING_OFF};
  optional<ClimatePreset> preset;

 protected:
  virtual void control(const ClimateCall &call) = 0;
};

}  // namespace esphome::climate
