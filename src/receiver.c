/// @file
/// Receiving through the kernel IR receiver driver, see receiver.h.
/// @ingroup linux

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
#include <linux/lirc.h>
#include "log.h"
#include "receiver.h"

// The GPIO pin irlingo's docs wire the IR receiver to (the ANAVI pHAT's)
#define DEFAULT_RECEIVER_PIN 18

void irTransmissionReset(irTransmissionT *t) {
  t->count = 0;
  t->truncated = 0;
  t->cycles = 0;
  t->pulses = 0;
  t->pendingPulse = 0;
  t->lostNs = 0;
  t->reportedFrequency = 0;
}

/// Add a mark (positive) or a space (negative) to the timings, merged with the
/// last one when that is of the same kind
static void addTiming(irTransmissionT *t, int32_t value) {
  if (t->count && (t->timings[t->count - 1] > 0) == (value > 0)) {
    int64_t sum = (int64_t) t->timings[t->count - 1] + value;
    t->timings[t->count - 1] = sum > INT32_MAX ? INT32_MAX : (sum < -INT32_MAX ? -INT32_MAX : (int32_t) sum);
  } else if (t->count < IR_MAX_TIMINGS)
    t->timings[t->count++] = value;
  else
    t->truncated = 1;
}

/// A duration from the driver as a timing, at most INT32_MAX
static int32_t duration(uint32_t value) { return value > INT32_MAX ? INT32_MAX : (int32_t) value; }

int irTransmissionAdd(irTransmissionT *t, uint32_t mode2) {
  uint32_t value = LIRC_VALUE(mode2);
  switch (LIRC_MODE2(mode2)) {
    case LIRC_MODE2_PULSE:
      if (!value)
        return 0;
      t->pulses++;
      t->pendingPulse = value;
      addTiming(t, duration(value));
      return 0;

    case LIRC_MODE2_SPACE:
      if (!t->count)
        return 0;  // silence before the transmission
      if (value >= IR_IDLE_US) {
        t->pendingPulse = 0;
        return 1;
      }
      if (value < IR_MAX_CYCLE_US && t->pendingPulse) {
        // A carrier cycle of a learning receiver: the space belongs to the
        // mark, which lasts as long as the carrier
        if (t->pendingPulse + value < IR_MAX_CYCLE_US && t->cycles < IR_MAX_CYCLES) {
          t->cycleOn[t->cycles] = t->pendingPulse;
          t->cyclePeriod[t->cycles] = t->pendingPulse + value;
          t->cycles++;
        }
        t->pendingPulse = 0;
        // with what the kernel lost of the cycle, in whole µs
        t->lostNs += IR_CYCLE_ON_LOSS_NS + IR_CYCLE_OFF_LOSS_NS;
        addTiming(t, duration(value) + (int32_t) (t->lostNs / 1000));
        t->lostNs %= 1000;
        return 0;
      }
      t->pendingPulse = 0;
      addTiming(t, -duration(value));
      return 0;

    case LIRC_MODE2_FREQUENCY:
      t->reportedFrequency = value;
      return 0;

    case LIRC_MODE2_TIMEOUT:
      // A driver's timeout shorter than ours (gpio-ir: 12.7 ms) is not the
      // end: the kernel reports the whole silence as a space before the
      // next mark, e.g. between a Sony remote's frames, 26 ms apart
      if (value < IR_IDLE_US)
        return 0;
      t->pendingPulse = 0;
      return t->count > 0;
#ifdef LIRC_MODE2_OVERFLOW
    case LIRC_MODE2_OVERFLOW:
      t->pendingPulse = 0;
      return t->count > 0;
#endif

    default:
      return 0;
  }
}

int irTransmissionStarted(const irTransmissionT *t) { return t->count > 0; }

int irTransmissionIsCarrier(const irTransmissionT *t) {
  return t->cycles >= IR_MIN_CYCLES && 2 * t->cycles >= t->pulses;
}

static int compareCycles(const void *a, const void *b) {
  return (int) *(const uint16_t *) a - (int) *(const uint16_t *) b;
}

