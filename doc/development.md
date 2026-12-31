# Development

- [Source layout](#source-layout)
- [Building and testing](#building-and-testing)
- [Coverage](#coverage)
- [Ready-made firmware](#ready-made-firmware)
- [Continuous integration](#continuous-integration)
- [Adding a remote to irlingo](#adding-a-remote-to-irlingo)
- [Releases](#releases)

## Source layout

The code is in two parts. `components/irlingo/` holds the portable core, which
also an ESPHome component for the ESP32 will compile: it must not use anything
specific to Linux. `src/` holds the Linux parts: the command line, finding
installed remotes, the toggle state file and sending through the kernel IR driver. CMake
builds them as the libraries `irlingo_core` and `irlingo_linux`, with `src/log.c` as
`irlingo_log`.

| Path | Contents |
|------|----------|
| `components/irlingo/irremote.c` | a remote, parsed from a file or from text, as a handle (`irRemote`): symbols, template, features, overrides, variants, toggle; encoding a code into a buffer the caller gives, without allocating |
| `components/irlingo/checksum.c` | the declarative `checksums` |
| `components/irlingo/pulses.c` | turning a code into pulse and space durations |
| `components/irlingo/parson.c` | the JSON parser |
| `components/irlingo/log.h` | log messages: `log_log()` comes from `src/log.c` on Linux and `irlingo_log.cpp` in ESPHome |
| `src/irlingo.c` | the command line |
| `src/config.c` | the command's one loaded remote (`loadConfig()` and friends), on top of `irremote.c` |
| `src/log.c` | logging on Linux (rxi's log.c) |
| `src/remotes.c` | finding remotes by name |
| `src/lirc.c` | sending through the kernel IR driver (a LIRC device) |
| `src/state.c` | the toggle state file |
| `conf/remotes/` | the remotes |
| `tools/lirc2irlingo.py` | the LIRC converter |
| `tools/ir2irlingo.py` | derives remotes from recorded codes |
| `tools/shared_remote.py` | turns a shared recording's issue into a remote; run by `.github/workflows/shared-remote.yml`, which opens the pull request |
| `tools/heatpumpir/` | records arduino-heatpumpir codes as captures |
| `firmware/` | ready-made ESPHome firmware for the Tuya IR blaster and an ESP32, see [Ready-made firmware](#ready-made-firmware) |
| `tools/build_firmware.sh` | builds it |
| `tools/irlingo-remotes.in` | the `irlingo-remotes` command |
| `cmake/` | toolchain files, remote selection, packaging |
| `tests/` | unit and command line tests |

## Building and testing

```
cmake -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

The tests cover the configuration loader, remote lookup, checksums, sending through a LIRC device, the `irlingo` command line, `irlingo-remotes`, the LIRC converter and `ir2irlingo.py`, which must derive `panasonic/hvac_panasonic` again from the codes it sends. Every key of every remote in `conf/remotes/` is checked to produce a code irlingo can send, and every [test vector](remote-format.md#tests) of every remote is checked. Vectors that do not match yet are listed in `tests/known_failures.txt`.

No test transmits IR, so they are safe to run on a Pi. Sending is tested against a simulated kernel driver: the `ioctl` and `write` calls are replaced when linking the tests.

The Python tests need only Python 3; run one directly with:
```
cd tests && PYTHONPATH=../tools python3 -m unittest test_ir2irlingo
```

`build/tests/encode_remote REMOTE.json` prints the codes irlingo builds for feature sets read from standard input, one `NAME=VALUE ...` line each, without transmitting.

When cross compiling, tests run under qemu if you add e.g. `-DCMAKE_CROSSCOMPILING_EMULATOR=$(command -v qemu-aarch64)` (package `qemu-user`).

## Coverage

```
cmake -B build-coverage -DIRLINGO_COVERAGE=ON
cmake --build build-coverage
ctest --test-dir build-coverage
gcovr -r . build-coverage --exclude 'components/irlingo/parson\..*' --exclude 'tests/'
```

The converters are measured too when Python's `coverage` module is installed. CI requires 95% line coverage of the C code and of the converters.

## ESPHome component

`tests/esphome/check.sh` checks the [ESPHome component](esphome.md) with ESPHome
installed (`pip install esphome`): `tests/esphome/full.yaml`, which uses every
part of the component, must be valid, and variants of it with mistakes must fail
with the expected messages. With `--compile` it also compiles `full.yaml` and
`doc/examples/esphome-irlingo.yaml` for ESP32, and since 3.3.0
`tests/esphome/platforms/*.yaml` for the ESP32-S2, -S3, -C2, -C3, -C5, -C6, -C61, -H2, -P4,
ESP8266, RP2040 and BK7231N, printing the RAM and flash use of each (the first time, ESPHome
downloads the toolchains). To add a chip, add a small YAML file there with its
`esp32:`, `esp8266:`, `rp2040:` or `bk72xx:` block that includes `common.yaml`.

```
tests/esphome/check.sh --compile
```

The component's C++ and Python files are only compiled by ESPHome, not by the
CMake build.

## Home Assistant integration

The [integration](home-assistant.md) in `custom_components/irlingo/` encodes
with `encoder.py`, a Python port of the portable core. CTest's `python_encoder`
(`tests/test_python_encoder.py`, standard library only) checks it: every test
vector of every remote, and with `tests/encode_reference.c` the same code and
pulses as the C core for the template and every value of every feature, also
toggled. A change to the C core needs the same change in `encoder.py`.

The integration's own tests use Home Assistant's test harness with a fake
infrared emitter. They need Python 3.14:

```
pip install pytest-homeassistant-custom-component ruff
python -m pytest tests/homeassistant
ruff check custom_components tests/homeassistant tests/test_python_encoder.py tools/package_homeassistant.py
ruff format --check custom_components tests/homeassistant tests/test_python_encoder.py tools/package_homeassistant.py
```

`tools/package_homeassistant.py` packs `irlingo-homeassistant.zip`, the
integration with every remote, which releases attach and HACS installs
(`hacs.json`). CI also runs Home Assistant's hassfest and HACS's checks. The
icon Home Assistant shows is `custom_components/irlingo/brand/icon.png` (256 px)
and `icon@2x.png` (512 px).

## Code style

The C and C++ code follows ESPHome's style, set by `.clang-format` (taken from
ESPHome): two spaces, no tabs, 120 columns. Code copied from other projects
(parson, rxi's log.c) keeps its own style and is listed in
`.clang-format-ignore`. CI checks the formatting with clang-format 23.1.3, the
version ESPHome uses:

```
pip install clang-format==23.1.3
git ls-files '*.c' '*.h' '*.cpp' | xargs clang-format -i
```

The ESPHome component's C++ is also checked with ESPHome's clang-tidy checks
(`.clang-tidy`, taken from ESPHome). They need the compilation database of an
ESP32 build, so compile the component first:

```
pip install clang-tidy==23.1.4
tests/esphome/check.sh --compile
tools/clang-tidy.py            # --fix applies the fixes clang-tidy offers
```

The portable C core is left out: ESPHome's C++ naming rules do not fit its C
API. `tools/clang-tidy.py --c` checks it too.

The commit that reformatted the code is in `.git-blame-ignore-revs`; to have
`git blame` skip it locally, run
`git config blame.ignoreRevsFile .git-blame-ignore-revs`.

## API documentation

The C and C++ code is documented with Doxygen, as ESPHome's is: comments
written `///` before a declaration in a header become the API reference,
whose front page is `doc/api.md`. The `Doxyfile` has ESPHome's settings; it
needs Doxygen 1.12 or newer (Ubuntu packages 1.9.8, so CI downloads Doxygen's
own build). A broken documentation comment fails the build, while undocumented
code is fine.

```
cmake -B build -DIRLINGO_DOCS=ON    # or build the target docs on its own
cmake --build build                 # HTML in build/docs/api-docs
```

`cmake --build build --target docs_archive` packs the HTML into
`irlingo-api-docs-<version>.tar.gz`, which CI builds on every run and attaches
to releases. The latest release's is published on GitHub Pages, with the
website: <https://mortenmathiasen.github.io/irlingo/api/>.

The website, <https://mortenmathiasen.github.io/irlingo/>, lists every remote
with a page of its own. [tools/build_site.py](../tools/build_site.py) builds it
from the remotes of the latest release. The workflow `pages.yml` publishes the
two together: the website at the root and the API documentation of the same
release under `/api/`. CI's release job starts it after each release, and it
also runs when `tools/build_site.py` or the workflow changes on `master`, or by
hand. To build the website locally:

```
tools/build_site.py --version 4.2.0 -o _site
```

Its `install.html` installs the release's ready-made ESP32 firmware from the
browser with [ESP Web Tools](https://esphome.github.io/esp-web-tools/):
`pages.yml` downloads the release's firmware images, and `--firmware DIR`
puts the ESP32's on the site with a manifest. Without them the page tells how
to set the devices up by hand.

## Ready-made firmware

[firmware/](../firmware) holds ESPHome configurations that make a device an
infrared emitter and receiver for the Home Assistant integration, with no
configuration of the user's own: `tuya-ir-blaster.yaml` (the Tuya BK7231N
blaster, P7 and P8) and `esp32-ir.yaml` (an ESP32, GPIO4, GPIO27 and GPIO14). Their
`dashboard_import` lets ESPHome Builder adopt a device running them; the
adopted configuration includes the file at the release's tag.
`tools/build_firmware.sh DIR` compiles them and copies the images to DIR:

| File | Used for |
|------|----------|
| `irlingo-tuya-ir-blaster-<version>.ug.bin` | tuya-cloudcutter's custom firmware |
| `irlingo-tuya-ir-blaster-<version>.uf2` | uploading on ESPHome Kickstart's or the blaster's web page |
| `irlingo-esp32-ir-<version>.factory.bin` | a first install over USB, e.g. from the website |
| `irlingo-esp32-ir-<version>.ota.bin` | updates over Wi-Fi |

CI's `firmware` job builds them on every run, and releases attach them.

## Continuous integration

GitHub Actions runs the tests, also with AddressSanitizer and UndefinedBehaviorSanitizer, measures coverage, runs the tests of the `armv6`, `armv7` and `aarch64` builds under qemu, checks the formatting with clang-format, builds the API documentation, tests the Home Assistant integration and runs hassfest and HACS's checks on it (HACS's twice when its first run fails, which it does now and then on an unchanged `hacs.json`), tests the `irlingo` command's devices on the network (`tests/test_irlingo_net.py`) on Linux, macOS and Windows, builds the Python package and the Windows program and tries them on each (macOS apart from the release, since its runners are sometimes short), and runs
`tests/esphome/check.sh --compile` with the ESPHome version given in the
workflow, followed by `tools/clang-tidy.py`. A separate workflow converts the LIRC database again with `tools/lirc2irlingo.py` and fails if `conf/remotes` differs from the result, and compares the converter with LIRC's own `irsimsend`.

## Adding a remote to irlingo

1. Put it in `conf/remotes/<manufacturer>/<name>.json`. Remotes made for irlingo have no `source` setting; files with `source` are replaced by the LIRC conversion check.
2. Add `tests`: codes recorded from the real remote (or the protocol's reference implementation), with the features they were sent for.
3. Name an air conditioner remote `hvac_<model>.json`: `native` in `cmake/remotes.cmake` selects irlingo's own remotes by that name. The release packages contain every remote.
4. A remote recorded with `tools/ircapture.py` or in Home Assistant: put the capture file in `tests/ircapture/<name>.jsonl`, with the remote's name; `tests/test_ircapture.py` derives the remote from it again, with ir2irlingo's fallback when it needs it. A *Share a recorded remote* issue does this by itself: the Shared remote workflow opens the pull request. The workflow starts CI on the pull request's branch itself, as GitHub runs no workflow for the pull requests it opens. See [Sharing a recorded remote](recording.md#sharing-a-recorded-remote).
5. Run the tests.

The 44 air conditioner remotes for arduino-heatpumpir's models were derived with `tools/heatpumpir` and `ir2irlingo`; to derive one again, e.g. after a change in the library, see [Air conditioners supported by arduino-heatpumpir](remotes.md#air-conditioners-supported-by-arduino-heatpumpir). The 34 from ESPHome's IR climate platforms were derived the same way with `tools/esphome_climate_ir`, see [Air conditioners from ESPHome](remotes.md#air-conditioners-from-esphome).

## Changing master

A ruleset on GitHub ("master: pull requests only") protects `master`, for
everyone, administrators included:

- changes come through pull requests; no approving review is needed
- these checks of CI must pass: Test, Test (sanitizers), Coverage, Home
  Assistant integration, hassfest, HACS, ESPHome and clang-format (the
  lirc-remotes check runs only when remotes change, so it is not required);
  a branch need not be up to date with `master`
- `master` cannot be force-pushed or deleted

Tags are not covered: a release is a signed tag pushed on `master` after its
pull request is merged. Pull requests the Shared remote workflow opens get
their checks too: it starts CI on their branch (`gh workflow run`), as GitHub
runs no workflow for pushes and pull requests made with a workflow's token.

## Releases

Update `VERSION` in `CMakeLists.txt` and `version` in `custom_components/irlingo/manifest.json` (CI fails when they differ), and in `firmware/*.yaml` the `project:` `version` and the `@v<version>` of `package_import_url` (the release's `firmware` job fails when they differ). `master` takes changes through pull requests only (see [Changing master](#changing-master)), so bump the version in a pull request, merge it, and push a matching signed tag on the merge:
```
git switch -c release-4.2.0
git commit -S -am "Release 4.2.0"
git push -u origin release-4.2.0
gh pr create --fill && gh pr merge --merge     # once its checks pass
git switch master && git pull
git tag -s v4.2.0 -m "irlingo 4.2.0"
git push origin v4.2.0
```

GitHub Actions then runs all tests, builds the packages for every Raspberry Pi architecture, the archive of all remotes (`irlingo-remotes-<version>.tar.gz`), the API documentation (`irlingo-api-docs-<version>.tar.gz`), the Home Assistant integration (`irlingo-homeassistant.zip`) the ready-made firmware (see [Ready-made firmware](#ready-made-firmware)), the Python package of the `irlingo` command (`irlingo-<version>-py3-none-any.whl`, made by `tools/package_python.py`) and the command for Windows (`irlingo-<version>-windows-x64.exe`, with PyInstaller), and publishes them with checksums as a GitHub release. The `pypi` job then uploads the Python package to [PyPI](https://pypi.org/project/irlingo/) with trusted publishing: PyPI trusts `ci.yml` in the `pypi` environment of this repository, so no token is kept anywhere.

The release commit and tag are signed, so GitHub shows them as verified. This
needs a signing key: with an SSH key, set git up once

```
git config --global gpg.format ssh
git config --global user.signingkey ~/.ssh/id_ed25519.pub
git config --global commit.gpgsign true   # sign every commit, then -S is not needed
git config --global tag.gpgsign true      # sign every annotated tag, then -s is not needed
```

and add the same public key to your GitHub account as a **signing key**
(Settings, SSH and GPG keys, or
`gh ssh-key add ~/.ssh/id_ed25519.pub --type signing`). To check a signature
locally, list your key in an allowed signers file
(`git config --global gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers`) and
run `git verify-tag v4.2.0`.
