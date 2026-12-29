#!/usr/bin/env python3
"""Check the descriptions in this collection: python3 check.py  (Python 3.11 or later, nothing to install)"""

import re
import sys
import tomllib
from pathlib import Path

MAX_FILE = 64 * 1024
MAX_CHANNELS = 128
DOES = {"switch", "dim", "blind", "heating", "key", "presence", "thermostat", "weather"}
GEAR = {"driver", "relay", "emergency", "buttons", "sensor", "supply", "gateway", "controller", "interface", "other"}
SYSTEM = {"router", "coupler", "interface", "usb", "supply", "dali_gateway"}
MOUNTED = {"board", "wall", "ceiling", "inside"}
# Main numbers of the datapoint types that can be used.
TYPES = {*range(1, 23), 25, 26, 27, 29, 30, 232, 242, 251}

NEEDED = {"bus": str, "maker": str, "order_number": str, "name": str, "sources": [str]}
BOTH = {"mounted": str, "modules": float, "watts": float, "gtin": [str], "supplies": float, "lines": int}
KNX = {
    "maker_id": int, "bus_current": float, "secure": bool, "product_file": str, "channels": [dict],
    "objects": [dict], "not_simulated": [str], "system": str, "tunnels": int,
}
DALI = {"gear": str, "dali_version": int, "parts": [int], "addresses": int}
CHANNEL = {"names": str, "does": str}
OBJECT = {"name": str, "type": str, "flags": str}
OBJECT_MORE = {"number": int, "is": str, "when": dict}
SETTING = {"means": str, "name": str, "default": object}
SETTING_MORE = {"choices": dict, "unit": str, "range": [int], "when": dict}

# What a setting can mean, with its choices. Those without are times.
YES = {"no", "yes"}
MEANS = {
    "function": {"off", "switch", "staircase", "pulse"},
    "contact": {"open", "closed"},
    "on_delay": None, "off_delay": None,
    "central": YES,
    "report": {"never", "change", "change_and_lock", "always"},
    "report_every": None,
    "inverted": YES,
    "at_lock": {"off", "on", "keep"},
    "at_unlock": {"off", "on", "keep", "catch_up", "previous", "start"},
    "staircase_time": None,
    "extend": {"no", "restart", "add"},
    "manual_off": YES,
    "prewarning": {"no", "light", "object", "both"},
    "prewarning_off": None, "prewarning_time": None,
    "extra_switch": YES,
    "pulse_time": None,
    "pulse_again": YES,
    "pulse_pause": None,
}
IS = {"switch", "staircase", "pulse", "lock", "central", "state", "inverted_state", "prewarning"}
SAID = {str: "text", int: "a whole number", float: "a number", bool: "true or false", dict: "a table"}


def fits(value, kind):
    if kind is object:
        return True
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


def settings(all_settings):
    for i, s in enumerate(all_settings):
        what, choices, default = s["means"], s.get("choices", {}), s["default"]
        if not s["name"].strip() or len(s["name"]) > 200:
            yield f"{what} has no usable name."
        if MEANS[what]:
            if wrong := sorted(set(choices) - MEANS[what]):
                yield f"{what} cannot be {wrong[0]}, only {', '.join(sorted(MEANS[what]))}."
            if len(choices) < 2 or not isinstance(default, str) or default not in choices:
                yield f"{what} needs at least two choices, and one of them as default."
            if "unit" in s or "range" in s:
                yield f"{what} has choices, and no unit or range."
        else:
            limits = s.get("range", [])
            whole = isinstance(default, int) and not isinstance(default, bool)
            in_it = whole and len(limits) == 2 and 0 <= limits[0] < limits[1] <= 10_000_000 and limits[0] <= default <= limits[1]
            if choices or s.get("unit") not in ("ms", "s", "min") or not in_it:
                yield f"{what} is a time: it needs a unit, a range and a default in it."
        for other in all_settings[:i]:
            if other["means"] == what and not apart(other.get("when", {}), s.get("when", {})):
                yield f"{what} is there twice at the same time."


def apart(a, b):
    """The two conditions are never true together."""
    return any(k in b and not set(of) & set(b[k]) for k, of in a.items())


def condition(all_settings, what, when):
    for means, choices in when.items():
        of = [s for s in all_settings if s["means"] == means]
        if len(of) != 1:
            yield f"{what}: when needs {means} as one setting of the same channel."
            continue
        depends = of[0].get("when", {})
        if set(depends) - {"function"} or means == "function" and depends:
            yield f"{what}: {means} depends on others itself."
        if not choices or not all(c in of[0].get("choices", {}) for c in choices):
            yield f"{what}: {means} has no such choice."


def is_when(when):
    return all(k in MEANS and fits(v, [str]) for k, v in when.items())


