#ifndef CHECKSUM_H
#define CHECKSUM_H

#include "parson.h"

/// @file
/// Declarative checksums: the "checksums" array of a remote.
///
/// Many air conditioner protocols end a frame with a checksum of its bytes.
/// A remote computes it with entries like this one, from
/// `panasonic/hvac_panasonic`, which sums bytes 8 to 25 into byte 26:
///
/// @code{.json}
/// "checksums": [
///   {"type": "sum", "from": 8, "to": 25, "at": 26}
/// ]
/// @endcode
///
/// The bit symbols of a code ("0" and "1" unless "bits" names others) are read
/// as units of 8 bits (bytes) or 4 bits (nibbles), numbered from 0 in the order
/// they are sent, ignoring all other symbols. Each checksum combines the units
/// "from" to "to" (inclusive), or those listed in "data", and writes the result
/// into unit "at", or into the units of a list "at" (up to 32 bits; with "lsb"
/// the first holds the lowest bits, with "msb" the highest).
///
/// | Setting    | Meaning |
/// |------------|---------|
/// | `type`     | `"sum"` (modulo 256 or 16), `"xor"`, `"popcount"` (bits set) or `"crc"` |
/// | `unit`     | `"byte"` (default) or `"nibble"` |
/// | `data`     | list of unit numbers, instead of `from` and `to` |
/// | `init`     | start value, at most the width of `at` (default 0) |
/// | `invert`   | complement the result, ~x (default false) |
/// | `negate`   | negate the result, 0 - x (default false), applied after `invert` |
/// | `xorout`   | XOR the result with this (default 0), applied last |
/// | `poly`     | `"crc"` only: the polynomial without its highest bit (required) |
/// | `reflect`  | `"crc"` only: reflected (default false), see below |
/// | `bitorder` | `"lsb"` (default) when the first bit of a unit is its lowest, `"msb"` its highest |
/// | `bits`     | the zero and the one symbol (default `"01"`) |
/// | `restart`  | symbols after which units start from a new bit (default none), see below |
///
/// A reflected CRC takes each unit lowest bit first, and its `init` and result
/// are reversed; `poly`, `init`, `reflect` and `xorout` are those of the CRC
/// catalogue. `restart` names e.g. the gap between frames; the bits of a
/// partial unit before it are skipped.
///
/// Checksums are applied in order, so a later one may cover an earlier one.
/// @ingroup core

/// @addtogroup core
/// @{

/// Apply the checksums to code.
/// @param checksums  the "checksums" array, e.g. from irRemoteChecksums(); NULL
///                   applies none
/// @param code       the code, changed in place
/// @param bitPos     room for the positions of the bits in the code,
///                   strlen(code) + 1 entries, so this allocates nothing
/// @return 0 on success, 1 when a checksum is invalid or does not fit the code
///         (logged; code may be partly changed)
int applyChecksums(const JSON_Array *checksums, char *code, size_t *bitPos);

/// @}

#endif
