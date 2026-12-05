#ifndef IRGENERIC_H
#define IRGENERIC_H

/// @file
/// Sending a code: the interface every transmitter backend implements.
/// @ingroup linux

#include "pulses.h"
#include <stdint.h>

/// @addtogroup linux
/// @{

// Most GPIO level changes in one code, for the gpiod and pigpio backends
// that make the carrier themselves
#define MAX_PULSES 12000

/// Send a code with the backend irlingo was built with: `lirc.c`,
/// `transmitter.c` (gpiod) or `irslinger.c` (pigpio).
/// @param outPin      the Broadcom GPIO pin; the lirc backend ignores it, the
///                    device tree overlay sets the pin
/// @param frequency   the carrier frequency in Hz
/// @param dutyCycle   the share of the carrier period the LED is on, 0 to 1
/// @param sdDefCount  the number of symbol definitions
/// @param sdDef       the symbol definitions
/// @param code        the code
/// @return 0 on success, else 1 (logged)
extern int irSlingGeneric(uint32_t outPin, int frequency, double dutyCycle, size_t sdDefCount, symbolDefinition *sdDef,
                          const char *code);

/// @}

#endif