def usable(table, needed, more, where):
    """Whether one setting or object is written well enough to look at the rest."""
    wrong = list(fields(table, needed, more, where))
    if not wrong and not is_when(table.get("when", {})):
        wrong.append(f"{where}when has settings with a list of their choices.")
    if not wrong and where == "settings: ":
        if table["means"] not in MEANS:
            wrong.append(f"means is one of {', '.join(MEANS)}.")
        elif not all(isinstance(t, str) for t in table.get("choices", {}).values()):
            wrong.append("choices have a text each.")
    return wrong


def group_objects(objects, whole):
    called = set()
    for o in objects:
        if whole and o.get("when"):
            yield "Objects of the whole device are always there, without when."
        if "is" in o and o["is"] not in IS:
            yield f"is is one of {', '.join(sorted(IS))}."
        elif "is" in o and (o["is"] == "central") != whole:
            yield "central is for objects of the whole device, and only that."
        if not 0 <= o.get("number", 0) <= 65535:
            yield "Object numbers go up to 65535."
        kind = re.fullmatch(r"([0-9]{1,5})\.([0-9]{1,5})", o["type"])
        if not kind or int(kind[1]) not in TYPES or int(kind[2]) > 65535:
            yield f"{o['type']} is no datapoint type such as 1.001."
        if not re.fullmatch(r"[CRWTU]+", o["flags"]):
            yield f"{o['flags']} are no flags such as CW or CRT."
        if not o["name"].strip() or len(o["name"].encode()) > 100 or o["name"] in called:
            yield f'The object "{o["name"]}" is there twice, or has no usable name.'
        called.add(o["name"])


def channels(device):
    of_all = device.get("objects", [])
    wrong = [w for o in of_all for w in usable(o, OBJECT, OBJECT_MORE, "objects: ")]
    for channel in device.get("channels", []):
        more = list(fields(channel, CHANNEL, {"objects": [dict], "settings": [dict], "apart": int}, "channels: "))
        if not more:
            more += [w for o in channel.get("objects", []) for w in usable(o, OBJECT, OBJECT_MORE, "objects: ")]
            more += [w for s in channel.get("settings", []) for w in usable(s, SETTING, SETTING_MORE, "settings: ")]
        wrong += more
    if wrong:
        yield from wrong
        return
    seen, numbers = set(), {}
    taken = [(o["number"], o) for o in of_all if "number" in o]
    for channel in device.get("channels", []):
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
        objects, all_settings, step = channel.get("objects", []), channel.get("settings", []), channel.get("apart", 0)
        if not 0 <= step <= 65535:
            yield "apart is not possible."
        yield from settings(all_settings)
        if not objects and (channel["does"] == "weather" or all_settings):
            yield f"{channel['names']} needs its objects."
        if all_settings and channel["does"] != "switch":
            yield "settings are only for channels that switch so far."
        numbered = [o for o in objects if "number" in o]
        if numbered and (len(numbered) < len(objects) or "apart" not in channel and len(all_names) > 1):
            yield "Either all objects have a number, with apart for several channels, or none."
        for one in all_settings + objects:
            yield from condition(all_settings, one["name"], one.get("when", {}))
        yield from group_objects(objects, False)
        taken += [(o["number"] + step * n, o) for n in range(len(all_names)) for o in numbered]
    yield from group_objects(of_all, True)
    for number, o in taken:
        if number > 65535:
            yield "Object numbers go up to 65535."
            break
        # The same number can stand for another object with other settings.
        for other in numbers.setdefault(number, []):
            if not apart(other.get("when", {}), o.get("when", {})):
                yield f"{other['name']} and {o['name']} both have number {number}."
        numbers[number].append(o)
    if "system" in device:
        if device["system"] not in SYSTEM:
            yield f"system is one of {', '.join(sorted(SYSTEM))}."
        if seen or of_all:
            yield "A system device has no channels or objects here."
    elif not seen:
        yield "A KNX device needs channels that say what it does."
    if len(seen) > MAX_CHANNELS:
        yield "There are too many channels."
    if len(notes := device.get("not_simulated", [])) > 40 or any(not t.strip() or len(t) > 200 for t in notes):
        yield "not_simulated has a few words for each thing."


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
    for what, most in (("modules", 40), ("watts", 5000), ("supplies", 5000)):
        if what in d and not 0 < d[what] <= most:
            yield f"{what} is not possible."
    for gtin in d.get("gtin", []):
        if not is_gtin(gtin):
            yield f"{gtin} is no valid GTIN."
    if "mounted" in d and d["mounted"] not in MOUNTED:
        yield f"mounted is one of {', '.join(sorted(MOUNTED))}."
    system, gear = d.get("system"), d.get("gear")
    if "supplies" in d and knx and system not in ("supply", "dali_gateway"):
        yield "supplies is for what powers a bus."
    joins = system == "dali_gateway" or gear in ("gateway", "controller", "interface")
    if "lines" in d and not (joins and 1 <= d["lines"] <= 64):
        yield "lines is how many DALI lines a gateway, controller or interface has."
    if "tunnels" in d and not (system in ("router", "interface") and 0 <= d["tunnels"] <= 255):
        yield "tunnels is for routers and interfaces."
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
