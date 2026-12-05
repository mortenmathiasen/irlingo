#ifndef TRANSMITTER_H
#define TRANSMITTER_H

/// @file
/// The gpiod backend: a GPIO pin switched with libgpiod, the carrier made and
/// timed by irlingo itself.
/// @ingroup linux

#include <stdbool.h>
#include "irgeneric.h"

/// @addtogroup linux
/// @{

/// A level of the GPIO pin and how long it lasts
typedef struct {
  bool high;         ///< Whether the pin is high (LED on)
  uint32_t usDelay;  ///< The duration in microseconds
} gpioPulse_t;

/// Append a level of duration microseconds to irSignal, merging it with the
/// previous one when that has the same level. Returns 1 when irSignal would
/// need more than MAX_PULSES entries.
int addPulse(bool high, uint32_t duration, gpioPulse_t *irSignal, unsigned int *pulseCount);

/// Generates a square wave for duration (microseconds) at frequency (Hz).
/// dutyCycle is a floating value between 0 and 1.
int addMark(unsigned long frequency, double dutyCycle, unsigned long duration, gpioPulse_t *irSignal,
            unsigned int *pulseCount);

/// Generates a low signal gap for duration, in microseconds
int addSpace(unsigned long duration, gpioPulse_t *irSignal, unsigned int *pulseCount);

/// @}

#endif
