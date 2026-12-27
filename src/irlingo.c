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
#include <errno.h>

#include "irgeneric.h"
#include "log.h"
#include "config.h"

#include "checksum.h"
#include "remotes.h"
#include "state.h"
#include "receiver.h"

/// The values given with --feature, at the index of their feature in the remote
featureT *requestedFeatures = 0;

static char *configfilepath = 0;  // The remote file
static char *globalpath = 0;      // The installed remotes, DATADIR/conf/remotes/
static char *localpath = 0;       // The remotes in the current directory, ./conf/remotes/
static char *userpath = 0;        // The remotes recorded, ~/.config/irlingo/remotes/

static const char *PROGRAMNAME = 0;  // argv[0], for the usage text

static const char *transmitterOption = 0;  // --transmitter
static const char *receiverOption = 0;     // --receiver
static const char *carrierOption = 0;      // --carrier
static const char *sendRawOption = 0;      // --send-raw FREQUENCY
static int receiveOption = 0;              // --receive

// Options without a short form
enum { OPTION_RECEIVE = 256, OPTION_RECEIVER, OPTION_CARRIER, OPTION_SEND_RAW, OPTION_VERSION, OPTION_SSH };

static struct option long_options[] = {/* These options don’t set a flag.
                                          We distinguish them by their indices. */
                                       {"remote", required_argument, 0, 'r'},
                                       {"feature", required_argument, 0, 'f'},
                                       {"verbose", required_argument, 0, 'v'},
                                       {"help", no_argument, 0, 'h'},
                                       {"list", no_argument, 0, 'l'},
                                       {"transmitter", required_argument, 0, 't'},
                                       {"receive", no_argument, 0, OPTION_RECEIVE},
                                       {"receiver", required_argument, 0, OPTION_RECEIVER},
                                       {"carrier", required_argument, 0, OPTION_CARRIER},
                                       {"send-raw", required_argument, 0, OPTION_SEND_RAW},
                                       {"version", no_argument, 0, OPTION_VERSION},
                                       {"ssh", no_argument, 0, OPTION_SSH},
                                       {0, 0, 0, 0}};

void printAvailableConfigFiles();

#define TRANSMITTER_HELP "the LIRC device of the kernel IR driver, e.g. /dev/lirc1"

