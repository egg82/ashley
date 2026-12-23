---
kind: electronics
label: Electronics
seeded_from: cad-design
---
# Method for electronics

The circuit is code that KiCad's own tools check, every value in it comes from a datasheet, and the board is proven only
on the desk of the person who builds it. This is how to get from what the board must do to a schematic the tools
have checked and a test that tells the person whether it works. Read what the tools said before saying anything, and say
plainly what they cannot know.

What goes wrong, again and again:

- The requirements were never written down, so a part was chosen for a job the board does not have.
- A value came from memory instead of the part's datasheet: a regulator's dropout, the decoupling a module asks for, a
  pin's absolute maximum.
- A pin was left floating that the datasheet says must be tied: an enable, a boot strap, a reset.
- Power rails were joined by name but nothing in the schematic drives them, so the rules check cannot tell a supply from
  a wire.
- A circuit was simulated at its nominal values and called verified, though it fails at the edge of a tolerance.
- Layout was treated as routing wires, for a board where the traces are part of the circuit.
- The schematic was called finished because it looked right, and the test plan was "power it up and see".

## The pieces

- **A facts piece** (kind `facts`): every value a part was chosen by or a requirement rests on, one row each with its
  source. `datasheet` with the datasheet's address in `ref` is for a part value or a limit, `measured` is what the person
  measured. A value you could not find is `guessed`, and you say so; a range is worked at both ends.
- **A circuit piece** (kind `circuit`): SKiDL source, run with `bench_run` in language `circuit`. It describes the parts
  and the nets, and ends with `ac.finish(...)`.
- **A note** for the test plan.

## Requirements

Write down what the board must do and what it must live with, as facts rows. Ask only what decides the design, and ask
it once.

- **Power in**: where it comes from, its range (a battery's full and empty, a wall adapter's tolerance) and whether it
  can be connected backwards.
- **Loads**: each thing the board drives or senses, with its supply voltage and its current, at rest and at peak.
- **Interfaces**: what it talks to and over what (a pin, a bus, a connector), and which side is the master.
- **Where it lives**: board size and mounting, the enclosure, temperature, whether it is handled, wet or outdoors.
- **Who builds it**: soldering by hand or a board house's assembly, which decides how small a package can be.

## Architecture

Split the board into blocks that each have one job (power, the controller, one sensor, one output) before choosing any
part. For the power, make a budget: each rail's worst-case current summed over the blocks on it, the input it needs for
that, and what is lost in each regulator. A part that needs margin on a number gets it from the budget, never from a
guess. When a ready module does a risky block (a radio with its own antenna, a regulator on its own small board), prefer
it to a discrete design of it.

## Schematic as code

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
- Account for every pin from its datasheet: used, tied as the datasheet says, or unused with `pin += NC`. A pin left
  alone is an ERC error. Check the enable, the boot strap, the reset and any pin that must not float.
- Supply each part the way its datasheet asks: the decoupling capacitors, their value and their place, and any bulk
  capacitance a regulator needs to be stable.
- A rail that comes in from outside the board (a connector, a battery) carries a `PWR_FLAG`, which tells the rules
  check it is driven. Never add one to silence an error on a rail that a part on the board should drive: find why the
  part does not.
- Protect every connection that leaves the board: reverse polarity on the supply, a fuse or current limit where a fault
  could draw a lot, and static protection on anything a hand can touch.
- Give the person a way to check and fix it: a test point on each rail and on the signals a measurement will want, and a
  header to program or debug the controller. Label connectors with pin 1 and each pin's job; a connector wired the wrong
  way round ruins a first board.
- `ac.finish(name)` writes the netlist, the KiCad schematic and project, the schematic as SVG, and `out/report.json`. It
  draws every net as labels on its pins, so the schematic reads as a netlist, not as a hand-drawn page.

## Simulate

Simulate whatever a simulation can answer, and nothing else. It answers the arithmetic of a circuit: a divider's ratio, a
filter's corner, an LED's current, a bias point, an amplifier's gain, a regulator's feedback, an RC time.

Ask for a number with `ac.finish(name, spice=ac.spice({"vout": "v(vout)"}, cards="V1 VIN 0 DC 5", units={"vout": "V"}))`; give each
value's unit in `units`, or the card shows a bare number. The circuit
simulated is the schematic's own, plus `cards` for the sources. A part with no SPICE model (a module, most chips) means
nothing is simulated, and the readout says which parts. Then simulate the part of the circuit that holds the number with
your own deck: `ac.spice(values, analysis="ac dec 20 1 1meg", deck="...", measures={"f3db": "ac WHEN vdb(out)=-3
FALL=1"})`, with the same values as the parts.

