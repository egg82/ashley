"""The household's printers as a signed-in person's cards read them (`GET /api/house/printers`), from the read the house
glance makes (`channels.kiosk.glance_reads.printers_now`)."""

from ..channels.kiosk.glance_reads import card_of, printers_now
from .house_models import HousePrinter, HousePrinters


async def printers(household_id: int) -> HousePrinters:
    found = await printers_now(household_id)
    if found is None:
        return HousePrinters(printers=None)
    return HousePrinters(printers=[HousePrinter.model_validate(card_of(p)) for p in found])
