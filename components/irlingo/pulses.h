#ifndef PULSES_H
#define PULSES_H

/// @file
/// Turning a code into the pulse and space durations an IR LED sends.
/// @ingroup core

#include <stddef.h>
#include "symboldefinition.h"

/// @addtogroup core
/// @{

// Longest code, in symbols
#define MAX_COMMAND_SIZE 2048

// Most pulses and spaces in one code (the Linux kernel's LIRCBUF_SIZE)
#define MAX_PULSE_VALUES 1024

/// Convert a code (a string of symbols) to alternating pulse and space
/// durations in microseconds, starting with a pulse and ending with one.
/// Adjacent durations of the same kind are merged, and symbols with zero
/// durations, e.g. the separator "-", send nothing.
/// @param sdDefCount  the number of symbol definitions
/// @param sdDef       the symbol definitions, see irRemoteSymbols()
/// @param code        the code
/// @param buffer      room for MAX_PULSE_VALUES values, or two per symbol of
///                    code plus one when that is fewer
/// @param count       the number of values written to buffer
/// @return 0 on success, 1 for an undefined symbol, a code needing more than
///         MAX_PULSE_VALUES values or nothing to send
int irlingoBuildPulses(size_t sdDefCount, const symbolDefinition *sdDef, const char *code, unsigned int *buffer,
                       size_t *count);

/// @}

#endif
