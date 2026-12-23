"""A proposal the speaker never answered, raised again once (`persona.Context.resurfaced`). Whether one may come up is
decided from its row (`Proposals.resurface`, `retire`). It comes up only on a turn whose reply reaches them alone, that
nothing outside started, outside their quiet hours and their focus (as Initiative refuses a remark: `remark.json`'s
`typing_within_s`), one per turn, newest first. Logs `proposal.resurfaced` (proposal, topic, conversation, turn),
`resurfaced.unavailable` when the store cannot be read; never what was proposed."""

import logging
from datetime import UTC, datetime

from .. import logs, services
from ..initiative.remark import RATES
from ..people.model import Person
from ..people.quiet import held
from ..senses.focus import Focus, FocusUnavailable
from ..senses.proposal_payloads import OUTSIDE, Payload, encode
from ..senses.proposals import Proposal, Proposals, ProposalsUnavailable, refusal
from . import board
from .audience import owner_alone
from .model import Inbound
from .speaker import Who

log = logging.getLogger("ashley.channels")


async def lines(inbound: Inbound, who: Who, said: tuple[int, int] | None) -> tuple[str, ...]:
    """The summary of the one lapsed proposal raised again on the person turn `said` (conversation and turn ids), else
    nothing."""
    speaker = who.speaker
    if said is None or speaker is None or inbound.eval or inbound.taint is not None or not owner_alone(inbound):
        return ()
    try:
        return await _raised(speaker, said, datetime.now(UTC))
    except ProposalsUnavailable:
        logs.warning(log, "resurfaced.unavailable", person=speaker.id)
        return ()


async def _raised(speaker: Person, said: tuple[int, int], now: datetime) -> tuple[str, ...]:
    proposals = services.get(Proposals)
    found = await proposals.of(speaker.id)
    due: list[Proposal[Payload]] = []
    for p in found:
        if p.household_id != speaker.household_id or refusal(p, p.turn_id + 1, now, board.ttl_s(p.payload)) != "expired":
            continue
        if not await proposals.retire(p) and not _superseded(p, found, said[0]):
            due.append(p)
    if not due or held(speaker, now) or await _focused(speaker, now):
        return ()
    for p in due:
        if await proposals.resurface(p, *said):
            logs.info(log, "proposal.resurfaced", proposal=p.id, topic=encode(p.payload)[0], conversation=said[0],
                      turn=said[1])
            return (board.summary(p.payload),)
    return ()


def _superseded(proposal: Proposal[Payload], found: tuple[Proposal[Payload], ...], conversation_id: int) -> bool:
    """Whether a later proposal of the same topic would be the one taken in `conversation_id` in place of `proposal`."""
    topic = encode(proposal.payload)[0]
    return any(p.id > proposal.id and encode(p.payload)[0] == topic
               and (topic == OUTSIDE.name or p.conversation_id == conversation_id)
               for p in found if p.id is not None and proposal.id is not None)


async def _focused(speaker: Person, now: datetime) -> bool:
    """Whether they are focused; True when that cannot be read."""
    try:
        typed = await services.get(Focus).typed_at(speaker.household_id, speaker.id)
    except FocusUnavailable:
        return True
    return typed is not None and (now - typed).total_seconds() < RATES.typing_within_s
