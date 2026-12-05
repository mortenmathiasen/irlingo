#ifndef SYMBOLDEFINITION_H
#define SYMBOLDEFINITION_H

/// @file
/// The symbols a code is made of.
/// @ingroup core

/// @addtogroup core
/// @{

/// A symbol of a code and the pulse (mark) and space it is sent as, from the
/// remote's "symboldefinitions"
typedef struct symbolDefinition {
  char symbol;             ///< The symbol, e.g. '0', '1' or 'H'
  unsigned markDuration;   ///< The pulse, in microseconds; 0 for none
  unsigned spaceDuration;  ///< The space after it, in microseconds; 0 for none
} symbolDefinition;

/// @}

#endif
