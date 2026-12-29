#!/usr/bin/env python3
"""Check the descriptions in this collection: python3 check.py  (Python 3.11 or later, nothing to install)"""

import re
import sys
import tomllib
from pathlib import Path

MAX_FILE = 64 * 1024
MAX_CHANNELS = 128
DOES = {"switch", "dim", "blind", "heating", "key", "presence", "thermostat"}
GEAR = {"driver", "relay", "emergency", "buttons", "sensor", "supply", "other"}
MOUNTED = {"board", "wall", "ceiling", "inside"}
# Main numbers of the datapoint types that can be used.
TYPES = {*range(1, 23), 25, 26, 27, 29, 30, 232, 242, 251}

NEEDED = {"bus": str, "maker": str, "order_number": str, "name": str, "sources": [str]}
BOTH = {"mounted": str, "modules": float, "watts": float, "gtin": [str]}
KNX = {"maker_id": int, "bus_current": float, "secure": bool, "product_file": str, "channels": [dict]}
DALI = {"gear": str, "dali_version": int, "parts": [int], "addresses": int}
CHANNEL = {"names": str, "does": str}
OBJECT = {"name": str, "type": str, "flags": str}
SAID = {str: "text", int: "a whole number", float: "a number", bool: "true or false", dict: "a table"}


def fits(value, kind):
    if isinstance(kind, list):
        return isinstance(value, list) and all(fits(v, kind[0]) for v in value)
    if isinstance(value, bool):
        return kind is bool
    return isinstance(value, (int, float) if kind is float else kind)


def fields(table, needed, others, where=""):
    """What is missing, unknown or of the wrong kind."""
    known = {**needed, **others}
    for name in needed:
        if name not in table:
            yield f"{where}{name} is missing."
    for name, value in table.items():
        if name not in known:
            yield f"{where}{name} is not known here."
        elif not fits(value, known[name]):
            kind = known[name]
            said = f"a list of {SAID[kind[0]]}" if isinstance(kind, list) else SAID[kind]
            yield f"{where}{name} has to be {said}."


def slug(text):
    text = text.lower()
    for a, b in {"æ": "ae", "ä": "ae", "ø": "oe", "ö": "oe", "å": "aa", "ü": "ue"}.items():
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9.]+", "-", text).strip("-.")


def names(text):
    """The names that "A-H" or "Output 1-4" stands for."""
    text = text.strip()
    if m := re.fullmatch(r"(.* )?([0-9]+)-\s*([0-9]+)", text):
        a, b = int(m[2]), int(m[3])
        if not a <= b < a + MAX_CHANNELS:
            raise ValueError(f'"{text}" has no sense as names of channels.')
        return [f"{m[1] or ''}{n}" for n in range(a, b + 1)]
    if (m := re.fullmatch(r"(.* )?([A-Z])-\s*([A-Z])", text)) and m[2] <= m[3]:
        return [f"{m[1] or ''}{chr(n)}" for n in range(ord(m[2]), ord(m[3]) + 1)]
    return [text]


def is_gtin(text):
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", text):
        return False
    return sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(reversed(text))) % 10 == 0


def channels(device):
    seen = set()
    for channel in device.get("channels", []):
        wrong = list(fields(channel, CHANNEL, {"objects": [dict]}, "channels: "))
        yield from wrong
        if wrong:
            continue
        if channel["does"] not in DOES:
            yield f"does is one of {', '.join(sorted(DOES))}."
        try:
            all_names = names(channel["names"])
        except ValueError as e:
            yield str(e)
            continue
        for name in all_names:
            if not name or len(name.encode()) > 60 or name in seen:
                yield f'The channel "{name}" is there twice, or has no usable name.'
            seen.add(name)
        called = set()
        for o in channel.get("objects", []):
            wrong = list(fields(o, OBJECT, {}, "objects: "))
            yield from wrong
            if wrong:
                continue
            kind = re.fullmatch(r"([0-9]{1,5})\.([0-9]{1,5})", o["type"])
            if not kind or int(kind[1]) not in TYPES or int(kind[2]) > 65535:
                yield f"{o['type']} is no datapoint type such as 1.001."
            if not re.fullmatch(r"[CRWTU]+", o["flags"]):
                yield f"{o['flags']} are no flags such as CW or CRT."
            if not o["name"].strip() or len(o["name"].encode()) > 100 or o["name"] in called:
                yield f'The object "{o["name"]}" is there twice, or has no usable name.'
            called.add(o["name"])
    if not seen:
        yield "A KNX device needs channels that say what it does."
    if len(seen) > MAX_CHANNELS:
        yield "There are too many channels."


