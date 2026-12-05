/// @file
/// ESPHome glue: an irlingo remote sent through a remote_transmitter. The
/// remote is encoded by irlingo's portable C code in this directory.
/// @ingroup esphome

/// @defgroup esphome ESPHome component
/// Sending irlingo remotes from an ESP32, ESP8266 or RP2040 with ESPHome.
///
/// The YAML of the component (see
/// [irlingo on ESPHome](https://github.com/mortenmathiasen/irlingo/blob/master/doc/esphome.md))
/// becomes one IrlingoRemote per remote, holding the remote's JSON, and on top
/// of it a SendAction for each `irlingo.send` action, an IrlingoButton for each
/// button and an IrlingoClimate for each climate entity. They all send through
/// IrlingoRemote::send(), which encodes with the @ref core "portable core".
#pragma once

#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "esphome/components/remote_transmitter/remote_transmitter.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"
#include "esphome/core/preferences.h"

extern "C" {
#include "irremote.h"
}

namespace esphome::irlingo {

/// An irlingo remote, built into the firmware as JSON text, sent through a
/// remote_transmitter. The remote is parsed once in setup().
/// @ingroup esphome
class IrlingoRemote : public Component {
 public:
  /// The remote_transmitter the codes are sent through
  void set_transmitter(remote_transmitter::RemoteTransmitterComponent *transmitter) {
    this->transmitter_ = transmitter;
  }
  /// The remote's JSON text, which must stay valid: it is not copied
  void set_remote(const char *json) { this->json_ = json; }
  /// The remote's name, e.g. "panasonic/hvac_panasonic", for messages and the
  /// toggle state
  void set_name(const char *name) { this->name_ = name; }

  /// Parses the remote once and allocates the buffers sending needs, so
  /// send() allocates nothing
  void setup() override;
  /// Logs the remote's name, size, longest code and whether it has a toggle bit
  void dump_config() override;
  /// Set up early: the entities sending through the remote need it
  float get_setup_priority() const override { return setup_priority::DATA; }

  /// Send the code for these feature values, as
  /// `irlingo --remote ... --feature name=value` does. Features not given keep
  /// the remote's template.
  /// @param features    the feature values
  /// @param count       the number of features
  /// @param send_times  how many times the code is sent
  /// @param send_wait   microseconds between them
  /// @return false on errors (logged)
  bool send(const featureT *features, size_t count, uint32_t send_times = 1, uint32_t send_wait = 0);

 protected:
  remote_transmitter::RemoteTransmitterComponent *transmitter_{nullptr};  ///< See set_transmitter()
  const char *json_{nullptr};                                             ///< See set_remote()
  const char *name_{""};                                                  ///< See set_name()
  irRemote *remote_{nullptr};  ///< The parsed remote, NULL until setup() or when it cannot be parsed

  /// @name Buffers for send(), sized for this remote in setup()
  /// @{
  size_t feature_count_{0};                      ///< irRemoteFeatureCount()
  std::unique_ptr<featureT[]> requested_;        ///< The requested values, by feature index
  size_t code_size_{0};                          ///< irRemoteMaxCodeLength() + 1
  std::unique_ptr<char[]> code_;                 ///< The code being sent
  std::unique_ptr<size_t[]> bit_pos_;            ///< Room for applyChecksums()
  size_t symbol_count_{0};                       ///< irRemoteSymbolCount()
  std::unique_ptr<symbolDefinition[]> symbols_;  ///< The remote's symbols
  std::unique_ptr<unsigned int[]> pulses_;       ///< The pulses and spaces being sent
  /// @}

  int frequency_{38000};             ///< The carrier frequency in Hz, irRemoteFrequency()
  bool has_toggle_{false};           ///< Whether the remote has a toggle bit
  bool toggled_{false};              ///< Whether the next code uses the toggle codes
  ESPPreferenceObject toggle_pref_;  ///< Stores toggled_ across restarts
};

/// The irlingo.send action: sends a remote's code for feature values, which
/// may be templates (lambdas)
/// @ingroup esphome
template<typename... Ts> class SendAction : public Action<Ts...>, public Parented<IrlingoRemote> {
 public:
  /// Add a feature to send, with a fixed value or a template (lambda)
  template<typename V> void add_feature(const char *name, V value) {
    this->templates_.emplace_back(value);
    this->values_.emplace_back();
    this->features_.push_back(featureT{name, nullptr});
  }

  /// How many times the code is sent
  void set_send_times(uint32_t send_times) { this->send_times_ = send_times; }
  /// Microseconds between the sends
  void set_send_wait(uint32_t send_wait) { this->send_wait_ = send_wait; }

  /// Evaluates the feature values and sends the code
  void play(const Ts &...x) override {
    // Feature values are short, so assigning them fits the strings' own
    // storage instead of allocating
    for (size_t i = 0; i < this->templates_.size(); i++) {
      this->values_[i] = this->templates_[i].value(x...);
      this->features_[i].value = this->values_[i].c_str();
    }
    this->parent_->send(this->features_.data(), this->features_.size(), this->send_times_, this->send_wait_);
  }

 protected:
  std::vector<TemplatableValue<std::string, Ts...>> templates_;  ///< The values, fixed or templates
  std::vector<std::string> values_;                              ///< The values of the last play()
  std::vector<featureT> features_;                               ///< The features sent, pointing into values_
  uint32_t send_times_{1};                                       ///< See set_send_times()
  uint32_t send_wait_{0};                                        ///< See set_send_wait()
};

}  // namespace esphome::irlingo
