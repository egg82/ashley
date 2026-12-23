"""The signed-in person's open work as `WorkItem`s, each read from the system that owns the record (pending proposals,
live watches and what she did on her own: `work_pending`, from `ashley.channels.board`): one-shot errands
(`ashley.errands.errands.Errands.held`), open-ended errands and standing errands (`ashley.senses.wakes.Wakes.reminders`, those with an
`ends_at` and those with a `method`), the rest of those as reminders and open benches with their jobs (`ashley.workshop.workshop.Workshop`, `ashley.errands.bench_jobs.BenchJobs`).
A state is derived from those records' own fields, never from text."""

import asyncio
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import services
from ..errands.bench_job_model import State as JobState
from ..errands.bench_jobs import BenchJobs
from ..errands.errands import Errands
from ..errands.model import Held
from ..people.people import People
from ..senses.repeat import LOCAL_FORMAT
from ..senses.wakes import Scheduled, State as CheckState, Wakes
from ..workshop.model import Bench, Owner
from ..workshop.workshop import BenchNotFound, Workshop
from .work_models import Lane, WorkItem, WorkState
from .work_pending import pending_and_kept
from .work_setup import setup_needs

ERRANDS_LISTED = 50
_CHECK_STATE: dict[CheckState, WorkState] = {"scheduled": "running", "sending": "running", "undelivered": "waiting_on_you",
                                             "failed": "stopped"}
_LANE: dict[WorkState, Lane] = {"waiting_on_you": "waiting", "running": "doing", "open": "doing", "stopped": "doing",
                                "on_hold": "doing", "done": "done_untold"}
_RANK = {"waiting_on_you": 0, "running": 1, "open": 2, "stopped": 3, "on_hold": 4, "done": 5}


def errand_item(held: Held) -> WorkItem:
    state: WorkState = "done" if held.state == "done" else "running"
    return WorkItem(kind="errand", id=held.id, title=held.ask, at=held.at, state=state, lane=_LANE[state])


def open_errand_item(s: Scheduled, zone: ZoneInfo) -> WorkItem | None:
    r = s.reminder
    if r.ends_at is None:
        return None
    return WorkItem(kind="open_errand", id=s.id, title=r.brief, state=_CHECK_STATE[s.state],
                    lane=_LANE[_CHECK_STATE[s.state]], at=r.due_at, until_local=r.ends_at.astimezone(zone).strftime(LOCAL_FORMAT),
                    errand_id=s.first_check)


def standing_errand_item(s: Scheduled) -> WorkItem | None:
    r = s.reminder
    if r.method is None:
        return None
    return WorkItem(kind="standing_errand", id=s.id, title=r.brief, state=_CHECK_STATE[s.state],
                    lane=_LANE[_CHECK_STATE[s.state]], at=r.due_at, repeats=True, method=r.method, errand_id=s.first_check)


def one_per_errand(items: list[WorkItem]) -> list[WorkItem]:
    """A row per errand: the newest of its listed checks (the live one, which Cancel takes), standing in at the most
    urgent state among them, so a check whose words have not reached the person still waits on them."""
    by: dict[tuple[str, int], WorkItem] = {}
    rest: list[WorkItem] = []
    for item in sorted(items, key=lambda i: i.id):
        if item.errand_id is None:
            rest.append(item)
            continue
        earlier = by.get((item.kind, item.errand_id))
        state: WorkState = item.state if earlier is None else min(earlier.state, item.state, key=_RANK.__getitem__)
        by[(item.kind, item.errand_id)] = item.model_copy(update={"state": state, "lane": _LANE[state]})
    return rest + list(by.values())


def reminder_item(s: Scheduled) -> WorkItem | None:
    r = s.reminder
    if r.ends_at is not None or r.method is not None:
        return None
    return WorkItem(kind="reminder", id=s.id, title=r.brief, state=_CHECK_STATE[s.state],
                    lane=_LANE[_CHECK_STATE[s.state]], at=r.due_at, repeats=r.repeat is not None)


def bench_item(bench: Bench, jobs: list[JobState], approving: bool) -> WorkItem:
    """`waiting_on_you` when an install awaits approval or a job (by its state) is blocked on the person or `waiting` on their machine;
    else `running` while any job is going, else `open`."""
    if approving or any(j in ("blocked", "waiting") for j in jobs):
        state = "waiting_on_you"
    else:
        state = "running" if jobs else "open"
    return WorkItem(kind="bench", id=bench.id, title=bench.title, state=state, lane=_LANE[state],
                    at=bench.last_changed_at or bench.opened_at)


def order(items: list[WorkItem]) -> list[WorkItem]:
    items.sort(key=lambda i: (_RANK[i.state], -_stamp(i.at)))
    return items


def _stamp(at: datetime) -> float:
    return at.timestamp()


async def _approving(owner: Owner, bench_id: int) -> bool:
    try:
        return bool((await services.get(Workshop).read(owner, bench_id)).proposals)
    except BenchNotFound:
        return False


async def _looked(owner: Owner) -> list[WorkItem]:
    """What her looks found and has not told yet (`Errands.looks`), each as the errand it is."""
    wakes, items = services.get(Wakes), list[WorkItem]()
    found = await services.get(Errands).looks(owner.person_id, None, ERRANDS_LISTED)
    firsts = await wakes.first_checks(owner.household_id, tuple(f.wake_id for f in found)) if found else {}
    for f in found:
        first = firsts.get(f.wake_id)
        checks = () if first is None else await wakes.errand_checks(owner.household_id, owner.person_id, first)
        if checks:
            items.append(WorkItem(kind="open_errand", id=f.wake_id, title=checks[-1].reminder.brief, state="done",
                                  lane=_LANE["done"], at=f.finished_at, errand_id=first))
    return items


async def open_work(owner: Owner, admin: bool = False) -> list[WorkItem]:
    """With `admin`, Set up's waiting rows too. Raises ErrandsUnavailable, WakesUnavailable, JobsUnavailable,
    WorkshopUnavailable, PeopleUnavailable, BoardUnavailable, SessionsUnavailable and DevicesUnavailable."""
    household = await services.get(People).household(owner.household_id)
    zone = ZoneInfo("UTC" if household is None else household.timezone)
    benches = await services.get(Workshop).open_benches(owner)
    jobs = await services.get(BenchJobs).unfinished_of(owner.household_id, owner.person_id)
    held = await services.get(Errands).held(owner.person_id, ERRANDS_LISTED)
    scheduled = await services.get(Wakes).reminders(owner.household_id, owner.person_id)
    approving = await asyncio.gather(*(_approving(owner, b.id) for b in benches))
    on_bench: dict[int, list[JobState]] = defaultdict(list)
    for j in jobs:
        on_bench[j.bench_id].append(j.state)
    items = [errand_item(h) for h in held]
    items += one_per_errand([i for i in (open_errand_item(s, zone) for s in scheduled) if i is not None])
    items += await _looked(owner)
    items += one_per_errand([i for i in (standing_errand_item(s) for s in scheduled) if i is not None])
    items += [i for i in (reminder_item(s) for s in scheduled) if i is not None]
    items += [bench_item(b, on_bench[b.id], a) for b, a in zip(benches, approving)]
    items += await pending_and_kept(owner.household_id, owner.person_id)
    if admin:
        items += await setup_needs(owner.household_id)
    return order(items)
