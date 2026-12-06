/// @file
/// The irlingo command: reads the command line, loads the remote, builds the
/// code and sends it. See
/// [Usage](https://github.com/mortenmathiasen/irlingo/blob/master/doc/usage.md).
/// @ingroup linux
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <getopt.h>
#include <string.h>
#include <dirent.h>
#include <assert.h>

#include "irgeneric.h"
#include "log.h"
#include "config.h"

#include "checksum.h"
#include "remotes.h"
#include "state.h"

/// The values given with --feature, at the index of their feature in the remote
featureT *requestedFeatures = 0;

static char *configfilepath = 0;  // The remote file
static char *globalpath = 0;      // The installed remotes, DATADIR/conf/remotes/
static char *localpath = 0;       // The remotes in the current directory, ./conf/remotes/

static const char *PROGRAMNAME = 0;  // argv[0], for the usage text

static const char *transmitterOption = 0;  // --transmitter

static struct option long_options[] = {/* These options don’t set a flag.
                                          We distinguish them by their indices. */
                                       {"remote", required_argument, 0, 'r'},
                                       {"feature", required_argument, 0, 'f'},
                                       {"verbose", required_argument, 0, 'v'},
                                       {"help", no_argument, 0, 'h'},
                                       {"list", no_argument, 0, 'l'},
                                       {"transmitter", required_argument, 0, 't'},
                                       {0, 0, 0, 0}};

void printAvailableConfigFiles();

#ifdef HAVE_LINUX_LIRC_H
#define TRANSMITTER_HELP "the LIRC device of the kernel IR driver, e.g. /dev/lirc1"
#else
#define TRANSMITTER_HELP "the Broadcom GPIO pin of the IR LED, e.g. 17"
#endif

/// The transmitter the backend uses when none is given
static const char *defaultTransmitter(void) {
#ifdef HAVE_LINUX_LIRC_H
  return LIRC_DEVICE;
#else
#define STRINGIFY(x) #x
#define TOSTRING(x) STRINGIFY(x)
  return TOSTRING(DEFAULT_GPIO_PIN);
#endif
}

/// Where to send: --transmitter, else IRLINGO_TRANSMITTER, else the deprecated
/// "transmitter" of the remote file (with a warning), else NULL for the
/// backend's default. pinText holds a pin read from the remote file.
static const char *chooseTransmitter(char *pinText, size_t size) {
  if (transmitterOption)
    return transmitterOption;
  const char *environment = getenv("IRLINGO_TRANSMITTER");
  if (environment && *environment)
    return environment;
  const char *fromRemote = 0;
#ifdef HAVE_LINUX_LIRC_H
  (void) pinText;
  (void) size;
  loadDevice(&fromRemote);
#else
  unsigned int pin = 0;
  loadOutPin(&pin);
  if (pin) {
    snprintf(pinText, size, "%u", pin);
    fromRemote = pinText;
  }
#endif
  if (fromRemote)
    fprintf(stderr,
            "Warning: \"transmitter\" in %s is deprecated and will not be used from irlingo 4.0. "
            "Give --transmitter %s or set IRLINGO_TRANSMITTER=%s, and remove \"transmitter\" from the remote.\n",
            configfilepath, fromRemote, fromRemote);
  return fromRemote;
}

/// Print how to use the command and exit with an error
void usage() {
  printf("\nusage:      %s\n", PROGRAMNAME);
  printf("            --remote, -r REMOTE\n");
  printf("            [--feature, -f NAME=VALUE]\n");
  printf("            [--transmitter, -t TRANSMITTER]\n");
  printf("            [--verbose, -v (TRACE|DEBUG|INFO|WARN|ERROR|FATAL|NOTHING)]\n");
  printf("            [--list, -l]\n");
  printf("            [--help, -h]\n");
  printf("\nREMOTE is a remote name from --list, e.g. sony/RM-ED011, a file name\n");
  printf("that is unique among the remotes, e.g. RM-ED011, or a path to a JSON file.\n");
  printf("\nTRANSMITTER is where to send, default %s, or set IRLINGO_TRANSMITTER:\n", defaultTransmitter());
  printf("%s\n", TRANSMITTER_HELP);
  printf("\nexamples:   %s --help\n", PROGRAMNAME);
  printf("            %s --list\n", PROGRAMNAME);
  printf("            %s --remote hvac_panasonic --help\n", PROGRAMNAME);
  printf("            %s --remote hvac_panasonic --feature temperature=21\n", PROGRAMNAME);
  printf("            %s --remote sony/RM-ED011 --feature key=KEY_POWER\n", PROGRAMNAME);
  exit(EXIT_FAILURE);
}

