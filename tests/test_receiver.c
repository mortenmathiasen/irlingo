// Receiving through LIRC devices: splitting what a device receives into
// transmissions, measuring the carrier from a TSMP learning receiver, and
// reading several devices. The devices are regular files holding mode2
// values, and ioctl() is replaced at link time (-Wl,--wrap).
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <sys/wait.h>
#include <math.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <linux/lirc.h>
#include "unittest.h"
#include "receiver.h"
#include "log.h"

// --- simulated driver
static uint32_t fakeFeatures;
static unsigned long failRequest;  // ioctl request that fails, 0 for none
static uint32_t lastRecMode, lastMeasureCarrier, lastTimeout;

static int fakeIoctl(unsigned long request, uint32_t *arg) {
  if (request == failRequest) {
    errno = EINVAL;
    return -1;
  }
  switch (request) {
    case LIRC_GET_FEATURES:
      *arg = fakeFeatures;
      return 0;
    case LIRC_SET_REC_MODE:
      lastRecMode = *arg;
      return 0;
    case LIRC_SET_MEASURE_CARRIER_MODE:
      lastMeasureCarrier = *arg;
      return 0;
    case LIRC_SET_REC_TIMEOUT:
      lastTimeout = *arg;
      return 0;
  }
  errno = ENOTTY;
  return -1;
}

int __wrap_ioctl(int fd, unsigned long request, ...) {
  (void) fd;
  va_list ap;
  va_start(ap, request);
  uint32_t *arg = va_arg(ap, uint32_t *);
  va_end(ap);
  return fakeIoctl(request, arg);
}

int __wrap___ioctl_time64(int fd, unsigned long request, ...) {
  (void) fd;
  va_list ap;
  va_start(ap, request);
  uint32_t *arg = va_arg(ap, uint32_t *);
  va_end(ap);
  return fakeIoctl(request, arg);
}

// --- test data
static char dir[] = "/tmp/irlingo-receiver-XXXXXX";

// An NEC-like code: header, eight bits, a stop mark
static const int32_t CODE[] = {9000, -4500, 560, -560, 560, -1690, 560, -560,  560, -1690,
                               560,  -560,  560, -560, 560, -1690, 560, -1690, 560};
#define CODE_COUNT (sizeof(CODE) / sizeof(CODE[0]))

typedef struct {
  uint32_t values[60000];
  size_t count;
} streamT;

static streamT stream, carrierStream;

static void put(streamT *s, uint32_t value) {
  if (s->count < sizeof(s->values) / sizeof(s->values[0]))
    s->values[s->count++] = value;
}

/// The code as an ordinary receiver gives it: a long space first, the marks
/// and spaces, then a long space
static void ordinary(streamT *s) {
  put(s, LIRC_SPACE(1000000));
  for (size_t i = 0; i < CODE_COUNT; i++)
    put(s, CODE[i] > 0 ? LIRC_PULSE(CODE[i]) : LIRC_SPACE(-CODE[i]));
  put(s, LIRC_SPACE(100000));
}

/// The code as a TSMP gives it: every mark a burst of carrier cycles at
/// frequency. Each edge is timestamped up to jitter µs late, and with
/// missEvery every missEvery-th falling edge is lost, so a pulse runs into the
/// next cycle's (0 for none).
static void learning(streamT *s, double frequency, double duty, int jitter, int missEvery) {
  put(s, LIRC_SPACE(1000000));
  double period = 1000000.0 / frequency;
  int edge = 0;
  for (size_t i = 0; i < CODE_COUNT; i++) {
    if (CODE[i] < 0) {
      put(s, LIRC_SPACE(-CODE[i]));
      continue;
    }
    int cycles = (int) (CODE[i] / period);
    // rise[c] and fall[c] of every cycle, with jitter
    long rise[1000], fall[1000];
    for (int c = 0; c < cycles; c++) {
      rise[c] = lround(c * period) + (jitter ? edge++ % (jitter + 1) : 0);
      fall[c] = lround(c * period + duty * period) + (jitter ? edge++ % (jitter + 1) : 0);
    }
    for (int c = 0; c < cycles; c++) {
      int last = c;
      if (missEvery && c % missEvery == missEvery - 1 && c + 1 < cycles)
        last = c + 1;  // fall[c] and rise[c + 1] are lost
      // As Linux reports them: 1 µs short, the space 0.4 µs on average
      put(s, LIRC_PULSE(fall[last] - rise[c] - IR_CYCLE_ON_LOSS_NS / 1000));
      if (last + 1 < cycles)
        put(s, LIRC_SPACE(rise[last + 1] - fall[last] - (c % 5 < IR_CYCLE_OFF_LOSS_NS / 200 ? 1 : 0)));
      c = last;
    }
  }
  put(s, LIRC_SPACE(100000));
}

