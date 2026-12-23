"""What a turn reads before its first model step: the tools on offer, what she remembers, whether the reply may go to
a phone, the carried turns, what she did while away, what waits for the speaker's OK and the system prompt built from them (`respond` step 3)."""

import asyncio
from collections.abc import Awaitable, Mapping
from dataclasses import dataclass, replace

from ..conversations.model import Carried
from ..errands.model import Done
from ..inference.model import SystemPrompt
from ..persona import persona
from ..tools.tools import Catalogue, Tools
from . import aloud, cut, owed, prompt, recall, resurfaced, taste, to_phone, tool_loop, waiting
from .model import Inbound
from .speaker import Who


@dataclass(frozen=True)
class Prompted:
    """`catalogue` is None when the tools could not be reached; `phone` is the person id of `to_phone.reachable`; `system`
    is `persona.system` of the turn's kind over `context`."""

    catalogue: Catalogue | None
    remembered: recall.Remembered
    phone: int | None
    carried: Carried
    away: tuple[Done, ...]
    context: persona.Context
    system: Mapping[str, SystemPrompt]


async def nothing_carried() -> Carried:
    """No earlier turns, for a prompt built outside a conversation (an eval measuring it)."""
    return Carried((), (), 0)


async def build(inbound: Inbound, who: Who, source: Tools, carried: Awaitable[Carried],
                said: tuple[int, int] | None = None) -> Prompted:
    """The turn's tools (`tool_loop.offered` of `source`), memory, phone reach, `carried` and owed errand results read
    together, then the system prompt for each variant (`prompt.system`) with the household's persona overrides, less
    what an eval's cut leaves out (`cut.active`; nothing in a turn). `said` is the conversation and person turn being
    answered, on which a lapsed proposal may be raised again (`resurfaced.lines`)."""
    taste_read = asyncio.create_task(taste.overrides(inbound.household_id))
    catalogue, remembered, phone, page_open, got, away = await asyncio.gather(
        tool_loop.offered(source), recall.remembered(inbound, who), to_phone.reachable(inbound, who.speaker),
        to_phone.looking(inbound, who.speaker), carried, owed.untold(inbound, who.speaker, None if said is None else said[1]))
    context = prompt.context(who, inbound.place, catalogue, remembered.recalled, remembered.standing or (),
                             phone=phone is not None, page_open=page_open if phone is not None else None,
                             aloud=aloud.offered(inbound), overhears=inbound.overhears,
                             said_before=prompt.said_before(got.relevant, who.household),
                             while_away=owed.lines(away, who.household),
                             waiting=await waiting.lines(inbound, who, catalogue),
                             resurfaced=await resurfaced.lines(inbound, who, said), overrides=await taste_read)
    context = replace(context, left_out=cut.active().sections, examples_out=cut.active().examples)
    return Prompted(catalogue, remembered, phone, got, away, context, persona.system(inbound.kind, context))