/// Print the features of the loaded remote and their values
void printAvailableFeatures() {
  assert("No features without configfile" && configfilepath);

  size_t noOfNames = getAllFeaturesCount();
  printf("Features in config file %s:\n", configfilepath);
  for (size_t featureNameIndex = 0; featureNameIndex < noOfNames; featureNameIndex++) {
    printf("       %s:\n", getFeatureName(featureNameIndex));
    size_t noOfValues = getFeatureValuesCount(featureNameIndex);
    for (size_t featureValueIndex = 0; featureValueIndex < noOfValues; featureValueIndex++)
      printf("              %s\n", getFeatureValueName(featureNameIndex, featureValueIndex));
  }
}

/// Set the directories remotes are looked up in: ./conf/remotes/ first, then
/// the installed DATADIR/conf/remotes/
void initializeDataPaths() {
  if (globalpath)
    return;
  char *remotesubpath = "/conf/remotes/";

  // Setup config default config file path
  globalpath = (char *) malloc(strlen(DATADIR) + strlen(remotesubpath) + 1);
  strcpy(globalpath, DATADIR);
  strcat(globalpath, remotesubpath);

  // Get current working directory
  char *tmplocalpath = getcwd(NULL, 0);
  localpath = (char *) malloc(strlen(tmplocalpath) + strlen(remotesubpath) + 1);
  strcpy(localpath, tmplocalpath);
  strcat(localpath, remotesubpath);
  free(tmplocalpath);
}

/// Find and load the remote given with --remote: a path to a file, or a remote
/// name looked up in the remote directories (see findRemote()). Exits with the
/// usage text when it is ambiguous, not found or cannot be loaded.
void loadConfigfile(char *configfile) {
  if (configfilepath)
    return;

  // Initialize data paths
  initializeDataPaths();

  // An existing file path is used as is, otherwise the remote name is
  // looked up in the local and then the global remotes directory
  if (strchr(configfile, '/') && access(configfile, F_OK) == 0) {
    configfilepath = strdup(configfile);
  } else {
    const char *dirs[] = {localpath, globalpath};
    remoteListT matches;
    size_t found = findRemote(dirs, 2, configfile, &configfilepath, &matches);
    if (found > 1) {
      printf("Remote '%s' is ambiguous, use one of:\n", configfile);
      for (size_t i = 0; i < matches.count; i++)
        printf("    %s\n", matches.names[i]);
      freeRemoteList(&matches);
      usage();
    }
    if (!found) {
      printf("Cannot find remote '%s'\n", configfile);
      printAvailableConfigFiles();
      usage();
    }
  }

  // load config file
  loadConfig(configfilepath);
  if (!isConfigLoaded()) {
    printf("Cannot load remote '%s' from %s\n", configfile, configfilepath);
    printAvailableConfigFiles();
    usage();
  }

  // Find max number of features
  size_t configFeaturesCount = getAllFeaturesCount();

  // Declace and initialize feature name and for now empty values
  requestedFeatures = (featureT *) malloc(sizeof(featureT) * configFeaturesCount);
  for (size_t i = 0; i < configFeaturesCount; i++) {
    requestedFeatures[i].name = 0;
    requestedFeatures[i].value = 0;
  }
}

/// Store a value given with --feature, or exit with the usage text when the
/// remote has no such feature value
void insertFeatureValue(const char *Name, const char *Value) {
  // Requested features are stored at their index in the configuration file,
  // so repeating a feature replaces the earlier value
  size_t featureIndex = 0;
  if (hasFeatureNameAndValue(Name, Value) && getFeatureIndex(Name, &featureIndex)) {
    requestedFeatures[featureIndex].name = Name;
    requestedFeatures[featureIndex].value = Value;
  } else {
    printf("Feature '%s'='%s' does not match configuration file\n", Name, Value);
    printAvailableFeatures();
    usage();
  }
}

// Remotes are listed in full up to this number, otherwise --list does it
#define MAX_REMOTES_IN_HELP 40