static void writeFile(const char *path, const streamT *s) {
  int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (fd < 0 || write(fd, s->values, s->count * sizeof(s->values[0])) < 0)
    exit(2);
  close(fd);
}

static void addAll(irTransmissionT *t, const streamT *s) {
  for (size_t i = 0; i < s->count; i++)
    irTransmissionAdd(t, s->values[i]);
}

static irTransmissionT t;

// --- splitting
static void test_transmission(void) {
  irTransmissionReset(&t);
  CHECK_EQ_INT(0, irTransmissionStarted(&t));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_SPACE(500)));  // silence before it
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_PULSE(0)));
  CHECK_EQ_INT(0, irTransmissionStarted(&t));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_PULSE(9000)));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_PULSE(100)));  // two pulses in a row merge
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_SPACE(4500)));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_SPACE(39000)));  // a short pause stays in it
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_FREQUENCY(36000)));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, 0x0f000000 | 5));  // unknown values are ignored
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_PULSE(560)));
  CHECK_EQ_INT(1, irTransmissionAdd(&t, LIRC_SPACE(IR_IDLE_US)));
  CHECK_EQ_INT(3, t.count);
  CHECK_EQ_INT(9100, t.timings[0]);
  CHECK_EQ_INT(-43500, t.timings[1]);
  CHECK_EQ_INT(560, t.timings[2]);
  CHECK_EQ_INT(36000, t.reportedFrequency);
  CHECK_EQ_INT(0, irTransmissionIsCarrier(&t));

  // A timeout ends it, but not an empty one
  irTransmissionReset(&t);
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_TIMEOUT(125000)));
  irTransmissionAdd(&t, LIRC_PULSE(560));
  CHECK_EQ_INT(1, irTransmissionAdd(&t, LIRC_TIMEOUT(125000)));

  // A driver's timeout shorter than ours is not the end: the silence comes
  // as a space before the next mark (gpio-ir, a Sony remote's frames)
  irTransmissionReset(&t);
  irTransmissionAdd(&t, LIRC_PULSE(2400));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_TIMEOUT(12664)));
  CHECK_EQ_INT(0, irTransmissionAdd(&t, LIRC_SPACE(25900)));
  irTransmissionAdd(&t, LIRC_PULSE(2400));
  CHECK_EQ_INT(3, t.count);
  CHECK_EQ_INT(-25900, t.timings[1]);
#ifdef LIRC_MODE2_OVERFLOW
  CHECK_EQ_INT(1, irTransmissionAdd(&t, LIRC_MODE2_OVERFLOW));
#endif

  // Durations beyond int32 are capped
  irTransmissionReset(&t);
  irTransmissionAdd(&t, LIRC_PULSE(LIRC_VALUE_MASK));
  irTransmissionAdd(&t, LIRC_PULSE(LIRC_VALUE_MASK));
  CHECK(t.timings[0] > 0);
  irTransmissionAdd(&t, LIRC_SPACE(30000));
  irTransmissionAdd(&t, LIRC_SPACE(30000));
  CHECK_EQ_INT(-60000, t.timings[1]);
}

static void test_truncated(void) {
  irTransmissionReset(&t);
  for (int i = 0; i < IR_MAX_TIMINGS; i++) {
    irTransmissionAdd(&t, LIRC_PULSE(560));
    irTransmissionAdd(&t, LIRC_SPACE(560));
  }
  CHECK_EQ_INT(IR_MAX_TIMINGS, t.count);
  CHECK_EQ_INT(1, t.truncated);
}

// --- carrier
static void checkCarrier(double frequency, double duty, int jitter, int missEvery) {
  stream.count = 0;
  learning(&stream, frequency, duty, jitter, missEvery);
  irTransmissionReset(&t);
  addAll(&t, &stream);
  CHECK_EQ_INT(1, irTransmissionIsCarrier(&t));
  double measured = 0, measuredDuty = 0;
  CHECK_EQ_INT(1, irMeasureCarrier(&t, &measured, &measuredDuty));
  CHECK(fabs(measured - frequency) < 0.01 * frequency);
  CHECK(fabs(measuredDuty - duty) < 0.1);

  // The marks are the bursts, within a cycle of the code's
  CHECK_EQ_INT(CODE_COUNT, t.count);
  for (size_t i = 0; i < CODE_COUNT && i < t.count; i++)
    CHECK(abs(t.timings[i] - CODE[i]) < 2 * 1000000.0 / frequency + 2 * jitter);
}

