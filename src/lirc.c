/// @file
/// Sending through the kernel IR transmitter driver, e.g.
/// `dtoverlay=gpio-ir-tx`, which times the pulses itself.
/// @ingroup linux

#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/lirc.h>
#include "log.h"
#include "irgeneric.h"
#include "pulses.h"

int irSlingGeneric(const char *transmitter, int frequency, double dutyCycle, size_t sdDefCount, symbolDefinition *sdDef,
                   const char *code) {
  size_t codeLen = strlen(code);

  log_info("code length is %zu", codeLen);
  log_info("%s", code);

  if (codeLen > MAX_COMMAND_SIZE) {
    log_fatal("Code length greater than %d", MAX_COMMAND_SIZE);
    return 1;
  }

  unsigned int buffer[MAX_PULSE_VALUES];
  size_t count = 0;

  log_debug("Build pulses");
  if (irlingoBuildPulses(sdDefCount, sdDef, code, buffer, &count))
    return 1;
  log_trace("pulse count is %zu", count);
  return irSendPulses(transmitter, frequency, dutyCycle, buffer, count);
}

// Transmit using the kernel IR transmitter driver (e.g. dtoverlay=gpio-ir-tx).
// The transmitter is the LIRC device; the device tree overlay sets the pin.
int irSendPulses(const char *transmitter, int frequency, double dutyCycle, const unsigned int *buffer, size_t count) {
  const char *device = transmitter ? transmitter : LIRC_DEVICE;
  if (device[0] != '/') {
    log_fatal("irlingo sends through the kernel IR driver: --transmitter takes a LIRC device, e.g. /dev/lirc1, "
              "not '%s'. The GPIO pin is set by the gpio-ir-tx overlay in /boot/firmware/config.txt",
              device);
    return 1;
  }

  log_debug("Transmit pulses on %s (the GPIO pin is set by the device tree overlay)", device);

  int fd = open(device, O_WRONLY);
  if (fd < 0) {
    int openError = errno;
    log_fatal("Cannot open %s: %s", device, strerror(openError));
    if (openError == ENOENT)
      log_fatal("Enable the kernel IR transmitter by adding 'dtoverlay=gpio-ir-tx,gpio_pin=%d' (the LED's pin) "
                "to /boot/firmware/config.txt and reboot",
                DEFAULT_GPIO_PIN);
    else if (openError == EACCES)
      log_fatal("Run irlingo with sudo or add your user to the group owning %s", device);
    return 1;
  }

  int result = 1;
  uint32_t features = 0;
  if (ioctl(fd, LIRC_GET_FEATURES, &features) || !(features & LIRC_CAN_SEND_PULSE)) {
    log_fatal("%s cannot transmit; if a receiver overlay (gpio-ir) is enabled too, the transmitter may be another "
              "/dev/lircN, see ir-ctl --features --device=/dev/lircN, and give it with --transmitter",
              device);
    goto cleanup;
  }

  uint32_t mode = LIRC_MODE_PULSE;
  if (ioctl(fd, LIRC_SET_SEND_MODE, &mode)) {
    log_fatal("LIRC_SET_SEND_MODE: %s", strerror(errno));
    goto cleanup;
  }

  if (features & LIRC_CAN_SET_SEND_CARRIER) {
    uint32_t carrier = frequency;
    if (ioctl(fd, LIRC_SET_SEND_CARRIER, &carrier)) {
      log_fatal("LIRC_SET_SEND_CARRIER %u: %s", carrier, strerror(errno));
      goto cleanup;
    }
  } else
    log_warn("%s cannot set carrier frequency", device);

  if (features & LIRC_CAN_SET_SEND_DUTY_CYCLE) {
    uint32_t duty = dutyCycle * 100 + 0.5;
    if (duty < 1)
      duty = 1;
    if (duty > 99)
      duty = 99;
    if (ioctl(fd, LIRC_SET_SEND_DUTY_CYCLE, &duty)) {
      log_fatal("LIRC_SET_SEND_DUTY_CYCLE %u: %s", duty, strerror(errno));
      goto cleanup;
    }
  } else
    log_warn("%s cannot set duty cycle", device);

  ssize_t size = count * sizeof(buffer[0]);
  ssize_t written = write(fd, buffer, size);
  if (written != size) {
    log_fatal("Write to %s failed: %s", device, written < 0 ? strerror(errno) : "short write");
    goto cleanup;
  }

  result = 0;

cleanup:
  close(fd);
  return result;
}