int irMeasureCarrier(const irTransmissionT *t, double *frequency, double *dutyCycle) {
  if (t->cycles >= IR_MIN_CYCLES) {
    uint16_t sorted[IR_MAX_CYCLES];
    memcpy(sorted, t->cyclePeriod, t->cycles * sizeof(sorted[0]));
    qsort(sorted, t->cycles, sizeof(sorted[0]), compareCycles);
    double median = sorted[t->cycles / 2];

    uint64_t period = 0, on = 0;
    size_t kept = 0;
    for (size_t i = 0; i < t->cycles; i++) {
      if (t->cyclePeriod[i] < 0.7 * median || t->cyclePeriod[i] > 1.3 * median)
        continue;
      period += t->cyclePeriod[i];
      on += t->cycleOn[i];
      kept++;
    }
    if (kept >= IR_MIN_CYCLES) {
      // What the kernel lost of each cycle, added back
      double onTotal = on + kept * IR_CYCLE_ON_LOSS_NS / 1000.0;
      double periodTotal = period + kept * (IR_CYCLE_ON_LOSS_NS + IR_CYCLE_OFF_LOSS_NS) / 1000.0;
      *frequency = 1000000.0 * kept / periodTotal;
      *dutyCycle = onTotal / periodTotal;
      log_debug("Carrier %.0f Hz, duty cycle %.2f, from %zu of %zu cycles", *frequency, *dutyCycle, kept, t->cycles);
      return 1;
    }
  }
  if (t->reportedFrequency) {
    *frequency = t->reportedFrequency;
    *dutyCycle = 0;  // not measured
    return 1;
  }
  return 0;
}

int irOpenReceiver(const char *device) {
  int fd = open(device, O_RDONLY | O_NONBLOCK);
  if (fd < 0) {
    int openError = errno;
    log_fatal("Cannot open %s: %s", device, strerror(openError));
    if (openError == ENOENT)
      log_fatal("Enable the kernel IR receiver by adding 'dtoverlay=gpio-ir,gpio_pin=%d' (the receiver's pin) "
                "to /boot/firmware/config.txt and reboot",
                DEFAULT_RECEIVER_PIN);
    else if (openError == EACCES)
      log_fatal("Run irlingo with sudo or add your user to the group owning %s", device);
    return -1;
  }

  uint32_t features = 0;
  if (ioctl(fd, LIRC_GET_FEATURES, &features) || !(features & LIRC_CAN_REC_MODE2)) {
    log_fatal("%s cannot receive; the receiver (gpio-ir) may be another /dev/lircN, see "
              "ir-ctl --features --device=/dev/lircN, and give it with --receiver",
              device);
    close(fd);
    return -1;
  }
  uint32_t mode = LIRC_MODE_MODE2;
  if (ioctl(fd, LIRC_SET_REC_MODE, &mode)) {
    log_fatal("LIRC_SET_REC_MODE: %s", strerror(errno));
    close(fd);
    return -1;
  }
  // The driver's silence that ends a transmission, as ours, where it can be set
  uint32_t timeout = IR_IDLE_US;
  if (ioctl(fd, LIRC_SET_REC_TIMEOUT, &timeout))
    log_debug("%s keeps its own timeout: %s", device, strerror(errno));
  if (features & LIRC_CAN_MEASURE_CARRIER) {
    uint32_t on = 1;
    if (ioctl(fd, LIRC_SET_MEASURE_CARRIER_MODE, &on))
      log_warn("%s cannot switch on its carrier measurement: %s", device, strerror(errno));
  }
  log_debug("Receiving from %s", device);
  return fd;
}

size_t irFindReceivers(const char *prefix, char paths[][64], size_t max) {
  size_t found = 0;
  for (int i = 0; i < 32 && found < max; i++) {
    char path[64];
    snprintf(path, sizeof(path), "%s%d", prefix, i);
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0)
      continue;
    uint32_t features = 0;
    if (!ioctl(fd, LIRC_GET_FEATURES, &features) && (features & LIRC_CAN_REC_MODE2))
      strcpy(paths[found++], path);
    close(fd);
  }
  return found;
}

/// Whether an ordinary receiver's mark is the learning receiver's: alike
/// within a quarter, or both long, since the kernel cuts a learning
/// receiver's marks over about 6.7 ms short (its FIFO holds 512 edges)
static int sameMark(int32_t ordinary, int32_t learning) {
  if (learning >= IR_LONG_MARK_US)
    return ordinary >= IR_LONG_MARK_US;
  return 4 * labs((long) ordinary - learning) <= learning;
}

