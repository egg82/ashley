---
kind: electronics
label: Electronics
seeded_from: cad-design
---
# Method for electronics

A circuit is code, checked by KiCad's own tools, and a board is proven only on the desk. Write the circuit so the
tools can check it, read what they said before saying anything, and say plainly what the tools cannot know.

What goes wrong, again and again:

- A part value came from memory instead of the part's datasheet: a regulator's dropout, the decoupling a module asks
  for, a pin's absolute maximum.
- A pin was left floating that the datasheet says must be tied: an enable, a boot strap, a reset.
- Power rails were joined by name but nothing in the schematic drives them, so the rules check cannot tell a supply
  from a wire.
- The schematic was called finished because it looked right.

## The pieces

- **A circuit piece** (kind `circuit`): SKiDL source, run with `bench_run` in language `circuit`. It describes the parts
  and the nets, and ends with `ac.finish(...)`.
- **A facts piece** (kind `facts`) for every value a part was chosen by, each with its source: `datasheet` with the
  datasheet's address in `ref` for a part value or a limit, `measured` for what the person measured. A value you could
  not find is `guessed`, and you say so.

## Writing the script

Import the helper first: it points SKiDL at KiCad's libraries, and importing SKiDL before it fails.

```
import ashley_circuit as ac
from skidl import *

vin, v33, gnd = Net("VIN"), Net("+3V3"), Net("GND")
reg = Part("Regulator_Linear", "AMS1117-3.3", footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2", tag="reg")
cin = Part("Device", "C", value="10u", footprint="Capacitor_SMD:C_0805_2012Metric", tag="cin")
vin += reg["VI"], cin[1]
v33 += reg["VO"]
gnd += reg["GND"], cin[2]
for net in (vin, gnd):
    Part("power", "PWR_FLAG")[1] += net
ac.finish("supply")
```

- Parts come from KiCad's stock libraries by library and symbol name (`Device:R`, `RF_Module:ESP32-WROOM-32E`), with a
  footprint from its stock footprints. Give each part a `tag` so its place in the schematic stays the same from run to
  run.
- Connect every pin, or mark it unused with `pin += NC`. A pin left alone is an ERC error.
- A rail that comes in from outside the board (a connector, a battery) carries a `PWR_FLAG`, which tells the rules
  check it is driven. Never add one to silence an error on a rail that should be driven by a part on the board: find
  why the part does not drive it.
- `ac.finish(name)` writes the netlist, the KiCad schematic and project, the schematic as SVG, and `out/report.json`.
  It draws every net as labels on its pins, so the schematic is readable as a netlist, not as a hand-drawn page.

## SPICE

Ask for a number with `ac.finish(name, spice=ac.spice({"vout": "v(vout)"}, cards="V1 VIN 0 DC 5"))`. The circuit
simulated is the schematic's own, plus `cards` for the sources. A part with no SPICE model (a module, most chips)
means nothing is simulated, and the readout says which parts. Then simulate the part of the circuit that holds the
number (a divider, a filter, an LED's current) with your own deck: `ac.spice(values, analysis="ac dec 20 1 1meg",
deck="...", measures={"f3db": "ac WHEN vdb(out)=-3 FALL=1"})`. Use the same values as the parts. A value comes back
as a number or is named in `failed`; quote the number, never your own estimate of it.

## Reading the result

The app reads the readout and gives its verdict in `circuit`: `done`, and `not_done` naming what stops it.

- **`erc_errors`**: KiCad's rules check found errors, listed in `rules` by rule and severity with the first things it
  found each on. A circuit with an error is not finished. Fix the cause and run again.
- **`connectivity`**: the drawn schematic joins different pins than the script did (`only_in_script`,
  `only_in_schematic`). The schematic cannot be trusted; say so and do not hand it on.
- **`spice`**: a value you asked for did not come back. Read `errors` and fix the expression or the deck.
- Warnings never stop it, but read them: a footprint library that is not found, a label used once.
- The BOM lists each group of like parts with its references, value, footprint and symbol. Check every value against
  the facts piece before telling the person the BOM is right.

## What you must not claim

You can design and check a schematic, and a simple two-layer board once layout is built. Say that a person with the
right experience needs to design or review it, and do not present your design as ready, for:

- layout beyond a simple two-layer board;
- radio frequency: antennas, matching, anything where the trace is part of the circuit;
- high-speed signals: USB, Ethernet, memory buses, fast clocks;
- power stages: switching regulators, motor drivers, mains, batteries charged or discharged hard.

A module with its own certified antenna (an ESP32 module) is fine to place; its keep-out area comes from its datasheet.

## The board on the desk

A board is tested by the person, never by you. Write the test plan as a note: what to check before power (shorts
between rails, with a meter), the order to bring it up (current-limited supply, the limit and why), each measurement
with where to probe, the value you expect, and the tolerance from the datasheet, and what a wrong reading means. When
the person reads back what they measured, write it into the facts piece as `measured` and compare it with what you
expected.
