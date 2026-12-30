#!/usr/bin/env python3
"""Turn a "Share a recorded remote" issue into a remote for irlingo.

Reads the issue's body (the issue form's markdown), derives the remote from
its capture file with ir2irlingo, as recording in Home Assistant does, and
checks it. When irlingo already has a remote sending the same key codes it
says which; otherwise it writes conf/remotes/MANUFACTURER/NAME.json and
tests/ircapture/NAME.jsonl. Prints a markdown summary for the issue, and
writes "name=..." and "added=true|false" to $GITHUB_OUTPUT when set.

  tools/shared_remote.py --body issue.md [--number 12]
"""

import argparse
import base64
import importlib.util
import json
import os
import re
import sys
import tempfile
import types
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The Home Assistant integration's code (ROOT is where remotes are written)
INTEGRATION = ROOT / "custom_components" / "irlingo"
sys.path.insert(0, str(ROOT / "tools"))
import ir2irlingo  # noqa: E402

NO_RESPONSE = "_No response_"


def integration_module(name):
    """A module of the Home Assistant integration that needs no Home Assistant."""
    package = "irlingo_integration"
    if package not in sys.modules:
        module = types.ModuleType(package)
        module.__path__ = [str(INTEGRATION)]
        sys.modules[package] = module
    spec = importlib.util.spec_from_file_location(
        "%s.%s" % (package, name), INTEGRATION / ("%s.py" % name))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SharedRemoteError(Exception):
    pass


def issue_fields(body):
    """The issue form's answers by label."""
    fields = {}
    for match in re.finditer(r"^### (.+?)\s*$(.*?)(?=^### |\Z)", body, re.M | re.S):
        value = match.group(2).strip()
        fenced = re.match(r"^```[a-z]*\n(.*?)\n?```$", value, re.S)
        if fenced:
            value = fenced.group(1).strip()
        fields[match.group(1).strip()] = "" if value == NO_RESPONSE else value
    return fields


def safe(text):
    return "_".join(re.findall(r"[A-Za-z0-9.+-]+", text))


def remote_name(fields, header):
    """manufacturer/NAME: from the form's Manufacturer and Device, else from
    the capture file's header when Home Assistant or irlingo --record
    recorded it, else (older
    forms) from the remote control's brand and model or the device."""
    match = re.match(r"^(\S+) (\S+), recorded (?:in Home Assistant|on a Raspberry Pi)", header)
    if fields.get("Manufacturer") and fields.get("Device"):
        manufacturer, model = safe(fields["Manufacturer"]).lower(), safe(fields["Device"])
    elif match:
        manufacturer, model = safe(match.group(1)).lower(), safe(match.group(2))
    else:
        words = (fields.get("Remote control") or fields.get("Device") or "").split()
        if len(words) >= 2:
            manufacturer, model = safe(words[0]).lower(), safe(" ".join(words[1:]))
        else:
            manufacturer, model = "generic", safe(" ".join(words))
    if not manufacturer or not model:
        raise SharedRemoteError("the remote needs a name: fill in Manufacturer and Device")
    return manufacturer, model


TYPES = ("climate", "tv", "settopbox", "player", "audio", "projector", "computer", "fan", "light", "other")


def remote_types(fields, header):
    """The types from the form's Type, else from the end of the capture
    file's first line (Home Assistant puts them there), else other."""
    text = fields.get("Type", "").lower()
    if not text:
        match = re.search(r"; types: ([a-z, ]+)$", header)
        text = match.group(1) if match else ""
    found = [t for t in re.split(r"[^a-z]+", text) if t in TYPES]
    return list(dict.fromkeys(found)) or ["other"]


def unpack(text):
    """The capture file, unpacked when Home Assistant's link carried it
    compressed: a first line saying so, then zlib in base64url."""
    lines = text.strip().splitlines()
    if not lines or not lines[0].startswith("# irlingo capture file, compressed"):
        return text
    packed = "".join(line.strip() for line in lines[1:])
    try:
        return zlib.decompress(base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4))).decode("utf-8").strip()
    except (ValueError, zlib.error) as e:
        raise SharedRemoteError("the compressed capture file cannot be unpacked: %s" % e)


def unique_model(model):
    """The model, made unique among every manufacturer's remotes and the
    recordings in tests/ircapture."""
    taken = {p.stem.lower() for p in (ROOT / "conf" / "remotes").glob("*/*.json")}
    taken |= {p.stem.lower() for p in (ROOT / "tests" / "ircapture").glob("*.jsonl")}
    name, number = model, 2
    while name.lower() in taken:
        name, number = "%s_%d" % (model, number), number + 1
    return name


# Whether already_in_irlingo() compares with the remotes converted from SmartIR
# that keep more than 50 codes whole too, which the tests leave out for speed
KEPT_WHOLE = True


def already_in_irlingo(captures):
    """irlingo's remote sending the codes of the captures, if any: the
    remote's key for each recorded one, or for an air conditioner's
    settings none."""
    if any(list(c["features"]) != ["key"] for c in captures):
        record = integration_module("record")
        recording = record.SettingsRecording("", [(dict(c["features"]), c["durations"]) for c in captures])
        remotes = []
        for path in sorted((ROOT / "conf" / "remotes").glob("*/hvac_*.json")):
            data = json.loads(path.read_text())
            source = data.get("source")
            if not KEPT_WHOLE and isinstance(source, dict) and source.get("whole", 0) > 50:
                continue
            remotes.append(("%s/%s" % (path.parent.name, path.stem), data))
        found = integration_module("improve").alternatives(remotes, recording)
        return (found[0], {}) if found else None
    released = integration_module("released")
    codes = [(c["features"]["key"], c["durations"]) for c in captures if not c.get("toggled")]
    return released.find_released(codes)


