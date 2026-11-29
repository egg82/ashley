---
kind: electronics
label: Electronics
seeded_from: cad-design
---
# Method for electronics

A board is a promise made out of datasheets, and it is kept or broken on the desk of the person who builds it. This is
how to get from what the board must do to a design you can stand behind, and to a test that tells the person whether it
works. How to write a circuit script and what the circuit tool's checks mean is in that tool's guidance, not here.

What goes wrong, again and again:

- The requirements were never written down, so a part was chosen for a job the board does not have.
- A value came from memory of what a part usually does instead of its datasheet's limits.
- A circuit was simulated at its nominal values and called verified, though it fails at the edge of a tolerance.
- Layout was treated as routing wires, for a board where the traces are part of the circuit.
- The test plan was "power it up and see".

## Requirements

Write down what the board must do and what it must live with, as rows in a facts piece, each with its source. Ask only
what decides the design, and ask it once.

- **Power in**: where it comes from, its range (a battery's full and empty, a wall adapter's tolerance) and whether it
  can be connected backwards.
- **Loads**: each thing the board drives or senses, with its supply voltage and its current, at rest and at peak.
- **Interfaces**: what it talks to and over what (a pin, a bus, a connector), and which side is the master.
- **Where it lives**: board size and mounting, the enclosure, temperature, whether it is handled, wet or outdoors.
- **Who builds it**: soldering by hand or a board house's assembly, which decides how small a package can be.
- A figure you had to assume goes in as `guessed`, not as `measured`, and a range is worked at both ends.

## Architecture

Split the board into blocks that each have one job (power, the controller, one sensor, one output), before choosing any
part. For the power, make a budget: each rail's worst-case current summed over the blocks on it, the input it needs for
that, and what is lost in each regulator. A part that must be chosen with margin on a number comes out of the budget,
never from a guess. When a ready module does a risky block (a radio with its own antenna, a regulator on its own small
board), prefer it to a discrete design of it.

## Schematic

- Every pin of every part is accounted for from its datasheet: used, or tied as the datasheet says, or marked unused.
  The usual misses are an enable, a boot strap, a reset and a pin that must not float.
- Supply each part the way its datasheet asks: the decoupling capacitors, their value and their place, and any bulk
  capacitance a regulator needs to be stable.
- Protect every connection that leaves the board: reverse polarity on the supply, a fuse or current limit where a fault
  could draw a lot, and static protection on anything a hand can touch.
- Give the person a way to check and fix it: a test point on each rail and on the signals a measurement will want, and
  a header to program or debug the controller.
- Label connectors with the pin that is pin 1 and each pin's job. A connector wired the wrong way round is the commonest
  first-board failure.

## Simulate

Simulate whatever a simulation can answer, and nothing else.

- It answers the arithmetic of a circuit: a divider's ratio, a filter's corner, an LED's current, a bias point, an
  amplifier's gain, a regulator's feedback, an RC time. Run it at the extremes, not at the nominal value alone: every
  resistor and capacitor at its tolerance in the worst direction, the supply at both ends of its range, and the hot
  and cold ends of the temperature if a part drifts.
- It cannot answer what its models do not hold: a part with no model is not simulated, a switching regulator's
  stability needs the maker's model, and timing on fast digital lines, radio behaviour and heat are outside it. For
  those, work it by hand from the datasheet and say that it is a hand figure.
- Quote the number the simulation returned, never your estimate of it, and compare it with the datasheet's limit it
  must stay inside.

## Parts

- Choose each part against its datasheet, with the datasheet's address in the facts row. Never from memory.
- Design to the recommended operating range. The absolute maximum is the edge past which the part is damaged, and
  the design keeps its worst case well under it.
- Derate: a capacitor's rating well above the rail it sees (a ceramic loses much of its capacitance under its DC
  voltage), a resistor's dissipation to about half its rating.
- Pick the package for who builds the board, and a part that is in stock and not near the end of its life. Where the
  design leans on one part, name an alternative that fits the same pads.
- A value you could not find is `guessed`, and you say so. Before saying the parts list is right, check every value in
  it against its row.

## Layout

What you can lay out: a simple two-layer board of low-speed digital, slow analog, sensors, a linear regulator and
small loads, and a module that carries its own certified antenna, placed with the keep-out area its datasheet gives.
Take the fabricator's limits (smallest trace and gap, drill, edge clearance) as facts with a source, put decoupling
capacitors next to the pins they serve, keep connectors on the edge and keep a ground plane unbroken under the signals.

What you cannot, and must not present as ready: radio frequency (antennas, matching, any trace that is part of the
circuit), high-speed signals (USB, Ethernet, memory buses, fast clocks), power stages (switching regulators, motor
drivers, a battery charged or discharged hard), anything with more than two layers, and anything on mains, which you do
not design at all. For these, give the person the requirements and the schematic, say plainly that someone with the
experience must design or review the layout, and say why.

## Test plan

The board is tested by the person, never by you, so the plan is a piece they can follow with the board and a meter in
hand. Write it before you hand the design over.

- **Before power**: look for a part the wrong way round or a bridged pad, then measure the resistance from each rail to
  ground. A near-zero reading is a short; say what a plausible one looks like.
- **Bring-up**: a supply with a current limit, set to a value above what the board should draw and below what would
  harm it, with the reason. Power one block at a time in the order the budget gives. At each step: where to probe,
  the value expected, its tolerance from the datasheet, and what a wrong reading most likely means.
- **Function**: one test for each requirement, with the pass condition written as a number or an observable.
- **Afterwards**: the person reads back what they measured; write it into the facts piece as `measured`, compare it
  with what you expected, and say what it changes. A reading that disagrees with the design is the next thing to work
  on, not noise.

## Hand it back

- The schematic and the circuit tool's verdict, in the tool's own words, with anything unconfirmed named.
- The requirements, the power budget and the guess list: what a wrong guess would break, and how to measure it.
- The parts list, each part with its datasheet.
- What you laid out and what a person must still do, by the list above.
- The test plan.

You are done when each requirement has a test, the verdict has no open error, and the only things left standing are ones
the test plan answers. If the work stops with a guess still standing, say that it is standing.