/// Where to send: --transmitter, else IRLINGO_TRANSMITTER, else NULL for
/// LIRC_DEVICE. A "transmitter" in the remote file is ignored since 4.0, with
/// a warning.
static const char *chooseTransmitter(void) {
  const char *fromRemote = 0;
  unsigned int pin = 0;
  loadDevice(&fromRemote);
  loadOutPin(&pin);
  if (fromRemote || pin)
    fprintf(stderr,
            "Warning: \"transmitter\" in %s is ignored since irlingo 4.0. "
            "Give --transmitter or set IRLINGO_TRANSMITTER, and remove \"transmitter\" from the remote.\n",
            configfilepath);
  if (transmitterOption)
    return transmitterOption;
  const char *environment = getenv("IRLINGO_TRANSMITTER");
  if (environment && *environment)
    return environment;
  return 0;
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
  printf("            --send-raw FREQUENCY DURATIONS [--transmitter, -t TRANSMITTER]\n");
  printf("            --receive [--receiver RECEIVER] [--carrier RECEIVER]\n");
  printf("            --record MANUFACTURER/NAME --feature NAME=VALUES... [--receiver RECEIVER]\n");
  printf("            --identify [--receiver RECEIVER]\n");
  printf("            --share MANUFACTURER/NAME\n");
  printf("            --serve [--port PORT]\n");
  printf("            --fingerprint\n");
  printf("            --device, -d DEVICE (with --remote, --send-raw, --receive, --record, --identify)\n");
  printf("            --discover | --add-device NAME URL | --devices | --remove-device NAME\n");
  printf("\nREMOTE is a remote name from --list, e.g. sony/RM-ED011, a file name\n");
  printf("that is unique among the remotes, e.g. RM-ED011, or a path to a JSON file.\n");
  printf("\nTRANSMITTER is where to send, default %s, or set IRLINGO_TRANSMITTER:\n", LIRC_DEVICE);
  printf("%s\n", TRANSMITTER_HELP);
  printf("\nDURATIONS are the marks and spaces of a code in microseconds, mark first,\n");
  printf("separated by commas, e.g. 9000,-4500,560,-560,560: --send-raw sends them\n");
  printf("with the carrier FREQUENCY in Hz.\n");
  printf("\n--receive prints every code received, one JSON line each, until stopped.\n");
  printf("RECEIVER is the LIRC device of the kernel IR receiver (gpio-ir), by default\n");
  printf("every one found; --carrier names a TSMP learning receiver, which measures\n");
  printf("the carrier (found by itself when there are several receivers).\n");
  printf("\nDEVICE is an emitter and receiver on the network: a Raspberry Pi with\n");
  printf("irlingo --serve or SSH, or an ESPHome device, named with --add-device, e.g.\n");
  printf("--add-device stue serve://irlingo-pi4.local, or esphome://HOST, ssh://USER@HOST.\n");
  printf("\nexamples:   %s --help\n", PROGRAMNAME);
  printf("            %s --list\n", PROGRAMNAME);
  printf("            %s --remote hvac_panasonic --help\n", PROGRAMNAME);
  printf("            %s --remote hvac_panasonic --feature temperature=21\n", PROGRAMNAME);
  printf("            %s --remote sony/RM-ED011 --feature key=KEY_POWER\n", PROGRAMNAME);
  printf("            %s --send-raw 38000 9000,-4500,560,-560,560\n", PROGRAMNAME);
  printf("            %s --receive\n", PROGRAMNAME);
  printf("            %s --record generic/my_tv --feature key=KEY_POWER,KEY_MUTE\n", PROGRAMNAME);
  printf("            %s --identify\n", PROGRAMNAME);
  printf("            %s --device esphome://ir-blaster.local --remote sony/RM-ED011 -f key=KEY_POWER\n", PROGRAMNAME);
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

  // The remotes irlingo --record writes: $XDG_CONFIG_HOME/irlingo/remotes/,
  // by default ~/.config/irlingo/remotes/
  const char *config = getenv("XDG_CONFIG_HOME");
  const char *home = getenv("HOME");
  const char *usersubpath = "/irlingo/remotes/";
  if (config && *config) {
    userpath = malloc(strlen(config) + strlen(usersubpath) + 1);
    strcpy(userpath, config);
  } else {
    if (!home)
      home = "/";
    userpath = malloc(strlen(home) + strlen("/.config") + strlen(usersubpath) + 1);
    strcpy(userpath, home);
    strcat(userpath, "/.config");
  }
  strcat(userpath, usersubpath);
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
    const char *dirs[] = {localpath, userpath, globalpath};
    remoteListT matches;
    size_t found = findRemote(dirs, 3, configfile, &configfilepath, &matches);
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
  const char *dirs[] = {localpath, userpath, globalpath};
  remoteListT list;
  listRemotes(dirs, 3, &list);
  if (list.count == 0)
    printf("No remotes found in %s, %s or %s\n", localpath, userpath, globalpath);
  else if (list.count > MAX_REMOTES_IN_HELP)
    printf("%zu remotes available in %s, %s and %s, list them with: %s --list\n", list.count, localpath, userpath,
           globalpath, PROGRAMNAME);
  else {
    printf("Available remotes in %s, %s and %s:\n", localpath, userpath, globalpath);
    for (size_t i = 0; i < list.count; i++)
      printf("    %s\n", list.names[i]);
  }
  freeRemoteList(&list);
}

/// Print every remote found, one per line, for --list, and exit
void listAllRemotes() {
  const char *dirs[] = {localpath, userpath, globalpath};
  remoteListT list;
  listRemotes(dirs, 3, &list);
  size_t count = list.count;
  for (size_t i = 0; i < count; i++)
    printf("%s\n", list.names[i]);
  freeRemoteList(&list);
  exit(count ? EXIT_SUCCESS : EXIT_FAILURE);
}

/// Send DURATIONS with the carrier FREQUENCY, for --send-raw. Signs are
/// ignored: durations alternate between marks and spaces, mark first, and a
/// trailing space is dropped. Returns the exit status.
static int sendRaw(const char *frequencyText, const char *durationsText) {
  char *end = 0;
  errno = 0;
  long frequency = strtol(frequencyText, &end, 10);
  if (errno || end == frequencyText || *end || frequency < 1000 || frequency > 1000000) {
    printf("--send-raw takes the carrier frequency in Hz, 1000 to 1000000, not '%s'\n", frequencyText);
    return EXIT_FAILURE;
  }
  if (!durationsText) {
    printf("--send-raw needs the durations after the frequency, e.g. --send-raw 38000 9000,-4500,560\n");
    return EXIT_FAILURE;
  }

  unsigned int buffer[MAX_PULSE_VALUES];
  size_t count = 0;
  const char *p = durationsText;
  while (*p) {
    while (*p == ',' || *p == ' ' || *p == '\n' || *p == '\t')
      p++;
    if (!*p)
      break;
    errno = 0;
    long value = strtol(p, &end, 10);
    if (end == p || errno || value == 0 || value > 1000000 || value < -1000000 ||
        (*end && *end != ',' && *end != ' ' && *end != '\n' && *end != '\t')) {
      printf("--send-raw takes durations in microseconds separated by commas, not '%s'\n", durationsText);
      return EXIT_FAILURE;
    }
    if (count == MAX_PULSE_VALUES) {
      printf("--send-raw takes at most %d durations\n", MAX_PULSE_VALUES);
      return EXIT_FAILURE;
    }
    buffer[count++] = value < 0 ? -value : value;
    p = end;
  }
  if (count % 2 == 0 && count)
    count--;  // the kernel driver takes a mark last
  if (!count) {
    printf("--send-raw needs at least one duration\n");
    return EXIT_FAILURE;
  }
  log_debug("Transmitting %zu durations at %ld Hz", count, frequency);
  return irSendPulses(chooseTransmitter(), (int) frequency, 0.5, buffer, count);
}

