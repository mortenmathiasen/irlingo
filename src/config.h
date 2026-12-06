#ifndef CONFIG_H
#define CONFIG_H

/// @file
/// The irlingo command's remote: one remote at a time, loaded from a file or
/// JSON text, on top of the portable irRemote functions (irremote.h).
///
/// Every function works on the loaded remote and returns 0, NULL or nothing
/// when none is loaded.
/// @ingroup linux

/// @defgroup linux The irlingo command
/// The `irlingo` command on Linux, e.g. a Raspberry Pi.
///
/// `irlingo.c` reads the command line, loads the remote (config.h), found by
/// its name in the remote directories (remotes.h), builds the code with the
/// @ref core "portable core" and sends it with the transmitter backend chosen
/// when irlingo is built:
///
/// | Backend  | Source          | Sends through |
/// |----------|-----------------|---------------|
/// | `lirc`   | `lirc.c`        | the kernel IR driver, e.g. `dtoverlay=gpio-ir-tx` (the default) |
/// | `gpiod`  | `transmitter.c` | a GPIO pin with libgpiod, timed by the program |
/// | `pigpio` | `irslinger.c`   | a GPIO pin with the pigpio library and DMA |
///
/// Remotes with a toggle bit keep their state between runs in a file
/// (state.h).

#include "irremote.h"

/// @addtogroup linux
/// @{

/// @name Loading
/// @{

/// Load the remote in a file, unless it is loaded already. A remote that
/// cannot be parsed leaves the previous one loaded.
void loadConfig(const char *configfilepath);
/// Load a remote from JSON text, e.g. a remote built into firmware.
/// Like loadConfig(), a remote that cannot be parsed leaves the previous one
/// loaded.
void loadConfigString(const char *json);
/// Free the loaded remote
void unloadConfig();
/// Whether a remote is loaded
int isConfigLoaded();
/// The loaded remote, NULL when none is
irRemote *loadedRemote(void);
/// @}

/// @name Features
/// See irRemoteFeatureCount() and the functions after it.
/// @{

/// The number of features
size_t getAllFeaturesCount();
/// The name of feature index
const char *getFeatureName(size_t index);
/// Returns 1 and the index of the feature in *index when the remote has it
int getFeatureIndex(const char *featureName, size_t *index);
/// The number of values of feature nameIndex
size_t getFeatureValuesCount(size_t nameIndex);
/// The name of value valueIndex of feature nameIndex
const char *getFeatureValueName(size_t nameIndex, size_t valueIndex);
/// Whether the remote has this feature with this value
int hasFeatureNameAndValue(const char *featureName, const char *featureValue);
/// @}

/// @name Settings
/// See irRemoteSymbols() and the functions after it.
/// @{

/// The number of symbol definitions
size_t getSymboldefinitionsCount();
/// Fill configSymbols, getSymboldefinitionsCount() entries
void loadConfigSymbols(symbolDefinition configSymbols[]);
/// The remote's template
void loadTemplateCode(const char **symbolString);
/// The GPIO pin of "transmitter", 0 when there is none. Deprecated: the
/// command takes the transmitter from --transmitter instead
void loadOutPin(unsigned int *outPin);
/// The "description"
void loadDescription(const char **description);
/// The LIRC device of "transmitter", NULL when there is none. Deprecated: the
/// command takes the transmitter from --transmitter instead
void loadDevice(const char **device);
/// The carrier frequency in Hz
void loadFrequency(int *frequency);
/// The share of the carrier period the LED is on, 0 to 1
void loadDutyCycle(double *dutycycle);
/// Whether the remote has a "toggle" section
int hasToggle();
/// Whether the remote has "variants"
int hasVariants(void);
/// @}

/// @name Encoding
/// @{

/// The code for these features (see irRemoteEncode()), allocated: free it.
/// NULL when no remote is loaded or the code does not fit.
void loadFeaturedCode(const featureT *features, char **featuredCode);
/// Like loadFeaturedCode(), with the toggle codes when toggled is set
void loadToggledFeaturedCode(const featureT *features, int toggled, char **featuredCode);
/// The "checksums" array of the definition (the remote or one of its
/// variants) the last loadFeaturedCode() used, NULL when it has none (see
/// checksum.h)
const JSON_Array *loadChecksums(void);
/// Apply the checksums of the loaded remote, if it has any (see
/// applyChecksums()). Returns 0 on success.
int applyConfigChecksums(char *code);
/// @}

/// @}

#endif
