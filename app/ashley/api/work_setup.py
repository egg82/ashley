"""What waits on an admin in Set up, as `WorkItem`s derived from current state on each read: a sign-in waiting to be let
in (`ashley.signin.waiting_reads`) and a spoken device with no host (`ashley.channels.devices`). Nothing is stored, so each
clears when the person acts or its target goes away."""

from datetime import UTC, datetime

from .. import services
from ..channels.devices import Devices
from ..channels.model import Listed
from ..signin.waiting_reads import Refused, UnmappedReads
from .work_models import WorkItem


def signin_item(r: Refused) -> WorkItem:
    return WorkItem(kind="signin_waiting", id=int(r.id, 16), target_id=r.id, title=f"{r.username} is waiting to be let in",
                    state="waiting_on_you", lane="waiting", at=r.last_tried)


def satellite_item(l: Listed) -> WorkItem:
    d = l.device
    return WorkItem(kind="satellite_host", id=d.id, target_id=str(d.id), title=f"{d.name} has no host",
                    state="waiting_on_you", lane="waiting", at=l.added_at or datetime.now(UTC))


async def setup_needs(household_id: int) -> list[WorkItem]:
    """Raises SessionsUnavailable and DevicesUnavailable."""
    waiting = await services.get(UnmappedReads).waiting(False)
    listed = await services.get(Devices).of_household(household_id)
    return ([signin_item(r) for r in waiting]
            + [satellite_item(l) for l in listed
               if l.form == "other" and l.device.medium == "spoken"])
