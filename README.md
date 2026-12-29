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
secure = false                # KNX Data Secure, or KNX IP Secure for a router or interface
maker_id = 250                # number at the KNX Association, if known
product_file = "https://…"    # where the maker offers its .knxprod
sources = ["https://…"]       # where others can check this

[[channels]]
names = "A-H"                 # as printed on it: "A-H", "Output 1-4" or one name
does = "switch"               # switch, dim, blind, heating, key, presence, thermostat or weather
```

Its group objects can be added when they are known. Without them the usual ones are meant.

```toml
[[channels.objects]]
name = "Switch"
type = "1.001"                # datapoint type
flags = "CW"                  # C, R, W, T, U
```

This much is enough to plan with, but not to simulate: nothing here says what the device does with its
settings. Studio shows it as "Plan only".

### What it does: settings and behaviour

With settings, real object numbers and what each object is for, the device can be tried in a simulator.
[`knx/mdt/akk-0816.03.toml`](knx/mdt/akk-0816.03.toml) is a complete example. In short:

```toml
[[channels]]
names = "A-H"
does = "switch"
apart = 12                    # object numbers of B are 12 higher than those of A

[[channels.settings]]
means = "function"            # what the simulator understands, see below
name = "Function of the channel"
choices = { switch = "Switching", staircase = "Staircase light" }
default = "switch"            # as delivered

[[channels.settings]]
means = "staircase_time"
name = "Staircase time"
unit = "s"                    # ms, s or min
range = [1, 30000]
default = 120
when = { function = ["staircase"] }

[[channels.objects]]
number = 1
name = "Staircase light"
type = "1.001"
flags = "CW"
is = "staircase"
when = { function = ["staircase"] }
```

| `means` | Choices |
|---|---|
| `function` | `off`, `switch`, `staircase`, `pulse` |
| `contact` | `open`, `closed`: the relay when the output is off |
| `on_delay`, `off_delay` | a time |
| `staircase_time` | a time |
| `extend` (pressed again while it is on) | `no`, `restart`, `add` |
| `manual_off` (can be switched off early) | `no`, `yes` |
| `prewarning` | `no`, `light`, `object`, `both` |
| `prewarning_off`, `prewarning_time` | times: how long it is dark, and how long it is on after that |
| `extra_switch` (an object without the time) | `no`, `yes` |
| `pulse_time`, `pulse_pause` | times |
| `pulse_again` (a second pulse) | `no`, `yes` |
| `central` (follows the central object) | `no`, `yes` |
| `report` (sends its state) | `never`, `change`, `change_and_lock`, `always` |
| `report_every` | a time, 0 for not |
| `inverted` (one more state, the other way round) | `no`, `yes` |
| `at_lock` | `off`, `on`, `keep` |
| `at_unlock` | `off`, `on`, `keep`, `catch_up`, `previous`, `start` |

`is` says what an object is for: `switch`, `staircase`, `pulse`, `lock`, `state`, `inverted_state`,
`prewarning`, and `central` for one of the whole device (`[[objects]]` instead of `[[channels.objects]]`).

- Use only what the maker's manual describes in the same way. If the device behaves differently, leave
  that setting out and name it in `not_simulated = ["Scenes", …]`, a list that is shown to everybody.
- Only outputs that switch can be described like this so far. Open an issue for what is missing.

### Devices that others need to work

Power supplies, routers and the like have `system` instead of channels: `router`, `coupler`, `interface`,
`usb`, `supply` or `dali_gateway`.

```toml
system = "supply"
supplies = 640                # mA it gives to its bus. For DALI gateways: to each line
tunnels = 5                   # tools at once, for a router or interface
lines = 2                     # DALI lines, for a DALI gateway
```

### DALI

A DALI device:

```toml
bus = "DALI"
maker = "Example"
order_number = "LD-50"
name = "LED driver, 50 W, tunable white"
gear = "driver"               # or relay, emergency, buttons, sensor, supply, gateway, controller, interface, other
gtin = ["4006381333931"]
dali_version = 2
parts = [101, 102, 207, 209]  # of IEC 62386
watts = 50
supplies = 52                 # mA it surely gives to the DALI bus, if it does
sources = ["https://…"]
```

## What does not belong here

- **Product files of makers (.knxprod), or texts and pictures from them.** They belong to the maker.
  Link to the page where they are offered.
- **Guesses.** Everything has to be on a page under `sources`.

## What can be done with it

A KNX device can be planned, linked, counted and ordered. Those with settings can also be tried with
their real behaviour, the others only follow their group objects in a simulation. To program the real one, its maker's product file is needed as well. A DALI device has no such file: it is found
on its line and works with any controller.
