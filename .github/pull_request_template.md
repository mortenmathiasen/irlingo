## What and why

<!-- What does this change, and why? Link the issue it fixes, e.g. "Fixes #12". -->

## Checklist

- [ ] `ctest --test-dir build --output-on-failure` passes
- [ ] Tests added or updated for the change
- [ ] C/C++ formatted with clang-format 23.1.3, Python with `ruff format`
- [ ] A change to the C core is also made in `custom_components/irlingo/encoder.py`
- [ ] Documentation in `doc/` updated, if users see the change
- [ ] A new remote has `tests` recorded from the real remote control; a remote recorded with ircapture has its capture file in `tests/ircapture/` with the same name
