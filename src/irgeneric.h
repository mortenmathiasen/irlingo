#ifndef IRGENERIC_H
#define IRGENERIC_H

/// @file
/// Sending a code: the interface every transmitter backend implements.
/// @ingroup linux

#include "pulses.h"
#include <stdint.h>
#include <stdlib.h>

/// @addtogroup linux
/// @{

// Most GPIO level changes in one code, for the gpiod and pigpio backends
// that make the carrier themselves
#define MAX_PULSES 12000

/// The GPIO pin the gpiod and pigpio backends send on when no transmitter is
/// given
#define DEFAULT_GPIO_PIN 17

/// Read a Broadcom GPIO pin number, 0 to 31, from a transmitter given to the
/// gpiod or pigpio backend. NULL gives DEFAULT_GPIO_PIN.
/// @return 1 and the pin in *pin, or 0 when it is not a pin number
static inline int irParsePin(const char *transmitter, uint32_t *pin) {
  if (!transmitter) {
    *pin = DEFAULT_GPIO_PIN;
    return 1;
  }
  char *end = 0;
  long value = strtol(transmitter, &end, 10);
  if (end == transmitter || *end || value < 0 || value > 31)
    return 0;
  *pin = (uint32_t) value;
  return 1;
}

/// Send a code with the backend irlingo was built with: `lirc.c`,
/// `transmitter.c` (gpiod) or `irslinger.c` (pigpio).
/// @param transmitter where to send, from `--transmitter`; NULL for the
///                    default. The lirc backend takes a LIRC device, default
///                    LIRC_DEVICE (the device tree overlay sets the pin); the
///                    gpiod and pigpio backends take a Broadcom GPIO pin
///                    number, default DEFAULT_GPIO_PIN
/// @param frequency   the carrier frequency in Hz
/// @param dutyCycle   the share of the carrier period the LED is on, 0 to 1
/// @param sdDefCount  the number of symbol definitions
/// @param sdDef       the symbol definitions
/// @param code        the code
/// @return 0 on success, else 1 (logged)
extern int irSlingGeneric(const char *transmitter, int frequency, double dutyCycle, size_t sdDefCount,
                          symbolDefinition *sdDef, const char *code);

/// @}

#endif
