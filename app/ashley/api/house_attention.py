"""What of the house needs a person (`HouseAttention`), each part read on its own so one that cannot be read shows as unknown
and never as nothing wrong. Logs `house.attention_unread` with the household and the part that could not be read."""

import logging

from .. import logs
from ..channels.kiosk.glance_reads import house_look, printer_faults
from ..channels.board import BoardUnavailable
from ..channels.devices import DevicesUnavailable
from ..errands.bench_jobs import JobsUnavailable
from ..errands.errands import ErrandsUnavailable
from ..people.people import PeopleUnavailable
from ..senses.wakes import WakesUnavailable
from ..signin.sessions import SessionsUnavailable
from ..workshop.model import Owner
from ..workshop.workshop import WorkshopUnavailable
from .house_models import HouseAttention, HouseFix
from .work_items import open_work

log = logging.getLogger("ashley.api")


async def attention(owner: Owner, admin: bool) -> HouseAttention:
    look = await house_look(owner.household_id)
    return HouseAttention(waiting_on_you=await _waiting(owner, admin), printer_faults=await printer_faults(owner.household_id),
                          house_unreadable=look.unreadable,
                          fixes=None if look.fixes is None else [HouseFix(
                              entity_id=f.entity_id, name=f.name, problem=f.problem, action=f.action) for f in look.fixes])


async def _waiting(owner: Owner, admin: bool) -> int | None:
    """The length of the board's Waiting on you lane for this person, Set up's rows included for an admin."""
    try:
        return sum(1 for i in await open_work(owner, admin) if i.lane == "waiting")
    except (ErrandsUnavailable, WakesUnavailable, JobsUnavailable, WorkshopUnavailable, PeopleUnavailable, BoardUnavailable,
            DevicesUnavailable, SessionsUnavailable):
        logs.info(log, "house.attention_unread", household=owner.household_id, part="work")
        return None