/// Print a received code as a JSON line, for --receive
static int printReceived(const irReceivedT *code, void *context) {
  (void) context;
  printf("{\"timings\": [");
  for (size_t i = 0; i < code->count; i++)
    printf(i ? ", %d" : "%d", (int) code->timings[i]);
  printf("]");
  if (code->hasCarrier) {
    printf(", \"measured_frequency\": %.0f", code->frequency);
    if (code->dutyCycle > 0)
      printf(", \"measured_dutycycle\": %.2f", code->dutyCycle);
  }
  if (code->truncated)
    printf(", \"truncated\": true");
  printf("}\n");
  fflush(stdout);
  return ferror(stdout) != 0;
}

/// Print every code received until stopped, for --receive. Returns the exit
/// status.
static int receive(void) {
  char found[IR_MAX_RECEIVERS][64];
  const char *names[IR_MAX_RECEIVERS];
  size_t count = 0;
  int carrier = -1;
  if (receiverOption)
    names[count++] = receiverOption;
  else {
    size_t n = irFindReceivers("/dev/lirc", found, IR_MAX_RECEIVERS - 1);
    for (size_t i = 0; i < n; i++)
      if (!carrierOption || strcmp(found[i], carrierOption))
        names[count++] = found[i];
  }
  if (carrierOption) {
    if (receiverOption && !strcmp(receiverOption, carrierOption))
      count = 0;
    carrier = (int) count;
    names[count++] = carrierOption;
  }
  if (!count) {
    printf("No IR receiver found: enable the kernel IR receiver by adding 'dtoverlay=gpio-ir,gpio_pin=18' (the\n"
           "receiver's pin) to /boot/firmware/config.txt and reboot, or give it with --receiver\n");
    return EXIT_FAILURE;
  }

  int fds[IR_MAX_RECEIVERS];
  int result = EXIT_SUCCESS;
  size_t opened = 0;
  for (; opened < count; opened++) {
    fds[opened] = irOpenReceiver(names[opened]);
    if (fds[opened] < 0) {
      result = EXIT_FAILURE;
      break;
    }
  }
  if (result == EXIT_SUCCESS) {
    fprintf(stderr, "Receiving from");
    for (size_t i = 0; i < count; i++)
      fprintf(stderr, " %s%s", names[i], (int) i == carrier ? " (carrier)" : "");
    fprintf(stderr, "; press the remote's keys, Ctrl+C to stop\n");
    result =
        irReceiveWatching(fds, names, count, carrier, printReceived, 0, STDOUT_FILENO) ? EXIT_FAILURE : EXIT_SUCCESS;
  }
  for (size_t i = 0; i < opened; i++)
    close(fds[i]);
  return result;
}

/// The options the Python helper (tools/irlingo_cli.py) handles: recording,
/// identifying, sharing and serving, and the emitters and receivers of
/// other devices on the network
static const char *const HELPER_OPTIONS[] = {
    "--record",  "--identify",      "--share",    "--serve", "--fingerprint", "--device", "--add-device",
    "--devices", "--remove-device", "--discover", "-d"};

/// Hand the helper's options over to it, if one of them is given; returns
/// otherwise, or when the helper cannot be run
static int runHelper(int argc, char *argv[]) {
  int found = 0;
  for (int i = 1; i < argc; i++)
    for (size_t o = 0; o < sizeof(HELPER_OPTIONS) / sizeof(*HELPER_OPTIONS); o++) {
      size_t length = strlen(HELPER_OPTIONS[o]);
      if (!strncmp(argv[i], HELPER_OPTIONS[o], length) && (!argv[i][length] || argv[i][length] == '='))
        found = 1;
    }
  if (!found)
    return 0;

  const char *helper = getenv("IRLINGO_HELPER");
  if (!helper || !*helper)
    helper = HELPER;
  char *self = realpath("/proc/self/exe", NULL);
  setenv("IRLINGO", self ? self : argv[0], 1);
  setenv("IRLINGO_DATADIR", DATADIR, 0);
  free(self);

  char **args = calloc(argc + 2, sizeof(char *));
  args[0] = "python3";
  args[1] = (char *) helper;
  for (int i = 1; i < argc; i++)
    args[i + 1] = argv[i];
  execvp(args[0], args);
  printf("irlingo %s needs Python 3 (sudo apt install python3): %s\n", argv[1], strerror(errno));
  free(args);
  return 1;
}

