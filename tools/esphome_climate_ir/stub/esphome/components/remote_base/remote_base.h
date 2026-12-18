// Stub of ESPHome's remote_base for esphome_climate_ir_capture: a transmitter
// that records the marks and spaces instead of sending them. Receiving is not
// needed, so the receive side accepts nothing.
#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>
#include "esphome/core/component.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

namespace esphome::remote_base {

enum class BitOrder : uint8_t { BIT_ORDER_LSB_FIRST, BIT_ORDER_MSB_FIRST };

struct BitTimings {
  uint32_t bit_mark{0};
  uint32_t one_space;
  uint32_t zero_space;
  BitOrder bit_order{BitOrder::BIT_ORDER_LSB_FIRST};
  uint32_t one_mark{bit_mark};
  uint32_t zero_mark{bit_mark};
  bool space_first{false};
};

using RawTimings = std::vector<int32_t>;

class RemoteTransmitData {
 public:
  void mark(uint32_t length) { this->data_.push_back(length); }
  void space(uint32_t length) { this->data_.push_back(-(int32_t) length); }
  void item(uint32_t mark, uint32_t space) {
    this->mark(mark);
    this->space(space);
  }
  void reserve(uint32_t len) { this->data_.reserve(len); }
  /// Each bit of the bytes as a mark and a space of the timings, in the bit
  /// order of the timings
  template<BitTimings T> void item_bytes(const uint8_t *bytes, size_t len) {
    const bool msb = T.bit_order == BitOrder::BIT_ORDER_MSB_FIRST;
    for (const uint8_t *byte = bytes; byte != bytes + len; byte++)
      for (int n = 0; n < 8; n++) {
        const bool set = (*byte >> (msb ? 7 - n : n)) & 1;
        const uint32_t mark = set ? T.one_mark : T.zero_mark;
        const uint32_t space = set ? T.one_space : T.zero_space;
        if (T.space_first) {
          this->space(space);
          this->mark(mark);
        } else {
          this->item(mark, space);
        }
      }
  }
  void set_carrier_frequency(uint32_t carrier_frequency) { this->carrier_frequency_ = carrier_frequency; }
  uint32_t get_carrier_frequency() const { return this->carrier_frequency_; }
  const RawTimings &get_data() const { return this->data_; }
  void reset() {
    this->data_.clear();
    this->carrier_frequency_ = 0;
  }

 protected:
  RawTimings data_{};
  uint32_t carrier_frequency_{0};
};

class RemoteReceiveData {
 public:
  size_t size() const { return 0; }
  bool expect_item(uint32_t, uint32_t) { return false; }
  bool expect_mark(uint32_t) { return false; }
  bool expect_space(uint32_t) { return false; }
  template<BitTimings T> bool expect_bytes(uint8_t *, size_t) { return false; }
};

template<typename T> class RemoteProtocol {
 public:
  using ProtocolData = T;
};
#define DECLARE_REMOTE_PROTOCOL(prefix)

class RemoteReceiverListener {
 public:
  virtual ~RemoteReceiverListener() = default;
  virtual bool on_receive(RemoteReceiveData data) = 0;
};

/// Records what is sent: each perform() appends its codes, send_times times
/// with send_wait between them.
class RemoteTransmitterBase {
 public:
  class TransmitCall {
   public:
    explicit TransmitCall(RemoteTransmitterBase *parent) : parent_(parent) {}
    RemoteTransmitData *get_data() { return &this->parent_->temp_; }
    void set_send_times(uint32_t send_times) { this->send_times_ = send_times; }
    void set_send_wait(uint32_t send_wait) { this->send_wait_ = send_wait; }
    void perform() { this->parent_->send_(this->send_times_, this->send_wait_); }

   protected:
    RemoteTransmitterBase *parent_;
    uint32_t send_times_{1};
    uint32_t send_wait_{0};
  };
  TransmitCall transmit() {
    this->temp_.reset();
    return TransmitCall(this);
  }
  template<typename Protocol>
  void transmit(const typename Protocol::ProtocolData &data, uint32_t send_times = 1, uint32_t send_wait = 0) {
    this->temp_.reset();
    Protocol().encode(&this->temp_, data);
    this->send_(send_times, send_wait);
  }

  std::vector<int32_t> sent;  ///< marks (> 0) and spaces (< 0) of all codes sent
  uint32_t frequency{0};

 protected:
  void send_(uint32_t send_times, uint32_t send_wait) {
    for (uint32_t i = 0; i < send_times; i++) {
      if (i > 0 && send_wait > 0)
        this->sent.push_back(-(int32_t) send_wait);
      for (int32_t t : this->temp_.get_data())
        this->sent.push_back(t);
    }
    this->frequency = this->temp_.get_carrier_frequency();
  }
  RemoteTransmitData temp_;
};

class RemoteTransmittable {
 public:
  void set_transmitter(RemoteTransmitterBase *transmitter) { this->transmitter_ = transmitter; }

 protected:
  template<typename Protocol>
  void transmit_(const typename Protocol::ProtocolData &data, uint32_t send_times = 1, uint32_t send_wait = 0) {
    this->transmitter_->template transmit<Protocol>(data, send_times, send_wait);
  }
  RemoteTransmitterBase *transmitter_{nullptr};
};

}  // namespace esphome::remote_base
