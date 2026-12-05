/// @file
/// The irlingo button platform.
/// @ingroup esphome
#pragma once

#include <vector>

#include "esphome/components/button/button.h"
#include "esphome/components/irlingo/irlingo_remote.h"

namespace esphome::irlingo {

/// A button sending an irlingo remote's code for fixed feature values
/// @ingroup esphome
class IrlingoButton : public button::Button, public Parented<IrlingoRemote> {
 public:
  /// Add a feature value to send
  void add_feature(const char *name, const char *value) { this->features_.push_back(featureT{name, value}); }
  /// How many times the code is sent
  void set_send_times(uint32_t send_times) { this->send_times_ = send_times; }
  /// Microseconds between the sends
  void set_send_wait(uint32_t send_wait) { this->send_wait_ = send_wait; }

 protected:
  /// Sends the code
  void press_action() override {
    this->parent_->send(this->features_.data(), this->features_.size(), this->send_times_, this->send_wait_);
  }

  std::vector<featureT> features_;  ///< The feature values sent
  uint32_t send_times_{1};          ///< See set_send_times()
  uint32_t send_wait_{0};           ///< See set_send_wait()
};

}  // namespace esphome::irlingo
