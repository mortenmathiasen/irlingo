#ifndef IRSLINGER_H
#define IRSLINGER_H

/// @file
/// The pigpio backend: a GPIO pin switched by the pigpio library, the carrier
/// made by irlingo and timed by DMA.
/// @ingroup linux

#include <pigpio.h>  // gpioPulse_t
#include "irgeneric.h"

/// @addtogroup linux
/// @{

/// Append a pulse of duration microseconds switching onPins on or offPins off
/// (one of them, as a bit mask) to irSignal, merging it with the previous one
/// when that switches the same pins. Returns 1 when irSignal would need more
/// than MAX_PULSES entries.
int addPulse(uint32_t onPins, uint32_t offPins, uint32_t duration, gpioPulse_t *irSignal, unsigned int *pulseCount);

/// Generates a square wave for duration (microseconds) at frequency (Hz)
/// on GPIO pin outPin. dutyCycle is a floating value between 0 and 1.
int addMark(uint32_t outPin, unsigned long frequency, double dutyCycle, unsigned long duration, gpioPulse_t *irSignal,
            unsigned int *pulseCount);

/// Generates a low signal gap for duration, in microseconds, on GPIO pin outPin
int addSpace(uint32_t outPin, unsigned long duration, gpioPulse_t *irSignal, unsigned int *pulseCount);

/// @}

#endif
