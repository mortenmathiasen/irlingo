// irlingo's stand-in for IRremoteESP8266's test/IRsend_test.h: the library's
// air conditioner classes send through an IRsendTest when it is built with
// UNIT_TEST, and this one records the marks and spaces for capture.cpp.
#ifndef TEST_IRSEND_TEST_H_
#define TEST_IRSEND_TEST_H_

#include <stdint.h>

#include <vector>

#include "IRrecv.h"
#include "IRsend.h"

/// What the classes sent since clear(): mark, space, mark, ...
struct Recording {
  std::vector<long> durations;
  uint32_t frequency = 0;

  void add(bool isMark, long length) {
    if (length <= 0 || (durations.empty() && !isMark))
      return;
    if (!durations.empty() && (durations.size() % 2 == 1) == isMark)
      durations.back() += length;
    else
      durations.push_back(length);
  }
  void clear() {
    durations.clear();
    frequency = 0;
  }
};

extern Recording recording;

class IRsendTest : public IRsend {
 public:
  explicit IRsendTest(uint16_t pin, bool inverted = false, bool modulation = true)
      : IRsend(pin, inverted, modulation) {}

  uint16_t mark(uint16_t usec) override {
    // The first carrier a code is sent with
    if (recording.frequency == 0)
      recording.frequency = _freq_unittest;
    recording.add(true, usec);
    return 1;
  }
  void space(uint32_t usec) override { recording.add(false, usec); }

  // IRac's hook for its own tests, unused here
  void makeDecodeResult() {}
  decode_results capture;
};

#endif  // TEST_IRSEND_TEST_H_
