"""Reads of the house a person's screens show (`ashley.api.house_attention`, `ashley.api.house_printers`), each unknown
rather than fine when it cannot be made: how many printers report a fault, the printers themselves, and whether the house
does not answer, with what in it needs the person.

Logs `house.attention_unread` with the household and the part that could not be read, and `house.printers_unread` with
the household when the printers could not be read for their card."""

import logging
from dataclasses import dataclass

from .. import logs, services
from ..home_assistant.homes import Homes, HomesUnavailable
from ..home_assistant.house import HouseUnavailable
from ..printing.model import NotConnected, Printer, PrintingFailed, PrintingUnavailable
from ..printing.printing import Printing
from .attention_fix import Fix, of_state

log = logging.getLogger("ashley.tools")
PRINTERS_READ = 50


async def printer_faults(household_id: int) -> int | None:
    """How many printers report a fault; None with no printing manager, when it cannot be read, or when it holds more
    printers than were read."""
    try:
        page = await services.get(Printing).printers(household_id, PRINTERS_READ)
    except NotConnected:
        return None
    except (PrintingFailed, PrintingUnavailable):
        logs.info(log, "house.attention_unread", household=household_id, part="printers")
        return None
    return sum(1 for p in page.rows if p.faults) if page.total <= len(page.rows) else None


async def printers_now(household_id: int) -> tuple[Printer, ...] | None:
    """The household's printers as they are now, empty with no printing manager; None when they cannot be read, or when
    it holds more than were read, so a printer left out is never taken for one that is not there."""
    try:
        page = await services.get(Printing).printers(household_id, PRINTERS_READ)
    except NotConnected:
        return ()
    except (PrintingFailed, PrintingUnavailable):
        logs.info(log, "house.printers_unread", household=household_id)
        return None
    return page.rows if page.total <= len(page.rows) else None


def card_of(p: Printer) -> dict[str, object]:
    """The printer as a person's cards show it, by the field names of `api.house_models.HousePrinter`."""
    return {"printer_id": p.id, "name": p.name, "printer_model": p.model, "online": p.online, "state": p.state,
            "print_name": p.job, "percent": p.percent, "minutes_left": p.minutes_left, "layer": p.layer,
            "layers": p.layers, "problems": [f.text or f.code for f in p.faults]}


@dataclass(frozen=True)
class HouseLook:
    """`unreadable` is whether the house did not answer, None when the household has no house. `fixes` is what in it needs
    the person, each with the action that clears it; None whenever `unreadable` is not False, never an empty list for
    "could not look"."""

    unreadable: bool | None
    fixes: tuple[Fix, ...] | None


async def house_look(household_id: int) -> HouseLook:
    """One read of the house for both."""
    try:
        home = await services.get(Homes).of(household_id)
        if home is None:
            return HouseLook(None, None)
        things = await home.house.states()
    except (HomesUnavailable, HouseUnavailable):
        logs.info(log, "house.attention_unread", household=household_id, part="house")
        return HouseLook(True, None)
    return HouseLook(False, tuple(sorted((f for f in map(of_state, things) if f is not None), key=lambda f: f.entity_id)))
