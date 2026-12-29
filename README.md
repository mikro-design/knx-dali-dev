# Open descriptions of KNX and DALI devices

One small text file for each device, that anybody may read, use, correct and add to. Free for every
purpose, also in other tools (CC0, see `LICENSE`).

## Add a device

1. Copy a file of a similar device to `knx/<maker>/<order number>.toml` or
   `dali/<maker>/<order number>.toml`, in small letters, with `-` for anything but letters, digits
   and points.
2. Change it to what the maker's data sheet says. Leave out what it does not say.
3. Run `python3 check.py` (Python 3.11 or later, nothing to install). It says what is wrong, also with
   the name of the file. The same check runs on every pull request.
4. Send it as a pull request.

A KNX device:

```toml
bus = "KNX"
maker = "Example"
order_number = "SA-8"
name = "Switching actuator, 8 outputs, 16 A"
mounted = "board"             # board, wall, ceiling or inside
modules = 8                   # width in a board
bus_current = 10              # mA from the bus
secure = false                # KNX Data Secure
maker_id = 250                # number at the KNX Association, if known
product_file = "https://…"    # where the maker offers its .knxprod
sources = ["https://…"]       # where others can check this

[[channels]]
names = "A-H"                 # as printed on it: "A-H", "Output 1-4" or one name
does = "switch"               # switch, dim, blind, heating, key, presence or thermostat
```

Its group objects can be added when they are known. Without them the usual ones are meant.

```toml
[[channels.objects]]
name = "Switch"
type = "1.001"                # datapoint type
flags = "CW"                  # C, R, W, T, U
```

A DALI device:

```toml
bus = "DALI"
maker = "Example"
order_number = "LD-50"
name = "LED driver, 50 W, tunable white"
gear = "driver"               # driver, relay, emergency, buttons, sensor, supply or other
gtin = ["4006381333931"]
dali_version = 2
parts = [101, 102, 207, 209]  # of IEC 62386
watts = 50
sources = ["https://…"]
```

## What does not belong here

- **Product files of makers (.knxprod), or texts and pictures from them.** They belong to the maker.
  Link to the page where they are offered.
- **Guesses.** Everything has to be on a page under `sources`.

## What can be done with it

A KNX device can be planned, linked, counted, ordered and tried in a simulated building. To program
the real one, its maker's product file is needed as well. A DALI device has no such file: it is found
on its line and works with any controller.
