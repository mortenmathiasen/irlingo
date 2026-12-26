#ifndef IRGENERIC_H
#define IRGENERIC_H

/// @file
/// Sending a code through the kernel IR driver.
/// @ingroup linux

#include "pulses.h"
#include <stdint.h>
#include <stdlib.h>

/// @addtogroup linux
/// @{

// The GPIO pin irlingo's docs wire the IR LED to, named in the hint to
// enable the gpio-ir-tx overlay
#define DEFAULT_GPIO_PIN 17

/// Send a code through the kernel IR driver (`lirc.c`).
/// @param transmitter where to send, from `--transmitter`: a LIRC device;
///                    NULL for LIRC_DEVICE (the device tree overlay sets the
///                    pin)
/// @param frequency   the carrier frequency in Hz
/// @param dutyCycle   the share of the carrier period the LED is on, 0 to 1
/// @param sdDefCount  the number of symbol definitions
/// @param sdDef       the symbol definitions
/// @param code        the code
/// @return 0 on success, else 1 (logged)
extern int irSlingGeneric(const char *transmitter, int frequency, double dutyCycle, size_t sdDefCount,
                          symbolDefinition *sdDef, const char *code);

/// Send marks and spaces through the kernel IR driver.
/// @param transmitter as for irSlingGeneric()
/// @param frequency   the carrier frequency in Hz
/// @param dutyCycle   the share of the carrier period the LED is on, 0 to 1
/// @param buffer      the durations in µs, mark first, an odd number
/// @param count       the number of durations, at most MAX_PULSE_VALUES
/// @return 0 on success, else 1 (logged)
extern int irSendPulses(const char *transmitter, int frequency, double dutyCycle, const unsigned int *buffer,
                        size_t count);

/// @}

#endif
