"""What a person may clear from an attention row in one tap, and carrying it out: lock a lock that is unlocked, close a
door, garage or gate cover that is open. Only the safe direction exists here: the actions are `Action`'s two and nothing
reads them from a client, so unlocking and opening are not something this path can do. A tap is the person's own act, run
as `house_do` by code (so exclusions and `irreversible.json` still apply) with no approval step.

Logs `house.fix` with the person id, the action and the outcome (`ok` or `error`), never the thing's name."""

import logging
from dataclasses import dataclass
from typing import Literal

from .. import logs, services
from ..home_assistant.homes import Homes, HomesUnavailable
from ..home_assistant.house import HouseUnavailable, State
from ..inference.model import ToolCall
from .everyday import HouseholdTools
from .tools import ToolsUnavailable

Action = Literal["lock.lock", "cover.close_cover"]
Problem = Literal["unlocked", "open"]
log = logging.getLogger("ashley.tools")
_COVERS_THAT_GUARD = frozenset({"garage", "door", "gate"})


@dataclass(frozen=True)
class Fix:
    """A thing that needs the person, and the one action that clears it."""

    entity_id: str
    name: str
    problem: Problem
    action: Action


def of_state(thing: State) -> Fix | None:
    """The fix for `thing` as the house reports it now, None when it needs none."""
    if thing.domain == "lock" and thing.state == "unlocked":
        return Fix(thing.id, thing.name, "unlocked", "lock.lock")
    if thing.domain == "cover" and thing.state == "open" and thing.attributes.get("device_class") in _COVERS_THAT_GUARD:
        return Fix(thing.id, thing.name, "open", "cover.close_cover")
    return None


async def run(household_id: int, person_id: int, entity_id: str, action: Action) -> bool | None:
    """Carry out `action` on `entity_id` for the person; whether the house reported success, None when the household's
    house has no such thing of the action's domain. Raises ToolsUnavailable."""
    try:
        home = await services.get(Homes).of(household_id)
        states: list[State] = list(await home.house.states()) if home is not None else []
    except (HomesUnavailable, HouseUnavailable) as e:
        raise ToolsUnavailable(type(e).__name__) from e
    if not any(s.id == entity_id and s.domain == action.partition(".")[0] for s in states):
        return None
    call = ToolCall("house-fix", "house_do", {"action": action, "ids": [entity_id]})
    result = await HouseholdTools(household_id).call(call)
    logs.info(log, "house.fix", person=person_id, action=action, outcome="error" if result.is_error else "ok")
    return not result.is_error