/// Print the remotes found, or their number when there are many
void printAvailableConfigFiles() {
  const char *dirs[] = {localpath, globalpath};
  remoteListT list;
  listRemotes(dirs, 2, &list);
  if (list.count == 0)
    printf("No remotes found in %s or %s\n", localpath, globalpath);
  else if (list.count > MAX_REMOTES_IN_HELP)
    printf("%zu remotes available in %s and %s, list them with: %s --list\n", list.count, localpath, globalpath,
           PROGRAMNAME);
  else {
    printf("Available remotes in %s and %s:\n", localpath, globalpath);
    for (size_t i = 0; i < list.count; i++)
      printf("    %s\n", list.names[i]);
  }
  freeRemoteList(&list);
}

/// Print every remote found, one per line, for --list, and exit
void listAllRemotes() {
  const char *dirs[] = {localpath, globalpath};
  remoteListT list;
  listRemotes(dirs, 2, &list);
  size_t count = list.count;
  for (size_t i = 0; i < count; i++)
    printf("%s\n", list.names[i]);
  freeRemoteList(&list);
  exit(count ? EXIT_SUCCESS : EXIT_FAILURE);
}

/// Run the command; see usage()
int main(int argc, char *argv[]) {
  PROGRAMNAME = argv[0];
  int helprequested = false;

  // Initialize installation paths
  initializeDataPaths();

  // Log only offending errors
  log_set_level(LOG_FATAL);

  // Load remote agnostic parameters
  while (1) {
    int option_index = -1;  // getopt_long stores the option index here.
    int c = getopt_long(argc, argv, ":r:v:hlf:t:", long_options, &option_index);

    // detect the end of the options
    if (c == -1)
      break;

    switch (c) {
      case 'r':
        loadConfigfile(optarg);
        break;

      case 'v':
        log_set_level(log_level_int(optarg));
        break;

      case 'h':
        helprequested = true;
        break;

      case 'l':
        listAllRemotes();
        break;

      case 't':
        transmitterOption = optarg;
        break;

      case 'f':
        if (!configfilepath) {
          printf("Missing configfile before feature parameter\n");
          printAvailableConfigFiles();
          usage();
        }
        {
          // Call strtok in sequence; argument evaluation order is unspecified
          const char *name = strtok(optarg, "=");
          const char *value = strtok(NULL, "=");
          if (!name || !value) {
            printf("Feature must be given as NAME=VALUE\n");
            usage();
          }
          insertFeatureValue(name, value);
        }
        break;

      default:
        printf("Unknown argument: %c %s %s\n", c, argv[optind], optarg);
        usage();
    }
  }

  // Print help information
  if (helprequested) {
    if (!configfilepath)
      printAvailableConfigFiles();
    else
      printAvailableFeatures();
    usage();
  }

  // Initialze features if not done already
  if (!configfilepath) {
    printf("Missing configfile setting\n");
    printAvailableConfigFiles();
    usage();
  }

  // Load config file settings
  const char *description = 0;
  int frequency = 0;
  double dutycycle = 0;
  char *symbolString = 0;

  size_t noOfConfigSymbols = getSymboldefinitionsCount();
  symbolDefinition configSymbols[noOfConfigSymbols];

  loadDescription(&description);
  log_info("Configuration '%s' - %s", configfilepath, description ? description : "(no description)");
  loadConfigSymbols(configSymbols);

  // Remotes with a toggle bit send a different code on every other press
  char *stateFile = 0;
  char *remoteId = 0;
  int toggled = 0;
  if (hasToggle()) {
    stateFile = toggleStateFile();
    remoteId = realpath(configfilepath, NULL);
    toggled = readToggleState(stateFile, remoteId ? remoteId : configfilepath);
    log_debug("Toggle state %d from %s", toggled, stateFile ? stateFile : "(none)");
  }
  loadToggledFeaturedCode(requestedFeatures, toggled, &symbolString);
  loadFrequency(&frequency);
  loadDutyCycle(&dutycycle);

  // Declarative checksums
  if (applyConfigChecksums(symbolString)) {
    printf("Invalid checksum in %s\n", configfilepath);
    exit(EXIT_FAILURE);
  }

  log_debug("Transmitting: %s", symbolString);
  // Transmit symbol string
  char pinText[16];
  const char *transmitter = chooseTransmitter(pinText, sizeof(pinText));
  int result = irSlingGeneric(transmitter, frequency, dutycycle, noOfConfigSymbols, configSymbols, symbolString);

  // The device received this press, so the next one toggles
  if (result == 0 && hasToggle())
    writeToggleState(stateFile, remoteId ? remoteId : configfilepath, !toggled);
  free(stateFile);
  free(remoteId);
  free(symbolString);

  return result;
}
