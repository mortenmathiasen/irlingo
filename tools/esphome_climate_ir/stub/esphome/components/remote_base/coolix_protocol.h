// Stub of ESPHome's coolix_protocol.h for esphome_climate_ir_capture: the
// declarations ESPHome's coolix_protocol.cpp implements, on the stub remote_base.
#pragma once
#include "esphome/components/remote_base/remote_base.h"

namespace esphome::remote_base {

struct CoolixData {
  CoolixData() {}
  CoolixData(uint32_t a) : first(a), second(a) {}
  CoolixData(uint32_t a, uint32_t b) : first(a), second(b) {}
  bool operator==(const CoolixData &other) const;
  bool is_strict() const { return this->first == this->second; }
  bool has_second() const { return this->second != 0; }
  uint32_t first;
  uint32_t second;
};

class CoolixProtocol : public RemoteProtocol<CoolixData> {
 public:
  void encode(RemoteTransmitData *dst, const CoolixData &data);
  optional<CoolixData> decode(RemoteReceiveData data);
  void dump(const CoolixData &data);
};

}  // namespace esphome::remote_base