static void test_carrier(void) {
  checkCarrier(38000, 0.33, 0, 0);
  checkCarrier(36700, 0.5, 0, 0);
  checkCarrier(56000, 0.25, 0, 0);
  // Linux timestamps edges a few µs late, and misses one now and then
  checkCarrier(38000, 0.33, 3, 0);
  checkCarrier(40000, 0.33, 2, 15);
}

static void test_too_few_cycles(void) {
  irTransmissionReset(&t);
  for (int i = 0; i < IR_MIN_CYCLES - 1; i++) {
    irTransmissionAdd(&t, LIRC_PULSE(9));
    irTransmissionAdd(&t, LIRC_SPACE(17));
  }
  double frequency = 0, duty = 0;
  CHECK_EQ_INT(0, irMeasureCarrier(&t, &frequency, &duty));
  CHECK_EQ_INT(0, irTransmissionIsCarrier(&t));

  // A driver measuring the carrier itself is used instead
  irTransmissionAdd(&t, LIRC_FREQUENCY(38400));
  CHECK_EQ_INT(1, irMeasureCarrier(&t, &frequency, &duty));
  CHECK_EQ_INT(38400, (int) frequency);
  CHECK_EQ_INT(0, (int) (duty * 100));

  // Too many cycles off the median leave too few
  irTransmissionReset(&t);
  for (int i = 0; i < 30; i++) {
    irTransmissionAdd(&t, LIRC_PULSE(i % 2 ? 9 : 30));
    irTransmissionAdd(&t, LIRC_SPACE(i % 2 ? 17 : 60));
  }
  CHECK_EQ_INT(0, irMeasureCarrier(&t, &frequency, &duty));
}

// --- reading devices
typedef struct {
  int calls;
  int stopAfter;
  irReceivedT last;
  int32_t timings[IR_MAX_TIMINGS];
} receivedT;

static int collect(const irReceivedT *code, void *context) {
  receivedT *r = context;
  r->calls++;
  r->last = *code;
  memcpy(r->timings, code->timings, code->count * sizeof(int32_t));
  r->last.timings = r->timings;
  return r->stopAfter && r->calls >= r->stopAfter;
}

static int receiveFiles(const char *const *names, size_t count, int carrier, receivedT *r) {
  int fds[IR_MAX_RECEIVERS];
  for (size_t i = 0; i < count; i++)
    fds[i] = open(names[i], O_RDONLY);
  int result = irReceive(fds, names, count, carrier, collect, r);
  for (size_t i = 0; i < count; i++)
    close(fds[i]);
  return result;
}

static int sameAsCode(const irReceivedT *code) {
  if (code->count != CODE_COUNT)
    return 0;
  for (size_t i = 0; i < CODE_COUNT; i++)
    if (code->timings[i] != CODE[i])
      return 0;
  return 1;
}

static char codeFile[64], carrierFile[64], emptyFile[64], partFile[64];

static void test_receive_ordinary(void) {
  stream.count = 0;
  ordinary(&stream);
  ordinary(&stream);
  put(&stream, LIRC_PULSE(560));  // and one that ends with the file
  put(&stream, LIRC_SPACE(560));
  writeFile(codeFile, &stream);

  const char *names[] = {codeFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 1, -1, &r));
  CHECK_EQ_INT(3, r.calls);
  CHECK_EQ_INT(1, r.last.count);  // the trailing space is dropped
  CHECK_EQ_INT(0, r.last.hasCarrier);
  CHECK_EQ_STR(codeFile, r.last.device);

  // The callback stops it
  receivedT first = {0, 1};
  CHECK_EQ_INT(0, receiveFiles(names, 1, -1, &first));
  CHECK_EQ_INT(1, first.calls);
  CHECK(sameAsCode(&first.last));
}

// The reader of the codes went away (Home Assistant's SSH connection closed):
// receiving stops, though the receiver is silent and never ends
static void test_reader_gone(void) {
  int silent[2], output[2];
  CHECK_EQ_INT(0, pipe(silent));
  CHECK_EQ_INT(0, pipe(output));
  close(output[0]);
  const char *names[] = {"silent"};
  receivedT r = {0};
  CHECK_EQ_INT(0, irReceiveWatching(&silent[0], names, 1, -1, collect, &r, output[1]));
  CHECK_EQ_INT(0, r.calls);
  close(silent[0]);
  close(silent[1]);
  close(output[1]);
}

