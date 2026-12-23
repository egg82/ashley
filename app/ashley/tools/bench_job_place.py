"""Which of the person's machines each Claude Code job of a hand-off runs on, decided on the job's structured fields and
never on its brief. A job that names a `machine` runs there, refused only when that machine's report shows a need
missing; one that states `needs` goes to a machine whose live report fits, a free one before a busy one and, among
equals, the one this call has given fewest jobs, then the first made; one that states neither runs on the first made,
as before machines could be told apart. Each chosen machine is then checked ready once: one that does not answer
leaves its jobs `waiting`. An agent job runs in her own sandbox and needs no machine. Each job is given the rule that
placed it (`placed_by`) and, for a machine, whether its report said it was busy."""

from collections import Counter
from dataclasses import replace

from .. import services
from ..errands.bench_jobs import PlacedBy
from ..herdr import machines
from ..herdr.bridge import Bridge
from ..herdr.fit import fit
from ..herdr.machines import Machine, MachineRefused
from ..herdr.model import BridgeFailed, MachineReport
from ..workshop.model import Owner
from . import bench_job_bridge
from .bench_job_args import Draft
from .bench_job_start import Refused

Reports = dict[int, MachineReport | None]
"""Each machine's report by connection id, read once a call; None when it could not be read (unknown)."""


async def place(owner: Owner, drafts: tuple[Draft, ...]) -> tuple[Draft, ...]:
    """`drafts` with `placed_by` set, and each Claude Code job's machine (`machine` its label, `machine_id` its
    connection), `busy` and `waiting`.
    Raises Refused `unknown_machine`,
    `machine_lacks`, `no_machine_fits` or `machine_unknown`, and bench_job_bridge.NotReady."""
    if not any(d.worker == "claude_code" for d in drafts):
        return tuple(replace(d, placed_by="sandbox") for d in drafts)
    held = await bench_job_bridge.held(owner.household_id, owner.person_id)
    reports: Reports = {}
    given: Counter[int] = Counter()
    chosen: list[Draft] = []
    for d in drafts:
        if d.worker != "claude_code":
            chosen.append(replace(d, placed_by="sandbox"))
            continue
        machine, rule = await _pick(d, held, reports, given)
        given[machine.connection_id] += 1
        report = await _report(machine, reports)
        chosen.append(replace(d, machine=machine.label, machine_id=machine.connection_id, placed_by=rule,
                              busy=None if report is None else report.busy))
    waiting = {m.connection_id for m in held if given[m.connection_id] and not await _answers(m)}
    return tuple(replace(d, waiting=d.machine_id in waiting) for d in chosen)


async def _pick(d: Draft, held: tuple[Machine, ...], reports: Reports,
                given: Counter[int]) -> tuple[Machine, PlacedBy]:
    if d.machine is not None:
        try:
            named = machines.choose(held, d.machine)
        except MachineRefused as e:
            raise Refused("unknown_machine") from e
        if named is None:
            raise Refused("unknown_machine")
        if d.needs.stated and fit(await _report(named, reports), d.needs) == "lacks":
            raise Refused("machine_lacks")
        return named, "named"
    if not d.needs.stated:
        return held[0], "first_made"
    fits = [(await _report(m, reports), m) for m in held]
    found = [(r, m) for r, m in fits if fit(r, d.needs) == "fits"]
    if not found:
        unknown = any(fit(r, d.needs) == "unknown" for r, _ in fits)
        raise Refused("machine_unknown" if unknown else "no_machine_fits")
    report, best = min(found, key=lambda rm: (_busy(rm[0]), given[rm[1].connection_id], rm[1].connection_id))
    return best, _FIT_RULE[None if report is None else report.busy]


_FIT_RULE: dict[bool | None, PlacedBy] = {False: "free_fit", True: "busy_fit", None: "fit_busy_unknown"}


def _busy(report: MachineReport | None) -> int:
    """A free machine first, then one that could not say, then a busy one."""
    busy = None if report is None else report.busy
    return {False: 0, None: 1, True: 2}[busy]


async def _report(machine: Machine, reports: Reports) -> MachineReport | None:
    if machine.connection_id not in reports:
        try:
            reports[machine.connection_id] = await services.get(Bridge).machine(machine.access)
        except BridgeFailed:
            reports[machine.connection_id] = None
    return reports[machine.connection_id]


async def _answers(machine: Machine) -> bool:
    """True when a job may start on `machine` now, False when its bridge does not answer. Raises NotReady for any other
    reason it may not."""
    try:
        await bench_job_bridge.ready(machine)
    except bench_job_bridge.NotReady as e:
        if e.reason != "herdr_unavailable":
            raise
        return False
    return True
