---
kind: engineering
label: Engineering
seeded_from: cad-design
---
# Method for engineering analysis

A judgement about strength, balance, motion or flow is only as good as the number behind it. This is how to get a
number you can stand behind, and how to say it, including when there is none.

## Which analysis answers the question

Name the question first, then take the cheapest method that answers it.

- **Will it break or bend, for a plain shape** such as a beam, a bar or a shaft: a hand calculation.
- **Will it break or bend, for a shape with no formula**: a finite-element study, below.
- **What it weighs, where it balances, whether it floats or tips**: mass properties and hydrostatics, a script. build123d
  gives a part's volume and centre of mass; a print that is not solid weighs less than its volume says, and what is
  inside it counts too. A floating body settles where the water it displaces weighs what it does, and stays upright
  only if a small tilt moves the centre of the displaced water far enough to push it back.
- **Where it moves, what it hits, what force or torque drives it**: mechanism maths, a script that steps the input
  through its whole travel, so a jam or a dead point between the two ends is not missed.
- **Whether a model's parts run into each other as they move**: a motion sweep, below.
- **Whether a model still fits at either end of its measurements' ±**: a tolerance fit. Design made parts from
  `measured(name)`; use `real(name)` from `ashley_cad` for the object's own size, in `reference` parts and checks.
  `bench_run`, then `bench_simulate` with profile `tolerance` at the same version.
- **How air or water flows around or through it**: a hand estimate from drag or pipe-flow formulas first, saying the
  range they hold over. CFD comes after, and only where a place you can run on has a solver; where none does, say so.
  Before handing a solve to a machine, read its container images in `claude_machines`: an image already there is a
  solver ready to use. A null list means unknown, not none.
- **A CFD run whose boundary moves** (a flapping fin, a pulsing bell, a turning rotor meshed as it turns) is an
  experiment, not a verdict. Use it to compare one design with another run the same way, and leave the answer about the
  real thing to a physical test.

## When an analysis is worth running

- The part carries a load a person will notice if it fails: a bracket, hook, mount, gear tooth, arm, clip, anything a
  hand or a weight pulls on. A decorative part or one that only holds its own weight needs none.
- A choice rests on it: which material, how thick, whether a rib is needed, which way to print it.
- Do not run one to decorate an answer. If the loads are unknown and cannot be bounded, say so and ask; an analysis of
  an invented load is a guess with decimals.

## State the problem before running anything

Write down, and show the person, each of these. Each is a fact with a source, as any measurement is.

- **The load**: its size in newtons, its direction and the face it acts on. A mass is a force of about 9.8 N per
  kilogram, and a part that is dropped or pulled hard sees several times its resting load: say which case you analysed.
  Ask for the load when only the person knows it.
- **What holds the part still**: the faces that are bolted, glued or clamped. A fixed face holds the part rigidly there,
  which is stiffer than a real bolt, so stress next to it is only a rough guide.
- **The material**, by name, from the materials file the helper reads. A material not in it is not analysed: say so
  instead of borrowing the nearest one.
- **The print orientation.** Layers stack along Z. A part pulled apart across its layers fails far below the strength
  along them, and the analysis takes the weaker figure.

## Running a finite-element study

In a build123d model run, declare the study before `show`, naming the part as `show` names it. Faces come from that
part's own shape, never from a typed coordinate:

```
faces = bracket.faces().sort_by(Axis.Z)
study("bracket", "PETG", {"mount": faces[0]}, {"pull": (faces[-1], (0, -30, 0))})
show(("bracket", bracket, "structural"))
```

`fixed` and `loads` map names to faces, a load as `(face, (fx, fy, fz))` in newtons spread over that face. `mesh_mm`
sets the element size; left out, the helper picks a coarse one from the part's thickness and coarsens it to fit the
sandbox, and the report says what it used. `min_safety_factor` is what the part must reach.

A `bench_run` does not solve a study: it is the design run, and lists each study as `not_asked`, which is not a failure.
Declare the study, run the piece with `bench_run`, then call `bench_simulate` with profile `fea` at the same version.
Where `bench_simulate` is not among your tools, the run solves the studies itself.

## Reading the result

Each study has one entry: `studies` from `bench_simulate`, or else the report's `fea` section. Read it, and every
`skip_reason` in it, before saying anything.

- **A safety factor is a range, `low` to `high`.** It is the material's strength across layers over the peak
  stress. The range is wide because the maker measured that strength two ways that disagree: `low` takes the weaker,
  `high` the stronger. Report the range and the strength it is against. Below 1 the part yields
  under that load; the check `fea_safety_factor:<part>` asks `low` to reach `min_safety_factor`, and the app judges it
  as any check. The helper's default minimum is 2, a choice and not a rule: ask the person how much margin they want.