/// Whether text is a LIRC device name, /dev/lirc0 to /dev/lirc99
static int isLircDevice(const char *text) {
  if (strncmp(text, "/dev/lirc", 9) || !text[9])
    return 0;
  for (const char *p = text + 9; *p; p++)
    if (*p < '0' || *p > '9' || p - text > 10)
      return 0;
  return 1;
}

/// Whether every character of text is in allowed
static int onlyOf(const char *text, const char *allowed) { return *text && strspn(text, allowed) == strlen(text); }

#define MAX_SSH_ARGS 8

/// For --ssh, the forced command of an SSH key in authorized_keys: run the
/// command the client asked for (SSH_ORIGINAL_COMMAND) only when it is
/// irlingo --version, --send-raw or --receive, so the key can do nothing else
/// on the Pi. Returns the exit status, or does not return.
static int sshCommand(void) {
  const char *original = getenv("SSH_ORIGINAL_COMMAND");
  if (!original || strlen(original) > 16384) {
    fprintf(stderr, "irlingo --ssh runs the command an SSH client asks for, from SSH_ORIGINAL_COMMAND\n");
    return EXIT_FAILURE;
  }
  char *copy = strdup(original);
  char *args[MAX_SSH_ARGS + 2];
  int count = 0;
  int allowed = 1;
  for (char *word = strtok(copy, " \t"); word; word = strtok(NULL, " \t")) {
    if (count == MAX_SSH_ARGS) {
      allowed = 0;
      break;
    }
    args[count++] = word;
  }
  args[count] = 0;

  // irlingo --version | --send-raw FREQUENCY DURATIONS [--transmitter DEV] |
  // --receive [--receiver DEV] [--carrier DEV]
  if (count < 2 || strcmp(args[0], "irlingo"))
    allowed = 0;
  else if (!strcmp(args[1], "--version"))
    allowed = allowed && count == 2;
  else if (!strcmp(args[1], "--send-raw")) {
    allowed = allowed && (count == 4 || count == 6) && onlyOf(args[2], "0123456789") && onlyOf(args[3], "0123456789,-");
    if (allowed && count == 6)
      allowed = !strcmp(args[4], "--transmitter") && isLircDevice(args[5]);
  } else if (!strcmp(args[1], "--receive")) {
    for (int i = 2; allowed && i < count; i += 2)
      allowed = i + 1 < count && (!strcmp(args[i], "--receiver") || !strcmp(args[i], "--carrier")) &&
                isLircDevice(args[i + 1]);
  } else
    allowed = 0;

  if (!allowed) {
    fprintf(stderr, "irlingo --ssh: not allowed: %s\n", original);
    free(copy);
    return EXIT_FAILURE;
  }
  execv("/proc/self/exe", args);
  fprintf(stderr, "irlingo --ssh: %s\n", strerror(errno));
  free(copy);
  return EXIT_FAILURE;
}

/// Run the command; see usage()
int main(int argc, char *argv[]) {
  PROGRAMNAME = argv[0];
  if (runHelper(argc, argv))
    return EXIT_FAILURE;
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

      case OPTION_RECEIVE:
        receiveOption = 1;
        break;

      case OPTION_RECEIVER:
        receiverOption = optarg;
        break;

      case OPTION_CARRIER:
        carrierOption = optarg;
        break;

      case OPTION_SEND_RAW:
        sendRawOption = optarg;
        break;

      case OPTION_VERSION:
        printf("irlingo %s\n", VERSION);
        return EXIT_SUCCESS;

      case OPTION_SSH:
        return sshCommand();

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

  if (sendRawOption)
    return sendRaw(sendRawOption, optind < argc ? argv[optind] : 0);
  if (receiveOption)
    return receive();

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
  const char *transmitter = chooseTransmitter();
  int result = irSlingGeneric(transmitter, frequency, dutycycle, noOfConfigSymbols, configSymbols, symbolString);

  // The device received this press, so the next one toggles
  if (result == 0 && hasToggle())
    writeToggleState(stateFile, remoteId ? remoteId : configfilepath, !toggled);
  free(stateFile);
  free(remoteId);
  free(symbolString);

  return result;
}
