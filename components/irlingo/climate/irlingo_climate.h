/// @file
/// The irlingo climate platform: an air conditioner remote as a climate entity.
/// @ingroup esphome
#pragma once

#include <utility>
#include <vector>

#include "esphome/components/climate/climate.h"
#include "esphome/components/irlingo/irlingo_remote.h"
#include "esphome/core/component.h"
#ifdef USE_SENSOR
#include "esphome/components/sensor/sensor.h"
#endif

namespace esphome::irlingo {

/// An air conditioner remote as a climate entity: every change sends one code
/// with the features of the mode, the target temperature and the fan speed.
///
/// The state is assumed, the last one sent, since IR has no way back. It is
/// restored after a restart without being sent.
/// @ingroup esphome
class IrlingoClimate : public climate::Climate, public Component, public Parented<IrlingoRemote> {
 public:
  /// Add a feature value sent for a climate mode, e.g. mode=HEAT for HEAT, or
  /// power=OFF for OFF; a mode may have several
  void add_mode_feature(climate::ClimateMode mode, const char *name, const char *value);
  /// The feature holding the target temperature, e.g. "temperature"
  void set_temperature_feature(const char *name) { this->temperature_feature_ = name; }
  /// Add a temperature and the value of the temperature feature sending it;
  /// they are added in increasing order
  void add_temperature(float temperature, const char *value) { this->temperatures_.emplace_back(temperature, value); }
  /// The feature holding the fan speed, e.g. "fan"
  void set_fan_feature(const char *name) { this->fan_feature_ = name; }
  /// Add a value of the fan feature: AUTO becomes the auto fan mode, other
  /// values custom fan modes by their name
  void add_fan_value(const char *value);
  /// Add a feature value sent with every code, e.g. a swing setting
  void add_fixed(const char *name, const char *value) { this->fixed_.push_back(featureT{name, value}); }
#ifdef USE_SENSOR
  /// A sensor giving the current temperature
  void set_sensor(sensor::Sensor *sensor) { this->sensor_ = sensor; }
#endif

  /// Restores the last state without sending it, so a restart does not switch
  /// the air conditioner, and reserves the room for the features of a code
  void setup() override;
  /// Logs the modes, the temperature range and the fan values
  void dump_config() override;
  /// Set up after the remote it sends through
  float get_setup_priority() const override { return setup_priority::LATE; }

 protected:
  /// The modes, temperature range and step, and fan modes the remote has
  climate::ClimateTraits traits() override;
  /// Applies a change from Home Assistant or ESPHome and sends it
  void control(const climate::ClimateCall &call) override;
  /// Sends the code for the current mode, target temperature and fan speed
  void transmit_();
  /// The remote's temperature value nearest to the target temperature
  const std::pair<float, const char *> &nearest_temperature_();

  std::vector<std::pair<climate::ClimateMode, std::vector<featureT>>> modes_;  ///< See add_mode_feature()
  const char *temperature_feature_{nullptr};                                   ///< See set_temperature_feature()
  std::vector<std::pair<float, const char *>> temperatures_;                   ///< See add_temperature(); sorted
  const char *fan_feature_{nullptr};                                           ///< See set_fan_feature()
  const char *fan_auto_{nullptr};         ///< The fan value for the auto fan mode, if any
  std::vector<const char *> fan_custom_;  ///< The fan values offered as custom fan modes
  std::vector<featureT> fixed_;           ///< See add_fixed()
  /// The features of one code, room for all of them reserved in setup()
  std::vector<featureT> values_;
#ifdef USE_SENSOR
  sensor::Sensor *sensor_{nullptr};  ///< See set_sensor()
#endif
};

}  // namespace esphome::irlingo