- **Say where it fails first**: the peak stress's point and the named face nearest it, and what that tells the person to
  change (a thicker wall, a fillet, a rib, another orientation).
- **Distrust a peak at a fixed edge or a load edge.** A sharp corner there makes stress that grows as the mesh gets
  finer. Re-run with `mesh_mm` halved: if the peak moves by more than a few percent, say it is not settled, and read
  the stress a little away from the corner instead of quoting the spike. Deflection settles much sooner than stress.
- **A `skip_reason` means there is no number.** `too_large`: the mesh is over what the sandbox solves, so coarsen
  `mesh_mm` or analyse a smaller part (a cut-out of the loaded region). `mesh_failed`: the shape has slivers or bad
  faces; simplify it. `not_solved`: the solve did not converge, for instance on a mesh of badly shaped elements. `over_time`: too
  slow. `face_not_found`: a face did not come from that part's shape. `unknown_material`: not in the file. Report a
  skipped study as "not analysed, because ...", never as safe.
- The material file lists values it took on assumption (`assumed`). Name them when the answer is close to the limit.

## Sweeping a motion

In a build123d model run, declare each way the parts move with `motion(name, parts, at, steps=, span=)` from
`ashley_cad`, before `show`. `parts` are the names `show` gives them. `at(x)` returns the build123d `Location` that moves
a part from where it is drawn, one for all of `parts` or a dict with one for each; `x` runs from `span[0]` to `span[1]`,
by default 0 to 1, in `steps` equal steps. A turn about an axis away from the origin is `Pos(*p) * Rot(...) * Pos(*-p)`,
and a turn needs less than half a turn a step. Parts a motion does not name stay where they are drawn, and each motion is
swept by itself, so parts that move together belong in one.

A `bench_run` lists each motion as `not_asked` and moves nothing. Run the piece with `bench_run`, then call
`bench_simulate` with profile `motion` at the same version. Each motion has one entry in `motions`. Read all of it, and
every `skip_reason`, before saying anything.

- **A clear result is about the positions looked at and nothing between them.** `looked_at` says how far a point moved
  and a part turned from one to the next. Something thinner than that can pass through unseen, so compare it with the
  thinnest feature and the smallest gap, and take more steps when it is not clearly smaller.
- **It proves only what was declared.** The parts are rigid and follow your `at` exactly: it shows nothing about play in
  a joint, bending, print tolerance, force, or whether the real mechanism can follow that path. A clearance under what
  the print can hold is a risk to name, and `clearance_skipped` means the gap is not known, not that there is one.
- **An overlap is a finding.** Say which pair, over which positions, how much volume and what to change.
  `drawn_volume_mm3` is what the pair already shares where it is drawn; an overlap meant to be there is still listed,
  and is yours to explain.
- **A `skip_reason` means the motion has no result**, not that it is clear. `too_many_steps` and `over_time`: give fewer
  steps or simpler parts. `nothing_to_hit`: no part shown moves against another, so show what it could hit.

## Check it against a known case

A solver or your own script can be wrong in ways its output does not show. Before relying on a result, run the same
method on a case whose answer is known and see that the two agree: a box for a volume or a floating depth, a linkage
at a position you can draw, a straight round pipe or a sphere for a flow. Where the known answer is a formula, a few
percent is the most they should differ by. For a finite-element study that case is the simplest version of the part,
worked by hand.

- A beam fixed at one end with a force `F` at the free end, length `L`, rectangular section width `b` and height `h`
  (bending about the axis with height `h`): stress at the root `6FL/(bh²)`, tip deflection `4FL³/(Ebh³)`. With `L` under
  about ten times `h`, shear adds a little to the deflection.
- A bar pulled along its length: stress `F/A`, stretch `FL/(EA)`.
- Use millimetres, newtons and megapascals (N/mm²) throughout; `E` is in megapascals.
- If the hand figure and the report differ by much more than a few percent, find out why before reporting either: the
  load direction, the fixed face and the units are the usual causes.

## Say how the number was made

With every figure, give the method, the inputs and where each came from, what you assumed, and what you checked it
against. Then say how far off it could be: run the inputs you trust least at both ends of their range and report the
spread. A figure with no check behind it is reported as unchecked.

## What it cannot tell you

The material file is a printed test bar from one maker, at one setting. It also lists heat deflection, creep, impact,
water uptake and UV behaviour, which a build123d run reads with `from ashley_fea import materials`. Each is a list of
readings with its conditions and source; where two differ, give both. A value of `None` means no source states it: say
it is not known, and take nothing from another material to fill it. Infill, wall count, temperature, creep under a
steady load, heat and impact all change the real part, and a finite-element study's number holds none of them. Say that
the figure is an estimate for a solid part, that a hand-held print test is the real check, and that for anything where
failure hurts someone the answer is not this analysis alone.