static void test_receive_two_ordinary(void) {
  // Two ordinary receivers that get the same code give it once, from the one
  // that got most of it
  stream.count = 0;
  ordinary(&stream);
  writeFile(codeFile, &stream);
  stream.count = 0;
  put(&stream, LIRC_PULSE(9000));
  put(&stream, LIRC_SPACE(4500));
  put(&stream, LIRC_PULSE(560));
  writeFile(partFile, &stream);  // a part of it

  const char *names[] = {partFile, codeFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 2, -1, &r));
  CHECK_EQ_INT(1, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_STR(codeFile, r.last.device);
}

static void test_receive_with_carrier(void) {
  stream.count = 0;
  ordinary(&stream);
  writeFile(codeFile, &stream);
  carrierStream.count = 0;
  learning(&carrierStream, 38000, 0.33, 2, 0);
  writeFile(carrierFile, &carrierStream);

  // Recognised by what it receives, in either order
  const char *both[] = {carrierFile, codeFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(both, 2, -1, &r));
  CHECK_EQ_INT(1, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_INT(1, r.last.hasCarrier);
  CHECK(fabs(r.last.frequency - 38000) < 380);
  CHECK_EQ_STR(codeFile, r.last.device);

  // Named with --carrier
  const char *named[] = {codeFile, carrierFile};
  receivedT n = {0};
  CHECK_EQ_INT(0, receiveFiles(named, 2, 1, &n));
  CHECK_EQ_INT(1, n.calls);
  CHECK(sameAsCode(&n.last));
  CHECK_EQ_INT(1, n.last.hasCarrier);
}

/// Write a stream to a pipe, as a receiver gives it in time
static void writeStream(int fd, const streamT *s) {
  if (write(fd, s->values, s->count * sizeof(s->values[0])) < 0)
    exit(2);
}

static void test_receive_noise_dropped(void) {
  // With several receivers, a code only one of them got is noise: a burst,
  // a code, a burst, a code, in time
  int code[2], learn[2];
  CHECK_EQ_INT(0, pipe(code));
  CHECK_EQ_INT(0, pipe(learn));
  stream.count = 0;
  ordinary(&stream);
  carrierStream.count = 0;
  learning(&carrierStream, 38000, 0.33, 0, 0);
  streamT noise = {.count = 0};
  put(&noise, LIRC_SPACE(1000000));
  put(&noise, LIRC_PULSE(300));  // which the TSMP doesn't see
  put(&noise, LIRC_SPACE(100000));
  pid_t writer = fork();
  if (!writer) {
    close(code[0]);
    close(learn[0]);
    const struct timespec pause = {0, 150000000};  // longer than IR_IDLE_US
    writeStream(code[1], &noise);                  // before the TSMP has received anything
    nanosleep(&pause, NULL);
    writeStream(code[1], &stream);
    writeStream(learn[1], &carrierStream);
    nanosleep(&pause, NULL);
    writeStream(code[1], &noise);
    nanosleep(&pause, NULL);
    writeStream(code[1], &stream);
    writeStream(learn[1], &carrierStream);
    nanosleep(&pause, NULL);
    _exit(0);
  }
  close(code[1]);
  close(learn[1]);
  int fds[] = {code[0], learn[0]};
  const char *names[] = {"ordinary", "learning"};
  receivedT r = {0};
  CHECK_EQ_INT(0, irReceive(fds, names, 2, -1, collect, &r));
  waitpid(writer, NULL, 0);
  close(code[0]);
  close(learn[0]);
  CHECK_EQ_INT(2, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_INT(1, r.last.hasCarrier);
}

static void test_receive_noise_before_code(void) {
  // The ordinary receiver's noise, a pause, then the code, in one
  // transmission: the noise is cut off, as the learning receiver shows
  stream.count = 0;
  put(&stream, LIRC_SPACE(1000000));
  put(&stream, LIRC_PULSE(349));
  put(&stream, LIRC_SPACE(1213));
  put(&stream, LIRC_PULSE(233));
  put(&stream, LIRC_SPACE(15000));
  for (size_t i = 0; i < CODE_COUNT; i++)
    put(&stream, CODE[i] > 0 ? LIRC_PULSE(CODE[i]) : LIRC_SPACE(-CODE[i]));
  put(&stream, LIRC_SPACE(100000));
  writeFile(codeFile, &stream);
  carrierStream.count = 0;
  learning(&carrierStream, 38000, 0.33, 0, 0);
  writeFile(carrierFile, &carrierStream);
  const char *names[] = {codeFile, carrierFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 2, -1, &r));
  CHECK_EQ_INT(1, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_INT(1, r.last.hasCarrier);
}

static void test_receive_noise_during_code(void) {
  // A burst of noise the ordinary receiver gets while the learning receiver
  // gets the code: the burst is dropped, and the code waits for the ordinary
  // receiver's
  int code[2], learn[2];
  CHECK_EQ_INT(0, pipe(code));
  CHECK_EQ_INT(0, pipe(learn));
  stream.count = 0;
  ordinary(&stream);
  carrierStream.count = 0;
  learning(&carrierStream, 38000, 0.33, 0, 0);
  streamT noise = {.count = 0};
  put(&noise, LIRC_SPACE(1000000));
  put(&noise, LIRC_PULSE(370));
  put(&noise, LIRC_SPACE(1026));
  put(&noise, LIRC_PULSE(222));
  put(&noise, LIRC_SPACE(100000));
  pid_t writer = fork();
  if (!writer) {
    close(code[0]);
    close(learn[0]);
    const struct timespec pause = {0, 150000000};  // longer than IR_IDLE_US
    writeStream(learn[1], &carrierStream);
    writeStream(code[1], &noise);  // during the press
    writeStream(code[1], &stream);
    nanosleep(&pause, NULL);
    _exit(0);
  }
  close(code[1]);
  close(learn[1]);
  int fds[] = {code[0], learn[0]};
  const char *names[] = {"ordinary", "learning"};
  receivedT r = {0};
  CHECK_EQ_INT(0, irReceive(fds, names, 2, -1, collect, &r));
  waitpid(writer, NULL, 0);
  close(code[0]);
  close(learn[0]);
  CHECK_EQ_INT(1, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_INT(1, r.last.hasCarrier);
}

static void test_receive_learning_split(void) {
  // The kernel splits the learning receiver's code in two (its FIFO full):
  // the ordinary receiver's code is still delivered, with the carrier of
  // the first part, and none is dropped
  carrierStream.count = 0;
  learning(&carrierStream, 38000, 0.33, 0, 0);
  // the second part: what came after the lost edges, a new transmission
  streamT rest = {.count = 0};
  put(&rest, LIRC_SPACE(50000));
  put(&rest, LIRC_PULSE(560));
  put(&rest, LIRC_SPACE(560));
  put(&rest, LIRC_PULSE(560));
  put(&rest, LIRC_SPACE(100000));
  for (size_t i = 0; i < rest.count; i++)
    put(&carrierStream, rest.values[i]);
  writeFile(carrierFile, &carrierStream);
  stream.count = 0;
  ordinary(&stream);
  writeFile(codeFile, &stream);
  const char *names[] = {carrierFile, codeFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 2, -1, &r));
  CHECK_EQ_INT(1, r.calls);
  CHECK(sameAsCode(&r.last));
  CHECK_EQ_INT(1, r.last.hasCarrier);
}

static void test_receive_learning_only(void) {
  carrierStream.count = 0;
  learning(&carrierStream, 36000, 0.5, 0, 0);
  writeFile(carrierFile, &carrierStream);
  const char *names[] = {carrierFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 1, -1, &r));
  CHECK_EQ_INT(1, r.calls);
  CHECK_EQ_INT(CODE_COUNT, r.last.count);
  CHECK_EQ_INT(1, r.last.hasCarrier);
  CHECK(fabs(r.last.frequency - 36000) < 360);
}

static void test_receive_carrier_missing(void) {
  // A receiver that gets nothing, e.g. one disconnected: the other's codes
  // are dropped as noise (--receiver uses one)
  stream.count = 0;
  ordinary(&stream);
  writeFile(codeFile, &stream);
  writeFile(emptyFile, &(streamT) {.count = 0});
  const char *names[] = {codeFile, emptyFile};
  receivedT r = {0};
  CHECK_EQ_INT(0, receiveFiles(names, 2, 1, &r));
  CHECK_EQ_INT(0, r.calls);
}

static void test_receive_read_error(void) {
  int fd = open(dir, O_RDONLY);  // reading a directory fails
  const char *names[] = {dir};
  receivedT r = {0};
  CHECK_EQ_INT(1, irReceive(&fd, names, 1, -1, collect, &r));
  close(fd);
}

// --- opening and finding devices
static void test_open_receiver(void) {
  fakeFeatures = LIRC_CAN_REC_MODE2;
  failRequest = 0;
  lastRecMode = lastMeasureCarrier = 0;
  int fd = irOpenReceiver(codeFile);
  CHECK(fd >= 0);
  CHECK_EQ_INT(LIRC_MODE_MODE2, lastRecMode);
  CHECK_EQ_INT(0, lastMeasureCarrier);
  CHECK_EQ_INT(IR_IDLE_US, lastTimeout);
  close(fd);

  // A driver whose timeout cannot be set is still used
  failRequest = LIRC_SET_REC_TIMEOUT;
  fd = irOpenReceiver(codeFile);
  CHECK(fd >= 0);
  close(fd);
  failRequest = 0;

  // A driver that measures the carrier is asked to
  fakeFeatures = LIRC_CAN_REC_MODE2 | LIRC_CAN_MEASURE_CARRIER;
  fd = irOpenReceiver(codeFile);
  CHECK_EQ_INT(1, lastMeasureCarrier);
  close(fd);
  failRequest = LIRC_SET_MEASURE_CARRIER_MODE;
  fd = irOpenReceiver(codeFile);
  CHECK(fd >= 0);  // only a warning
  close(fd);

  // A transmitter cannot receive
  fakeFeatures = LIRC_CAN_SEND_PULSE;
  failRequest = 0;
  CHECK_EQ_INT(-1, irOpenReceiver(codeFile));
  fakeFeatures = LIRC_CAN_REC_MODE2;
  failRequest = LIRC_GET_FEATURES;
  CHECK_EQ_INT(-1, irOpenReceiver(codeFile));
  failRequest = LIRC_SET_REC_MODE;
  CHECK_EQ_INT(-1, irOpenReceiver(codeFile));
  failRequest = 0;

  char missing[80];
  snprintf(missing, sizeof(missing), "%s/no-such-lirc", dir);
  CHECK_EQ_INT(-1, irOpenReceiver(missing));
  if (geteuid() != 0) {  // root reads anything
    chmod(emptyFile, 0);
    CHECK_EQ_INT(-1, irOpenReceiver(emptyFile));
    chmod(emptyFile, 0644);
  }
}

static void test_find_receivers(void) {
  char prefix[64], path[80];
  snprintf(prefix, sizeof(prefix), "%s/lirc", dir);
  for (int i = 0; i < 4; i += 2) {
    snprintf(path, sizeof(path), "%s%d", prefix, i);
    writeFile(path, &(streamT) {.count = 0});
  }
  char found[4][64];
  fakeFeatures = LIRC_CAN_REC_MODE2;
  CHECK_EQ_INT(2, irFindReceivers(prefix, found, 4));
  CHECK_EQ_INT(1, irFindReceivers(prefix, found, 1));
  fakeFeatures = LIRC_CAN_SEND_PULSE;
  CHECK_EQ_INT(0, irFindReceivers(prefix, found, 4));
  for (int i = 0; i < 4; i += 2) {
    snprintf(path, sizeof(path), "%s%d", prefix, i);
    unlink(path);
  }
}

int main(void) {
  log_set_level(LOG_NOTHING);
  if (!mkdtemp(dir))
    return 2;
  snprintf(codeFile, sizeof(codeFile), "%s/code", dir);
  snprintf(carrierFile, sizeof(carrierFile), "%s/carrier", dir);
  snprintf(emptyFile, sizeof(emptyFile), "%s/empty", dir);
  snprintf(partFile, sizeof(partFile), "%s/part", dir);

  RUN_TEST(test_transmission);
  RUN_TEST(test_truncated);
  RUN_TEST(test_carrier);
  RUN_TEST(test_too_few_cycles);
  RUN_TEST(test_receive_ordinary);
  RUN_TEST(test_receive_two_ordinary);
  RUN_TEST(test_reader_gone);
  RUN_TEST(test_receive_with_carrier);
  RUN_TEST(test_receive_noise_dropped);
  RUN_TEST(test_receive_noise_before_code);
  RUN_TEST(test_receive_noise_during_code);
  RUN_TEST(test_receive_learning_split);
  RUN_TEST(test_receive_learning_only);
  RUN_TEST(test_receive_carrier_missing);
  RUN_TEST(test_receive_read_error);
  RUN_TEST(test_open_receiver);
  RUN_TEST(test_find_receivers);

  unlink(codeFile);
  unlink(carrierFile);
  unlink(emptyFile);
  unlink(partFile);
  rmdir(dir);
  return TEST_RESULT();
}
