"""Sharing a recorded remote: the link to irlingo's "Share a recorded remote"
issue form, filled in with the remote and its capture file. Used by the
integration's Share button and by `irlingo --share` on a Raspberry Pi, so it
needs nothing from Home Assistant."""

from __future__ import annotations

import base64
import json
from urllib.parse import quote, urlencode
import zlib

SHARE_URL = "https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml"

# Links to the sharing form carry the capture file when it fits: GitHub answers
# 414 to links of more than about 8,000 characters
MAX_URL = 8000


def _quote(text: str, safe: str = "", encoding: str | None = None, errors: str | None = None) -> str:
    """Commas and colons, the most of a capture file, stay as they are."""
    return quote(text, safe=",:", encoding=encoding, errors=errors)


def _compact(captures: str) -> str:
    """The capture file without the spaces in its JSON lines."""
    lines = []
    for line in captures.strip().splitlines():
        if line.strip() and not line.startswith("#"):
            line = json.dumps(json.loads(line), separators=(",", ":"))
        lines.append(line)
    return "\n".join(lines) + "\n"


# The first line of a compressed capture file, which the GitHub Action unpacks
COMPRESSED = "# irlingo capture file, compressed (zlib, base64url): the GitHub Action unpacks it"


def compress(captures: str) -> str:
    """The capture file compressed, in lines of 76 characters that links
    carry as they are: less than half as long."""
    packed = base64.urlsafe_b64encode(zlib.compress(captures.encode("utf-8"), 9)).decode("ascii").rstrip("=")
    return "\n".join([COMPRESSED, *(packed[i : i + 76] for i in range(0, len(packed), 76))]) + "\n"


def with_types(captures: str, types: list[str]) -> str:
    """The capture file with the remote's types at the end of its first
    line, for the remote made from the shared file."""
    lines = captures.split("\n")
    if types and lines and lines[0].startswith("#") and "; types: " not in lines[0]:
        lines[0] += "; types: " + ", ".join(types)
    return "\n".join(lines)


def share_url(
    name: str, keys: list[str], captures: str, types: list[str] | None = None, title: str = "Recorded remote"
) -> tuple[str, bool]:
    """The form sharing a recorded remote, or an improvement of one of
    irlingo's, filled in, and whether the capture file went along."""
    manufacturer, model = name.split("/")
    fields = {
        "title": f"{title}: {manufacturer} {model}",
        "manufacturer": manufacturer,
        "device": model,
        "type": ", ".join(types or []),
        "buttons": "\n".join(f"{key}: " for key in keys),
    }
    url = f"{SHARE_URL}&{urlencode(fields, quote_via=_quote)}"
    # Readable when it fits, else compressed, else copied by hand
    compact = _compact(captures)
    for text in (compact, compress(compact)):
        with_captures = f"{url}&{urlencode({'captures': text}, quote_via=_quote)}"
        if len(with_captures) <= MAX_URL:
            return with_captures, True
    return url, False
