"""What the house calls automations installed from projects, for a reader that may name one but not open the project."""

from ..home_assistant.homes import house_of
from ..home_assistant.house import HouseUnavailable


async def installed_names(household_id: int, ids: tuple[str, ...]) -> tuple[tuple[str, str], ...] | None:
    """(id, name) for those of the automation `ids` the household's house has, in the order given; None when the house
    cannot be asked. It is not asked when `ids` is empty."""
    if not ids:
        return ()
    try:
        names = {a.id: a.name for a in await (await house_of(household_id)).configs("automation")}
    except HouseUnavailable:
        return None
    return tuple((i, names[i]) for i in ids if i in names)