/// Fit an ordinary receiver's code to the learning receiver's, which got the
/// same press without the ordinary one's noise: noise before a pause is cut
/// off. Returns 0 when no part of it begins as the learning receiver's code
/// does: it is noise.
static int fitToLearning(irTransmissionT *ordinary, const irTransmissionT *learning) {
  if (!learning->count || learning->timings[0] <= 0)
    return 1;
  for (size_t i = 0; i < ordinary->count; i += 2) {
    if (i && -ordinary->timings[i - 1] < IR_NOISE_PAUSE_US)
      continue;  // a mark within the code, not after a pause
    if (ordinary->timings[i] > 0 && sameMark(ordinary->timings[i], learning->timings[0])) {
      if (i) {
        memmove(ordinary->timings, ordinary->timings + i, (ordinary->count - i) * sizeof(ordinary->timings[0]));
        ordinary->count -= i;
      }
      return 1;
    }
  }
  return 0;
}

/// The state of irReceive()
typedef struct {
  const char *const *names;
  size_t count;
  int carrier;
  irTransmissionT *current;  // being received, one per device
  irTransmissionT *done;     // complete, waiting for the other devices
  int *hasDone;
  irReceivedCallback callback;
  void *context;
  int warned;
  irTransmissionT *witness;  // the learning receiver's first code of a press
  double witnessAt;          // when it last received one, s; 0 for never
} receiveT;

/// Monotonic time, in seconds
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return (double) t.tv_sec + t.tv_nsec / 1e9;
}

/// Give the complete transmission to the callback, with the carrier: an
/// ordinary receiver's, the longest when several received it, or, with only a
/// learning receiver, its own demodulated one. Returns the callback's result.
///
/// With several receivers, a code only one of them got is noise and is
/// dropped: a remote reaches every receiver, while e.g. a pHAT's receiver
/// picks up bursts of light and interference the TSMP beside it doesn't.
static int deliver(receiveT *r) {
  double t = now();
  // With several receivers, a learning receiver's codes are the witness of a
  // press: kept, the first of a press, since the kernel may split its codes
  if (r->count > 1)
    for (size_t i = 0; i < r->count; i++)
      if (r->hasDone[i] && ((int) i == r->carrier || irTransmissionIsCarrier(&r->done[i]))) {
        if (!r->witnessAt || t - r->witnessAt > IR_WITNESS_S)
          memcpy(r->witness, &r->done[i], sizeof(irTransmissionT));
        r->witnessAt = t;
        r->hasDone[i] = 0;
        irTransmissionReset(&r->done[i]);
      }

  // Of the ordinary receivers that received the code, the one that got most
  // of it: e.g. a pHAT's receiver and a second one beside it get the same
  int ordinary = -1;
  size_t got = 0;
  for (size_t i = 0; i < r->count; i++)
    if (r->hasDone[i]) {
      got++;
      if (ordinary < 0 || r->done[i].count > r->done[ordinary].count)
        ordinary = (int) i;
    }
  if (ordinary < 0)
    return 0;  // only the witness

  irReceivedT code = {0};
  int witnessed = r->witnessAt && t - r->witnessAt <= IR_WITNESS_S;
  if (witnessed) {
    // The code must begin as the witness does: what doesn't is noise
    if (!fitToLearning(&r->done[ordinary], r->witness)) {
      log_debug("Dropped %s's code, unlike the learning receiver's: noise", r->names[ordinary]);
      for (size_t i = 0; i < r->count; i++) {
        r->hasDone[i] = 0;
        irTransmissionReset(&r->done[i]);
      }
      return 0;
    }
    code.hasCarrier = irMeasureCarrier(r->witness, &code.frequency, &code.dutyCycle);
  } else if (r->count > 1 && got == 1) {
    // A remote reaches every receiver; this one alone got noise
    if (!r->warned)
      log_info("Dropped a code only %s received, as noise; a remote reaches every receiver (--receiver uses one)",
               r->names[ordinary]);
    r->warned = 1;
    r->hasDone[ordinary] = 0;
    irTransmissionReset(&r->done[ordinary]);
    return 0;
  } else if (r->count == 1 && irTransmissionIsCarrier(&r->done[ordinary]))
    code.hasCarrier = irMeasureCarrier(&r->done[ordinary], &code.frequency, &code.dutyCycle);

  int stop = 0;
  for (size_t i = 0; i < r->count && !stop; i++) {
    if (!r->hasDone[i])
      continue;
    irTransmissionT *got = &r->done[i];
    if ((int) i != ordinary)
      continue;  // the code comes from that ordinary receiver
    size_t count = got->count;
    if (count && got->timings[count - 1] < 0)
      count--;  // a trailing space
    code.timings = got->timings;
    code.count = count;
    code.truncated = got->truncated;
    code.device = r->names[i];
    stop = r->callback(&code, r->context);
  }
  for (size_t i = 0; i < r->count; i++) {
    r->hasDone[i] = 0;
    irTransmissionReset(&r->done[i]);
  }
  return stop;
}

