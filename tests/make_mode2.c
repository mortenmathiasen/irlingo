// Writes what LIRC receiver devices give for one code, for the command line
// tests of --receive: an ordinary receiver's marks and spaces in ORDINARY,
// and a TSMP learning receiver's carrier cycles at 38 kHz in LEARNING.
#include <stdio.h>
#include <stdint.h>
#include <linux/lirc.h>

static const int32_t CODE[] = {9000, -4500, 560, -560, 560, -1690, 560, -560, 560, -1690, 560, -560, 560};

static void put(FILE *f, uint32_t value) { fwrite(&value, sizeof(value), 1, f); }

int main(int argc, char *argv[]) {
  if (argc != 3)
    return 2;
  FILE *ordinary = fopen(argv[1], "wb");
  FILE *learning = fopen(argv[2], "wb");
  if (!ordinary || !learning)
    return 2;
  put(ordinary, LIRC_SPACE(1000000));
  put(learning, LIRC_SPACE(1000000));
  for (size_t i = 0; i < sizeof(CODE) / sizeof(CODE[0]); i++) {
    if (CODE[i] < 0) {
      put(ordinary, LIRC_SPACE(-CODE[i]));
      put(learning, LIRC_SPACE(-CODE[i]));
      continue;
    }
    put(ordinary, LIRC_PULSE(CODE[i]));
    // 26.3 µs periods, 9 µs on, as Linux reports them on gpio-ir: 1.4 µs
    // short, 8 µs pulses and spaces of 16 and 17 µs
    for (int c = 0; c < CODE[i] / 26; c++) {
      put(learning, LIRC_PULSE(8));
      if (c + 1 < CODE[i] / 26)
        put(learning, LIRC_SPACE(c % 10 < 9 ? 17 : 16));
    }
  }
  put(ordinary, LIRC_SPACE(100000));
  put(learning, LIRC_SPACE(100000));
  return fclose(ordinary) || fclose(learning);
}
