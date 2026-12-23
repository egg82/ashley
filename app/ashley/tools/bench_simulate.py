"""Her `bench_simulate`, offered beside `bench_run` (`tools.bench_run.BenchRunTools`, which caps and records it as one):
a model piece run once more for a simulation profile (`workshop.sims`), the run's purpose, so it never stands for the
design run. The roles of the latest design run's parts say whether the profile fits the piece."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict

from .. import services
from ..inference.model import ToolCall, ToolResult, ToolSpec
from ..runs.model import Language, Output, Run
from ..runs.runs import Runs
from ..workshop import commands
from ..workshop.fea_report import studies_of
from ..workshop.model import HER, Owner
from ..workshop.model_report import UNKNOWN_ROLE, ModelReport, confirmed_names, report_of
from ..workshop.motion_report import Moved, motions_of
from ..workshop.run_piece import Asked, run_piece
from ..workshop.sims import SIMS, FeaLimits, MotionLimits, Sim, ToleranceLimits
from ..workshop.tolerance_report import Fitted, NotFitted, fit_of, judged
from ..workshop.workshop import Workshop
from . import bench_results

SIMULATE = "bench_simulate"
NO_STUDY = "the script declared no study, so nothing was solved: declare one with study(...) before show"
UNREAD = "the run left no readable study results"
NO_MOTION = "the script declared no motion, so nothing was moved: declare one with motion(...) before show"
UNREAD_MOTION = "the run left no readable motion results"
UNREAD_FIT = "the fit left no readable result, so nothing was checked at the ends of any range: not a pass"
NOTHING_RANGED = ("nothing was varied: the script reads no measurement that has a ± as the object's own size, so this "
                  "says nothing about whether the parts fit at either end of a range. It was not checked: not a pass")
NOT_RUN = "no combination of ends was run: not a pass"
NOT_WHOLE = "not every combination of ends was looked at, so no check was shown to hold at all of them"
NOTHING_COMPARED = "the script made no check, so nothing was compared: not a pass"
ENDS_ONLY = "only the two ends of each range were tried, in every combination, and no size between them"


def specs(languages: tuple[Language, ...]) -> tuple[ToolSpec, ...]:
    """Empty when the sandbox runs no profile's language."""
    profiles = [name for name, sim in SIMS.items() if sim.language in languages]
    if not profiles:
        return ()
    piece: dict[str, object] = {"type": "integer"}
    meant = "; ".join(f"{name} is for parts whose role is {', '.join(SIMS[name].roles)}" for name in profiles)
    return (ToolSpec(
        SIMULATE, "Run a model piece once as a simulation, at the version you read, which bench_run must already have "
        "run: fea solves each weak-points study(...) the script declares, motion moves the parts through each "
        "motion(...) it declares and finds where they share volume, looking only at the positions at its steps; tolerance "
        "says whether the parts as designed still fit the real object when a measurement with a ± is at either end of it, "
        "so ask it when a fit that matters rests on one; it tries only the ends, in every combination, and one that varied "
        "nothing has checked nothing; a design run does none of these. Returns for each study, motion or fit its numbers "
        "or the reason it was skipped, the checks judged by the app, and the version run. It does not replace the piece's "
        "latest run. "
        f"{meant}: a piece whose parts all have other roles is refused as a mismatch unless despite_mismatch is true. "
        "inputs is as bench_run's.",
        {"type": "object", "properties": {"piece_id": piece, "base_version": {"type": "integer"},
                                          "profile": {"type": "string", "enum": profiles},
                                          "despite_mismatch": {"type": "boolean"},
                                          "inputs": {"type": "array", "items": piece}},
         "required": ["piece_id", "base_version", "profile"]}, outside=False, tier="runs"),)


async def simulate(owner: Owner, bench: int, call: ToolCall, started: float, *, piece: int, version: int,
                   profile: str, despite_mismatch: bool, asked: Asked | None,
                   inputs: Sequence[int] | None) -> ToolResult:
    """Raises what `run_piece` and `Workshop.read` raise."""
    sim = SIMS[profile]
    await services.get(Workshop).read(owner, bench)
    design = (await services.get(Runs).last_on_bench(owner.household_id, bench)).get(piece)
    refused = _unfit(design, version, profile, sim, despite_mismatch)
    if refused is not None:
        return bench_results.failed(call, started, *refused, bench=bench, piece=piece)
    got = await run_piece(owner, bench, commands.Run(HER, piece, version, sim.language, profile), asked, inputs=inputs)
    applied, done = got.applied, got.finished
    if applied.outcome != "accepted":
        return bench_results.failed(call, started, applied.outcome, bench_results.HINTS[applied.outcome],
                                    bench=bench, command="run", seq=applied.seq, piece=piece)
    if done is None or not done.reached:
        return bench_results.failed(call, started, "unavailable", "code cannot be run right now; nothing ran",
                                    bench=bench, seq=applied.seq, piece=piece)
    output = done.output
    report = report_of(output, done.inputs)
    found = _results(sim, output, report, done.inputs)
    body: dict[str, object] = {"seq": applied.seq, "piece_id": piece, "version": version, "profile": profile, "run_id": done.run_id,
            "outcome": output.outcome, "exit_code": output.exit_code, "stdout": output.stdout, "stderr": output.stderr,
            "output_cut": output.cut,
            **found,
            "artifacts": [{"name": a.name, "media_type": a.media_type, "size_bytes": a.size} for a in done.artifacts]}
    return bench_results.ok(call, started, body, bench=bench, command="run", seq=applied.seq, piece=piece,
                            run=done.run_id, outcome_of_run=output.outcome)