/// End every transmission in progress and deliver them
static int flush(receiveT *r) {
  int any = 0;
  for (size_t i = 0; i < r->count; i++) {
    // A device with a transmission waiting keeps its new one for the next
    // delivery
    if (irTransmissionStarted(&r->current[i]) && !r->hasDone[i]) {
      memcpy(&r->done[i], &r->current[i], sizeof(irTransmissionT));
      r->hasDone[i] = 1;
      irTransmissionReset(&r->current[i]);
    }
    any |= r->hasDone[i];
  }
  return any ? deliver(r) : 0;
}

int irReceive(const int *fds, const char *const *names, size_t count, int carrier, irReceivedCallback callback,
              void *context) {
  return irReceiveWatching(fds, names, count, carrier, callback, context, -1);
}

int irReceiveWatching(const int *fds, const char *const *names, size_t count, int carrier, irReceivedCallback callback,
                      void *context, int watch) {
  if (count > IR_MAX_RECEIVERS)
    count = IR_MAX_RECEIVERS;
  receiveT r = {names,
                count,
                carrier,
                calloc(count, sizeof(irTransmissionT)),
                calloc(count, sizeof(irTransmissionT)),
                calloc(count, sizeof(int)),
                callback,
                context,
                0,
                calloc(1, sizeof(irTransmissionT)),
                0};
  int ended[IR_MAX_RECEIVERS] = {0};
  int result = 0, stop = 0;
  if (!r.current || !r.done || !r.hasDone || !r.witness) {
    log_fatal("Out of memory");
    result = 1;
    goto cleanup;
  }
  for (size_t i = 0; i < count; i++) {
    irTransmissionReset(&r.current[i]);
    irTransmissionReset(&r.done[i]);
  }

  while (!stop) {
    struct pollfd pfds[IR_MAX_RECEIVERS + 1];
    size_t index[IR_MAX_RECEIVERS];
    size_t open = 0;
    int pending = 0;
    for (size_t i = 0; i < count; i++) {
      pending |= irTransmissionStarted(&r.current[i]) || r.hasDone[i];
      if (!ended[i]) {
        pfds[open] = (struct pollfd) {fds[i], POLLIN, 0};
        index[open++] = i;
      }
    }
    if (!open) {
      flush(&r);
      flush(&r);  // transmissions that waited for a delivery
      break;
    }

    if (watch >= 0)
      pfds[open] = (struct pollfd) {watch, 0, 0};  // only its errors and hangups
    int ready = poll(pfds, open + (watch >= 0), pending ? IR_IDLE_US / 1000 : -1);
    if (ready < 0) {
      if (errno == EINTR)
        continue;
      log_fatal("poll: %s", strerror(errno));
      result = 1;
      break;
    }
    if (!ready) {
      stop = flush(&r);
      continue;
    }
    if (watch >= 0 && pfds[open].revents & (POLLERR | POLLHUP)) {
      log_info("The reader of the codes went away");
      break;
    }

    for (size_t p = 0; p < open && !stop; p++) {
      if (!(pfds[p].revents & (POLLIN | POLLHUP | POLLERR)))
        continue;
      size_t i = index[p];
      uint32_t buffer[512];
      ssize_t got = read(fds[i], buffer, sizeof(buffer));
      if (got < 0) {
        if (errno == EAGAIN || errno == EINTR)
          continue;
        log_fatal("Read from %s failed: %s", names[i], strerror(errno));
        result = 1;
        stop = 1;
        break;
      }
      if (!got) {
        ended[i] = 1;
        continue;
      }
      for (size_t v = 0; v < (size_t) got / sizeof(buffer[0]) && !stop; v++) {
        if (!irTransmissionAdd(&r.current[i], buffer[v]))
          continue;
        if (r.hasDone[i])
          stop = deliver(&r);  // this device's earlier transmission first
        memcpy(&r.done[i], &r.current[i], sizeof(irTransmissionT));
        r.hasDone[i] = 1;
        irTransmissionReset(&r.current[i]);
      }
    }
  }

cleanup:
  free(r.current);
  free(r.done);
  free(r.hasDone);
  free(r.witness);
  return result;
}