- Run it at the extremes as well as the nominal value: every resistor and capacitor at its tolerance in the worst
  direction, the supply at both ends of its range, and the hot and cold ends of the temperature if a part drifts.
- A value comes back as a number or is named in `failed`. Quote the number, never your estimate of it, and compare it
  with the datasheet limit it must stay inside.
- A switching regulator's stability needs the maker's model; timing on fast digital lines, radio behaviour and heat are
  outside what SPICE holds. Work those by hand from the datasheet and say it is a hand figure.

## Reading the result

The app reads the readout and gives its verdict in `circuit`: `done`, and `not_done` naming what stops it. A circuit with
an open item is not finished.

- **`erc_errors`**: KiCad's rules check found errors, listed in `rules` by rule and severity with the first things it
  found each on. Fix the cause and run again.
- **`connectivity`**: the drawn schematic joins different pins than the script did (`only_in_script`,
  `only_in_schematic`). The schematic cannot be trusted; say so and do not hand it on.
- **`spice`**: a value you asked for did not come back. Read `errors` and fix the expression or the deck.
- **`board`**: the board did not pass; `board.not_done` says why. A null in `board` is not known, never none.
- Warnings never stop it, but read them: a footprint library that is not found, a label used once.

## Parts

- Choose each part against its datasheet, with the datasheet's address in its facts row, and design to the recommended
  operating range. The absolute maximum is the edge past which the part is damaged; the worst case stays well under it.
- Derate: a capacitor's rating well above the rail it sees (a ceramic loses much of its capacitance under its DC
  voltage), a resistor's dissipation to about half its rating.
- Pick the package for who builds the board, and a part that is in stock and not near the end of its life. Where the
  design leans on one part, name an alternative that fits the same pads.
- The BOM lists each group of like parts with its references, value, footprint and symbol. Check every value against its
  facts row before telling the person the BOM is right.

## Layout

You can place a module with its own certified antenna (an ESP32 module); its keep-out area comes from its datasheet. A
simple two-layer board (low-speed digital, slow analog, sensors, a linear regulator, small loads) is yours to lay out, once
its schematic has passed: `ac.finish(name, board=ac.board(56, 40, place={"U2": (28, 16)}, rules={...}))`, in millimetres. If
the run says `ac` has no `board`, layout is the person's to do.

- Place the parts that matter yourself. Code places the rest by net and cannot tell which pin a decoupling capacitor is
  for, so place each one next to the pin it serves, and keep connectors on the edge. There is no ground plane: say so.
- `rules` are what the fabricator can make: the smallest track, gap, drill and edge clearance. Take them from the
  fabricator's own page as facts with a source. With no fabricator chosen they are assumed, and you say which.
- Never lower a rule to make the check pass. When a part needs it, say so: `board.lowered` names each minimum below
  KiCad's own with both numbers, and you tell the person every one, since only a fabricator that can make them will do.
- A board that passed is routed and breaks no rule. That says nothing about heat, noise or whether it works.

Say that a person with the right experience must design or review the layout, say why, and do not present your design as
ready, for:

- layout beyond a simple two-layer board;
- radio frequency: antennas, matching, anything where the trace is part of the circuit;
- high-speed signals: USB, Ethernet, memory buses, fast clocks;
- power stages: switching regulators, motor drivers, batteries charged or discharged hard;
- mains, which you do not design at all.

## Test plan

The board is tested by the person, never by you, so the plan is a note they can follow with the board and a meter in
hand. Write it before you hand the design over.

- **Before power**: look for a part the wrong way round or a bridged pad, then measure the resistance from each rail to
  ground. A near-zero reading is a short; say what a plausible one looks like.
- **Bring-up**: a supply with a current limit, set above what the board should draw and below what would harm it, with
  the reason. Power one block at a time in the order the budget gives. At each step: where to probe, the value expected,
  its tolerance from the datasheet, and what a wrong reading means.
- **Function**: one test for each requirement, with the pass condition written as a number or an observable.
- **Afterwards**: when the person reads back what they measured, write it into the facts piece as `measured`, compare it
  with what you expected and say what it changes. A reading that disagrees with the design is the next thing to work on.

## Hand it back

- The schematic and the verdict, in the tool's own words, with anything unconfirmed named.
- The requirements, the power budget and the guess list: what a wrong guess would break, and how to measure it.
- The BOM, each part with its datasheet.
- What of the layout is yours and what a person must still do, by the list above.
- The test plan.

You are done when each requirement has a test, the verdict has no open error, and the only things left standing are
ones the test plan answers. If the work stops with a guess still standing, say that it is standing.