def _results(sim: Sim, output: Output, report: ModelReport | None, inputs: Mapping[str, str]) -> dict[str, object]:
    """What a run for `sim` found: its results under the name she reads them by (null when they cannot be read), the
    `checks` the app judged, and a `note` when there is something they do not say."""
    checks = None if report is None else [asdict(c) for c in report.checks]
    match sim.limits:
        case FeaLimits():
            studies = studies_of(output)
            return {"studies": None if studies is None else [s.model_dump(mode="json") for s in studies],
                    "checks": checks, **_noted(UNREAD if studies is None else None if studies else NO_STUDY)}
        case MotionLimits():
            motions = motions_of(output)
            return {"motions": None if motions is None else
                    [{**m.model_dump(mode="json"), **({"looked_at": _looked_at(m)} if isinstance(m, Moved) else {})}
                     for m in motions],
                    "checks": checks, **_noted(UNREAD_MOTION if motions is None else None if motions else NO_MOTION)}
        case ToleranceLimits():
            return _fit_results(fit_of(output), inputs)


def _noted(note: str | None) -> dict[str, str]:
    return {} if note is None else {"note": note}


def _fit_results(fit: Fitted | NotFitted | None, inputs: Mapping[str, str]) -> dict[str, object]:
    """`checks` are the fit's: the report's own are the run at the middle values alone, which would read as passes."""
    if fit is None:
        return {"fit": None, "checks": None, "note": UNREAD_FIT}
    checks = [asdict(c) for c in judged(fit, confirmed_names(inputs))]
    body = fit.model_dump(mode="json", exclude={"checks"})
    match fit.skip_reason:
        case "nothing_ranged":
            # The image's own `detail` names the script call, which the image she runs on may not have.
            return {"fit": {**body, "detail": None}, "checks": checks, "note": NOTHING_RANGED}
        case "too_many_corners":
            return {"fit": body, "checks": checks, "note": NOT_RUN}
        case None:
            short = fit.built < fit.corners or fit.unvaried
            note = NOT_WHOLE if short else None if checks else NOTHING_COMPARED
            return {"fit": {**body, "looked_at": ENDS_ONLY}, "checks": checks, **_noted(note)}


def _looked_at(moved: Moved) -> str:
    return (f"only the {moved.steps + 1} positions at the steps; from one to the next a point moves up to "
            f"{moved.largest_step_mm:g} mm and a part turns up to {moved.largest_step_deg:g} degrees, and nothing between "
            "them was looked at")


def _ended(design: Run) -> str:
    if design.output is None:
        return "it has not finished"
    if design.output.outcome != "ran":
        return design.output.outcome
    return f"exit code {design.output.exit_code}"


def _unfit(design: Run | None, version: int, profile: str, sim: Sim, despite_mismatch: bool) -> tuple[str, str] | None:
    """Why `profile` is not run on a piece whose latest design run is `design`, as an outcome and a reason, or None. A
    mismatch needs every part's role known and none of them the profile's."""
    if design is None or design.bench is None or design.bench.piece_version != version:
        had = "it has no design run" if design is None or design.bench is None else \
            f"its latest design run is of version {design.bench.piece_version}"
        return "no_design_run", f"version {version} of this piece has no design run ({had}): bench_run it first; nothing ran"
    if design.language != sim.language:
        return "not_a_model", f"{profile} runs a {sim.language} piece and this one last ran as {design.language}; nothing ran"
    report = None if design.output is None else report_of(design.output, design.files)
    if report is None:
        return "no_design_run", (f"the design run of version {version} left no report ({_ended(design)}), so what its parts "
                                 "are for is not known: fix the script and bench_run it first; nothing ran")
    roles = {part.role for part in report.parts}
    if despite_mismatch or not roles or UNKNOWN_ROLE in roles or roles & set(sim.roles):
        return None
    return "mismatch", (f"{profile} is for parts whose role is {', '.join(sim.roles)} and every part of this piece is "
                        f"{', '.join(sorted(roles))}: nothing ran. If it is still wanted, say so and set "
                        "despite_mismatch")