def problems(d):
    if d.get("bus") not in ("KNX", "DALI"):
        yield "bus is KNX or DALI."
        return
    knx = d["bus"] == "KNX"
    wrong = list(fields(d, NEEDED, {**BOTH, **(KNX if knx else DALI)}))
    yield from wrong
    if wrong:
        return
    for what in ("maker", "order_number", "name"):
        text = d[what]
        if not text or text != text.strip() or len(text) > 200 or re.search(r"[\x00-\x1f\x7f-\x9f]", text):
            yield f"{what} is empty or not one short line."
    if not slug(d["maker"]) or not slug(d["order_number"]):
        yield "maker and order_number need letters or digits."
    if not d["sources"]:
        yield "sources needs a page where others can check this."
    for page in d["sources"] + ([d["product_file"]] if "product_file" in d else []):
        if not re.fullmatch(r"https://[^\s.]*\.\S*", page) or len(page.encode()) > 500:
            yield f"{page} is no web address with https://."
    for what, most in (("modules", 40), ("watts", 5000)):
        if what in d and not 0 < d[what] <= most:
            yield f"{what} is not possible."
    for gtin in d.get("gtin", []):
        if not is_gtin(gtin):
            yield f"{gtin} is no valid GTIN."
    if "mounted" in d and d["mounted"] not in MOUNTED:
        yield f"mounted is one of {', '.join(sorted(MOUNTED))}."
    if knx:
        if "mounted" not in d:
            yield "mounted is missing."
        if not 0 <= d.get("bus_current", 0) <= 2000:
            yield "bus_current is not possible."
        if not 0 <= d.get("maker_id", 0) <= 65535:
            yield "maker_id is not possible."
        yield from channels(d)
    else:
        if d.get("gear") not in GEAR:
            yield f"gear is one of {', '.join(sorted(GEAR))}."
        if d.get("dali_version", 1) not in (1, 2):
            yield "dali_version is 1 or 2."
        if not 0 <= d.get("addresses", 0) <= 64:
            yield "addresses is more than a DALI line has."
        if any(not 101 <= p <= 399 for p in d.get("parts", [])):
            yield "parts are those of IEC 62386, from 101 to 399."


def check(file, place):
    if file.is_symlink() or file.suffix != ".toml" or len(place.parts) != 3:
        return ["Only descriptions belong here: <bus>/<maker>/<order number>.toml"]
    if file.stat().st_size > MAX_FILE:
        return ["It is too large for a description."]
    try:
        device = tomllib.loads(file.read_bytes().decode())
    except (ValueError, RecursionError) as e:
        return [str(e)]
    wrong = list(problems(device))
    if not wrong:
        path = f"{device['bus'].lower()}/{slug(device['maker'])}/{slug(device['order_number'])}.toml"
        if place.as_posix() != path:
            wrong.append(f"It has to be called {path}")
    return wrong


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    good = bad = 0
    for bus in ("knx", "dali"):
        for file in sorted((root / bus).rglob("*")):
            if file.is_dir() and not file.is_symlink():
                continue
            wrong = check(file, file.relative_to(root))
            good, bad = good + (not wrong), bad + bool(wrong)
            if wrong:
                print(file.relative_to(root), *wrong, sep="\n  ")
    print(f"{good} devices described, {bad} files cannot be used")
    return 1 if bad or not good else 0


if __name__ == "__main__":
    sys.exit(main())
