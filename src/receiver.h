#ifndef RECEIVER_H
#define RECEIVER_H

/// @file
/// Receiving through the kernel IR receiver driver, e.g. `dtoverlay=gpio-ir`,
/// as a LIRC device in mode2: the marks and spaces of the codes an ordinary
/// (demodulating) receiver passes on, and the carrier from a TSMP learning
/// receiver on a second device, which passes on every carrier cycle.
///
/// A transmission is what a device received up to 40 ms of silence, as
/// irlingo's ESPHome firmware receives it: a code, its repeats, or an air
/// conditioner's frames. Splitting it into codes is left to the caller, as
/// Home Assistant's receivers leave it to the integration.
/// @ingroup linux

#include <stddef.h>
#include <stdint.h>

/// @addtogroup linux
/// @{

// Silence that ends a transmission, in microseconds
#define IR_IDLE_US 40000

// Most marks and spaces kept of a transmission; later ones are dropped
#define IR_MAX_TIMINGS 2048

// Most carrier cycles kept of a transmission, the first ones
#define IR_MAX_CYCLES 4096

// A carrier cycle is a pulse and the space after it shorter than this (µs),
// i.e. a carrier above 10 kHz, as irlingo's ESP32 firmware counts them
#define IR_MAX_CYCLE_US 100

// Fewest carrier cycles that make a measurement
#define IR_MIN_CYCLES 20
/// A learning receiver's mark at least this long (µs) may have been cut
/// short by the kernel, whose FIFO holds 512 edges: about 6.7 ms at 38 kHz
#define IR_LONG_MARK_US 6000
/// A pause (µs) after which an ordinary receiver's noise may be followed by
/// the code itself, in one transmission
#define IR_NOISE_PAUSE_US 10000
/// Seconds a learning receiver's code witnesses the ordinary receivers'
/// codes: a press, its repeats, and the kernel's delays
#define IR_WITNESS_S 0.3

// What Linux loses of each carrier cycle of a TSMP on gpio-ir (ns): every
// duration is cut to whole µs, and the falling edge's interrupt comes later
// than the rising one's. Measured on a Raspberry Pi 4 with a TSMP58000
// against the same receiver on an ESP32 (RMT): a Sony remote 42.15 instead of
// 39.80 kHz, duty 0.37 instead of 0.39, and two 40 kHz emitters 42.4 kHz
#define IR_CYCLE_ON_LOSS_NS 1000
#define IR_CYCLE_OFF_LOSS_NS 400

// Most receivers read at the same time
#define IR_MAX_RECEIVERS 8

/// What one device received up to a silence
typedef struct {
  int32_t timings[IR_MAX_TIMINGS];      ///< marks positive, spaces negative, in µs
  size_t count;                         ///< entries in timings
  int truncated;                        ///< whether timings were dropped
  uint16_t cycleOn[IR_MAX_CYCLES];      ///< the pulse of each carrier cycle, µs
  uint16_t cyclePeriod[IR_MAX_CYCLES];  ///< pulse and space of each cycle, µs
  size_t cycles;                        ///< entries in cycleOn and cyclePeriod
  size_t pulses;                        ///< pulses received in all
  uint32_t pendingPulse;                ///< the last pulse, until its space comes
  uint32_t lostNs;                      ///< what the kernel lost of the cycles, not yet added back
  uint32_t reportedFrequency;           ///< carrier the driver measured itself (Hz), 0 if none
} irTransmissionT;

/// Start an empty transmission
void irTransmissionReset(irTransmissionT *t);

/// Add one mode2 value read from a LIRC device (LIRC_MODE2_PULSE, _SPACE,
/// _FREQUENCY, _TIMEOUT or _OVERFLOW with its value).
/// @return 1 when it ends the transmission (a long space, a timeout or an
///         overflow) and the transmission has something, else 0
int irTransmissionAdd(irTransmissionT *t, uint32_t mode2);

/// Whether anything was received
int irTransmissionStarted(const irTransmissionT *t);

/// Whether the transmission comes from a learning receiver: mostly carrier
/// cycles
int irTransmissionIsCarrier(const irTransmissionT *t);

/// The carrier of a learning receiver's transmission: cycles more than 30 %
/// off the median period are dropped (a missed or late edge), the rest
/// averaged.
/// @return 1 and frequency (Hz) and dutyCycle (0 to 1), or 0 when there are
///         too few cycles
int irMeasureCarrier(const irTransmissionT *t, double *frequency, double *dutyCycle);

/// A received code, given to irReceive()'s callback
typedef struct {
  const int32_t *timings;  ///< marks positive, spaces negative, in µs
  size_t count;            ///< entries in timings
  int truncated;           ///< whether timings were dropped
  int hasCarrier;          ///< whether frequency and dutyCycle were measured
  double frequency;        ///< carrier frequency, Hz
  double dutyCycle;        ///< carrier duty cycle, 0 to 1
  const char *device;      ///< the device that received the code
} irReceivedT;

/// Called for every code received; return nonzero to stop receiving
typedef int (*irReceivedCallback)(const irReceivedT *code, void *context);

/// Open a LIRC device for receiving in mode2, and switch on its own carrier
/// measurement where it has one.
/// @return the file descriptor, or -1 (logged)
int irOpenReceiver(const char *device);

/// Find the LIRC devices that can receive, prefix0 to prefix31, e.g.
/// /dev/lirc0 to /dev/lirc31 for "/dev/lirc".
/// @return how many were written to paths, at most max
size_t irFindReceivers(const char *prefix, char paths[][64], size_t max);

/// Read the receivers until the callback asks to stop or every device has
/// ended (a regular file in tests). A transmission is complete when all
/// devices were silent for IR_IDLE_US; then each code from an ordinary
/// receiver is given to the callback, with the carrier of a learning
/// receiver's transmission at the same time, if any. With only a learning
/// receiver, its carrier cycles make the marks, so it gives the code too.
/// @param fds       the open devices
/// @param names     their names, for messages and irReceivedT.device
/// @param count     the number of devices
/// @param carrier   the index of the learning receiver, or -1 to recognise it
///                  by what it receives
/// @param callback  called with every code received
/// @param context   passed to the callback
/// @return 0, or 1 on a read error (logged)
int irReceive(const int *fds, const char *const *names, size_t count, int carrier, irReceivedCallback callback,
              void *context);

/// irReceive(), stopping also when watch, e.g. the output the codes are
/// written to, is closed at the other end: a pipe or socket whose reader went
/// away, such as Home Assistant's SSH connection.
/// @param fds       the open devices
/// @param names     their names, for messages and irReceivedT.device
/// @param count     the number of devices
/// @param carrier   the index of the learning receiver, or -1 to recognise it
///                  by what it receives
/// @param callback  called with every code received
/// @param context   passed to the callback
/// @param watch     the file descriptor to watch, or -1 for none
/// @return as irReceive()
int irReceiveWatching(const int *fds, const char *const *names, size_t count, int carrier, irReceivedCallback callback,
                      void *context, int watch);

/// @}

#endif
