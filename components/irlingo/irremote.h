#ifndef IRREMOTE_H
#define IRREMOTE_H

/// @file
/// A remote: its JSON definition, parsed once, and the functions turning
/// feature values into a code.
///
/// Every function works on the remote it is given, so any number of remotes
/// can be used at once. Encoding allocates nothing; parsing and freeing a
/// remote do. The settings of a remote file are described in
/// [Remote file format](https://github.com/mortenmathiasen/irlingo/blob/master/doc/remote-format.md).
/// @ingroup core

/// @defgroup core Portable core
/// Remotes, codes, checksums and pulses, in C for Linux and microcontrollers.
///
/// A code is a string of symbols, e.g. `H-01000000-...-0`, each sent as the
/// mark and space its symbol definition gives. Sending a remote's code for
/// some feature values takes four steps:
///
/// @code{.c}
/// irRemote *remote = irRemoteParseFile("conf/remotes/panasonic/hvac_panasonic.json");
/// featureT features[irRemoteFeatureCount(remote)];  // irRemoteEncode() reads this many
/// memset(features, 0, sizeof(features));
/// features[0] = (featureT) {"mode", "HEAT"};
/// features[1] = (featureT) {"temperature", "21"};
///
/// size_t size = irRemoteMaxCodeLength(remote) + 1;
/// char code[size];
/// size_t bitPos[size];
/// irRemoteEncode(remote, features, 0, code, size);              // 1. features into the template
/// applyChecksums(irRemoteChecksums(remote), code, bitPos);      // 2. checksums into the code
///
/// symbolDefinition symbols[irRemoteSymbolCount(remote)];
/// irRemoteSymbols(remote, symbols);
/// unsigned int pulses[MAX_PULSE_VALUES];
/// size_t count;
/// irlingoBuildPulses(irRemoteSymbolCount(remote), symbols, code, pulses, &count);  // 3. pulses
/// // 4. send pulses[0..count) at irRemoteFrequency(remote) Hz
/// irRemoteFree(remote);
/// @endcode
///
/// The core uses nothing specific to Linux: the ESPHome component compiles the
/// same files. It logs through `log_log()` (`log.h`).

#include <stddef.h>
#include "symboldefinition.h"
#include "parson.h"

/// @addtogroup core
/// @{

/// A requested feature value, e.g. name "mode" and value "HEAT"
typedef struct featureT {
  const char *name;   ///< The feature, a key of the remote's "features"
  const char *value;  ///< The value, a key of that feature; NULL for none
} featureT;

/// A parsed remote (opaque): irRemoteParse() makes one, irRemoteFree() frees it
typedef struct irRemote irRemote;

/// @name Parsing
/// @{

/// Parse a remote from JSON text. name names it in messages.
/// Returns NULL (logged) when it is not a JSON object.
irRemote *irRemoteParse(const char *json, const char *name);
/// Parse a remote from a JSON file, named by its path in messages.
/// Returns NULL (logged) when it cannot be read or is not a JSON object.
irRemote *irRemoteParseFile(const char *path);
/// Free a remote; NULL is ignored
void irRemoteFree(irRemote *remote);
/// The name the remote was parsed with, used in messages
const char *irRemoteName(const irRemote *remote);
/// @}

/// @name Features
/// The names of the remote's features in the order of the file, and the names
/// of their values.
/// @{

/// The number of features
size_t irRemoteFeatureCount(const irRemote *remote);
/// The name of feature index, 0 to irRemoteFeatureCount() - 1
const char *irRemoteFeatureName(const irRemote *remote, size_t index);
/// Returns 1 and the index of the feature in *index when the remote has it,
/// else 0
int irRemoteFeatureIndex(const irRemote *remote, const char *name, size_t *index);
/// The number of values of feature index
size_t irRemoteFeatureValueCount(const irRemote *remote, size_t index);
/// The name of value valueIndex of feature index
const char *irRemoteFeatureValueName(const irRemote *remote, size_t index, size_t valueIndex);
/// Whether the remote has this feature with this value
int irRemoteHasFeature(const irRemote *remote, const char *name, const char *value);
/// @}

/// @name Symbols and settings
/// @{

/// The number of symbol definitions
size_t irRemoteSymbolCount(const irRemote *remote);
/// Fill symbols, irRemoteSymbolCount() entries
void irRemoteSymbols(const irRemote *remote, symbolDefinition symbols[]);
/// The remote's own "template", the code before any feature is applied
const char *irRemoteTemplate(const irRemote *remote);
/// The "description", NULL when there is none
const char *irRemoteDescription(const irRemote *remote);
/// The LIRC device of "transmitter", NULL when there is none. Deprecated:
/// the transmitter belongs to the installation, not the remote
const char *irRemoteDevice(const irRemote *remote);
/// The carrier "frequency" in Hz, 0 when there is none
int irRemoteFrequency(const irRemote *remote);
/// The "dutycycle", the share of the carrier period the LED is on, 0 to 1
double irRemoteDutyCycle(const irRemote *remote);
/// The GPIO "outpin" of "transmitter", 0 when there is none. Deprecated:
/// the transmitter belongs to the installation, not the remote
unsigned int irRemoteOutPin(const irRemote *remote);
/// Whether the remote has a "toggle" section (see irRemoteEncode())
int irRemoteHasToggle(const irRemote *remote);
/// Whether the remote has "variants" (see irRemoteEncode())
int irRemoteHasVariants(const irRemote *remote);
/// @}

/// @name Encoding
/// @{

/// The length of the longest code the remote can encode: its longest
/// template, its own or a variant's. A code buffer needs one more char.
size_t irRemoteMaxCodeLength(const irRemote *remote);

/// Write the code for these features into code, a buffer of size chars
/// (irRemoteMaxCodeLength() + 1 is always enough).
///
/// Features are applied to the template, then the "overrides" whose features
/// are all requested. When the "when" features of one of the "variants" are
/// all requested, the first such variant's template, features, overrides (and
/// checksums, see irRemoteChecksums()) are used instead.
///
/// Features are applied in the order of the remote, so a feature defined later
/// (e.g. an option forcing a fan speed) overrides an earlier one regardless of
/// the order they were requested in. If a feature is requested more than once,
/// the last request is used.
///
/// @param remote    the remote
/// @param features  up to irRemoteFeatureCount() entries, unused ones with a
///                  NULL value, or NULL for the template alone
/// @param toggled   when set, a feature value that has a code in the "toggle"
///                  section uses that code instead: remotes with a toggle bit
///                  send it on every other press
/// @param code      the buffer for the code
/// @param size      the size of code in chars
/// @return 0, or 1 when the code does not fit (logged)
int irRemoteEncode(irRemote *remote, const featureT *features, int toggled, char *code, size_t size);

/// The "checksums" array of the definition (the remote or one of its
/// variants) the last irRemoteEncode() used, NULL when it has none (see
/// applyChecksums())
const JSON_Array *irRemoteChecksums(const irRemote *remote);
/// @}

/// @}

#endif