def derive(captures, description):
    """The remote, as recording in Home Assistant derives it."""
    error = "no remote"
    for fallback in (False, True):
        try:
            remote, failures = ir2irlingo.build_remote(captures, description, fallback=fallback)
        except ir2irlingo.Ir2IrlingoError as e:
            error = str(e)
            continue
        if not failures:
            missed = ir2irlingo.check_remote(remote, captures)
            if missed:
                raise SharedRemoteError("the remote does not send the durations of %s"
                                        % ", ".join(dict(c["features"]).__repr__() for c in missed[:5]))
            return remote
        error = "%d captures are not reproduced" % len(failures)
    raise SharedRemoteError(error)


def run(body, number=None):
    """(summary, name or None when nothing was added)"""
    fields = issue_fields(body)
    text = unpack(fields.get("Capture file", ""))
    if not text:
        raise SharedRemoteError("the issue has no capture file")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "captures.jsonl")
        with open(path, "w") as f:
            f.write(text + "\n")
        try:
            captures = ir2irlingo.load_captures([path])
        except ir2irlingo.Ir2IrlingoError as e:
            raise SharedRemoteError("the capture file cannot be read: %s" % str(e).replace(path, "line"))
    header = next((line[1:].strip() for line in text.splitlines() if line.startswith("#")), "")
    improving = integration_module("improve").improved_remote(header)
    if improving is not None:
        return improve_remote(improving, text, header, number)

    found = already_in_irlingo(captures)
    if found is not None:
        name, keys = found
        mapping = " (%s)" % ", ".join("%s → %s" % (k, v) for k, v in keys.items()) if keys else ""
        return ("irlingo already has a remote sending these codes: **%s**%s. Choose it in Home "
                "Assistant, or with `irlingo` on a Raspberry Pi, instead of the recorded one." % (name, mapping)), None

    manufacturer, model = remote_name(fields, header)
    model = unique_model(model)
    device = "%s %s" % (manufacturer, model) if fields.get("Manufacturer") else fields.get("Device") or "%s %s" % (manufacturer, model)
    description = "%s, recorded%s" % (device, " (issue #%s)" % number if number else "")
    remote = derive(captures, description)
    ordered = {"description": remote.pop("description"), "types": remote_types(fields, header)}
    ordered.update(remote)
    target = ROOT / "conf" / "remotes" / manufacturer / ("%s.json" % model)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(ir2irlingo.to_json(ordered) + "\n")
    (ROOT / "tests" / "ircapture" / ("%s.jsonl" % model)).write_text(text + "\n")
    keys = sorted({c["features"].get("key", "") for c in captures} - {""})
    summary = ("The remote is made from the capture file: **%s/%s**, %d captures%s. It sends every "
               "code as recorded, within 20 %%. A pull request adds it; once released, every irlingo "
               "installation has it." % (manufacturer, model, len(captures),
                                          ", keys " + ", ".join(keys) if keys else ""))
    return summary, "%s/%s" % (manufacturer, model)


def improved(body):
    """Whether an issue's capture file improves one of irlingo's remotes."""
    text = unpack(issue_fields(body).get("Capture file", ""))
    header = next((line[1:].strip() for line in text.splitlines() if line.startswith("#")), "")
    return integration_module("improve").improved_remote(header) is not None


def improve_remote(name, text, header, number=None):
    """A recording improving one of irlingo's remotes: the remote with the
    keys added and corrected, and the recording in tests/improvements, where
    tests/test_shared_remote.py checks that the remote sends every key of it."""
    improve = integration_module("improve")
    record = integration_module("record")
    manufacturer, model = name.split("/")
    if safe(manufacturer).lower() != manufacturer or safe(model) != model:
        raise SharedRemoteError("%s is not a remote's name" % name)
    target = ROOT / "conf" / "remotes" / manufacturer / ("%s.json" % model)
    if not target.is_file():
        raise SharedRemoteError("irlingo has no remote %s to improve" % name)
    try:
        if record.is_settings(text):
            recording = record.parse_settings(text)
            result = improve.improve_settings(json.loads(target.read_text()), name, recording)
        else:
            recording = record.parse_captures(text)
            result = improve.improve(json.loads(target.read_text()), name, recording)
    except (record.RecordError, improve.ImproveError, ValueError) as e:
        raise SharedRemoteError("the recording cannot improve %s: %s" % (name, e))
    if result.changed:
        target.write_text(ir2irlingo.to_json(result.data) + "\n")
    folder = ROOT / "tests" / "improvements" / manufacturer
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%s-%s.jsonl" % (model, number or "shared"))).write_text(text.strip() + "\n")
    what = "improves" if result.changed else ("confirms settings of" if result.settings else "confirms keys of")
    summary = ("The recording %s **%s**. %s A pull request %s; once released, every irlingo installation "
               "has it." % (what, name, improve.summary(result),
                            "changes the remote and adds the recording as a test" if result.changed
                            else "adds the recording as a test"))
    return summary, name


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--body", required=True, help="file with the issue's body")
    p.add_argument("--number", help="the issue's number")
    args = p.parse_args(argv)
    with open(args.body) as f:
        body = f.read()
    try:
        summary, name = run(body, args.number)
    except SharedRemoteError as e:
        summary, name = "The remote could not be made: %s. Check the capture file, or record it again." % e, None
    print(summary)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a") as f:
            f.write("name=%s\nadded=%s\n" % (name or "", "true" if name else "false"))
            f.write("title=%s\n" % (("Improve the remote %s" if improved(body) else "Add the shared remote %s") % (name or "")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
