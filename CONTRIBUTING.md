# Contributing to irlingo

Thank you for helping. irlingo is a small project, maintained in spare time, so a clear issue or a focused pull request helps the most. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

- [Reporting a problem](#reporting-a-problem)
- [Sharing a remote you recorded](#sharing-a-remote-you-recorded)
- [A remote that works, or is missing](#a-remote-that-works-or-is-missing)
- [Pull requests](#pull-requests)
- [Security issues](#security-issues)

## Reporting a problem

First see [Troubleshooting](doc/troubleshooting.md). If that does not help, [open an issue](https://github.com/mortenmathiasen/irlingo/issues/new/choose) and give:

- how irlingo runs: the Home Assistant integration, the ESPHome component or the command line on a Raspberry Pi, and its version,
- the emitter (ESP32, Tuya IR blaster, Broadlink, a Raspberry Pi GPIO pin) and, on a Pi, the backend (`lirc`, `gpiod` or `pigpio`),
- the remote, e.g. `sony/RM-ED011`, and the key or settings sent,
- what happened, what you expected, and the log or error message.

## Sharing a remote you recorded

The most welcome contribution is a remote that irlingo does not have yet. With an ESP32, two IR receivers and [tools/ircapture.py](tools/ircapture.py), recording a remote's buttons takes a few minutes, see [Recording a remote](doc/recording.md). Then share it in one of these ways:

- **No git:** open the [Share a recorded remote](https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml) form and paste the capture file ircapture wrote. The remote is made and added for you.
- **A pull request from the GitHub website**, by uploading the files, or **with git**: add the remote, its capture file and a photo, see [Sharing a recorded remote](doc/recording.md#sharing-a-recorded-remote). The tests find the new recording on their own; no test needs changing.

Without the hardware, a LIRC file of the remote works too, see [Converting a LIRC configuration](doc/remotes.md#converting-a-lirc-configuration).

## A remote that works, or is missing

- **A remote worked for a device not listed** in [Remotes confirmed on devices](doc/remotes.md#remotes-confirmed-on-devices): tell us with the *Remote works on a device* issue form, giving the device's model and the buttons you tried. A photo of the remote control is welcome, see [Photos of remotes](doc/remotes.md#photos-of-remotes).
- **Your remote is not included** and you cannot record it: describe it with the *Missing remote* issue form. A remote written by hand or converted can be added by following [Adding a remote to irlingo](doc/development.md#adding-a-remote-to-irlingo); one with `tests` recorded from the real remote control is the most useful.
- Remotes with a `source` setting come from the LIRC database and are made again by the conversion check: fix those in `tools/lirc2irlingo.py`, not in the JSON file.

## Pull requests

[Development](doc/development.md) describes the source layout, how to build and test, and the code style. In short:

1. Fork the repository and branch from `master`.
2. Keep each pull request to one change, with tests for it.
3. Build and run the tests:

   ```
   cmake -B build
   cmake --build build
   ctest --test-dir build --output-on-failure
   ```

4. Format C and C++ code with clang-format 23.1.3 (`pip install clang-format==23.1.3`), and Python code with `ruff format`.
5. A change to the C core needs the same change in `custom_components/irlingo/encoder.py`, see [Home Assistant integration](doc/development.md#home-assistant-integration).
6. Update the documentation in `doc/` when you change what a user sees.

CI runs every test, coverage (95% is required), the formatting checks, the ESPHome compile and Home Assistant's checks on each pull request. New transmitter backends and support for more chips are especially welcome.

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE).

## Security issues

Do not report security issues in public issues: see the [security policy](SECURITY.md).
