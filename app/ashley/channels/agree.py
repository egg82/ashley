"""Answering a proposal by a tap: a person turn that is a command, not a message (`docs/decisions.md`, "Every proposal is
answered by a tap"). `Inbound.agree` or `Inbound.decline` names the proposal, of any topic; the turn has no text and a null
`taint`, so no model writes the answer and no model step follows it. Agree carries out exactly what was stored: held calls
as `carry_out` does (`tools.outside`), any other kind by the code its confirm tool runs (`tools.proposal_carry`). No thanks
takes the proposal and does nothing with it. What became of each is kept on the person's turn (`Turn.agreed`): a record the page shows
beside it, built from code's summaries and never from what a call returned. No turn of hers is stored.

Refused with a typed reason, before anything is stored: `gone` (no such proposal is waiting: answered already, replaced
by a later one, or never made), `expired` (past the time limit of the tool that proposed it, `board.ttl_s`), `not_yours`
(made to another person, or in another household). The turn is checkpointed like any (`InFlight`): a runner that stops partway is succeeded by another that
carries nothing out twice and records an interrupted run, whose calls may or may not have taken effect.

Logs `agree.refused` (proposal, person, reason), `agree.done` (proposal, conversation, person turn, duration_ms) and
`agree.failed` (proposal, error class), each naming the proposal. Never arguments, summaries or results."""

import json
import logging
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal

from .. import logs, services
from ..conversations.conversations import ConversationClosed, ConversationsUnavailable
from ..conversations.inflight import ClaimLost, InFlight, InFlightUnavailable
from ..conversations.model import AgreedCall, AgreedOutcome
from ..inference.model import ToolCall, ToolResult
from ..people.people import PeopleUnavailable
from ..senses.proposal_payloads import OUTSIDE, TOPICS, HeldCalls, Payload, Topic, encode
from ..senses.proposals import Proposal, ProposalRefused, Proposals, ProposalsUnavailable, refusal
from ..tools import outside_config, proposal_carry
from ..tools.tools import ToolsUnavailable
from . import board, chat_turns, person_turn, speaker
from .checkpoint import Checkpoint, dumps
from .inflight import Saved
from .landing import Landing
from .live_turn import Showing
from .model import Inbound
from .respond import LIMITS
from .tool_loop import Progress

log = logging.getLogger("ashley.channels")
AgreeRefusal = Literal["gone", "expired", "not_yours"]
CALL_ID = "agreed"
_REASONS: dict[str, AgreeRefusal] = {"none": "gone", "same_turn": "gone", "expired": "expired", "not_yours": "not_yours"}


class AgreeError(Exception):
    """Base of what `agree` raises on purpose."""


class AgreeRefused(AgreeError):
    """The proposal cannot be answered; `reason` says why."""

    def __init__(self, reason: AgreeRefusal) -> None:
        super().__init__(reason)
        self.reason: AgreeRefusal = reason


class AgreeUnavailable(AgreeError):
    """A system answering needs (People, Conversations, Proposals, InFlight, the household's house for a change to it)
    could not be reached. Transient: the proposal is still there unless it was already taken."""


@dataclass(frozen=True)
class Agreed:
    """What answering did: `outcome`, kept on the person's turn in `conversation_id`."""

    conversation_id: int
    outcome: AgreedOutcome


async def agree(inbound: Inbound) -> Agreed:
    """The proposal `inbound.agree` carried out for `inbound.speaker_id`, or `inbound.decline` dropped, the person turn stored with what
    became of it on `inbound.thread`, or in the speaker's chat it was made in (`chat_turns.held_in`). Raises ValueError unless exactly one of the two is set, `text` is empty,
    `speaker_id` is set, `author` is `person` and `taint` is None, AgreeRefused, AgreeUnavailable."""
    proposal_id = _checked(inbound)
    started = time.perf_counter()
    config = outside_config.load()
    try:
        who = await speaker.who(inbound)
        inbound = await chat_turns.held_in(inbound, await _open(inbound, proposal_id))
        text = config.agreed_turn if inbound.decline is None else config.declined_turn
        conversation, said = await person_turn.stored(replace(inbound, text=text), who.speaker)
        showing = Showing(inbound)
        showing.stored()
        saved = Checkpoint(inbound, conversation.id, said.id, inbound.speaker_id, {}, Progress((), 0, 0), turn=showing.turn)
        work = Saved(await services.get(InFlight).begin(conversation.id, said.id, dumps(saved)), saved)
        outcome = await _finished(work, saved, showing)
    except ProposalRefused as e:
        raise _refused(inbound, _REASONS[e.reason]) from e
    except (PeopleUnavailable, ConversationsUnavailable, ConversationClosed, ProposalsUnavailable, InFlightUnavailable,
            ClaimLost, ToolsUnavailable, board.BoardUnavailable) as e:
        logs.warning(log, "agree.failed", proposal=proposal_id, error=type(e).__name__)
        raise AgreeUnavailable() from e
    logs.info(log, "agree.done", proposal=proposal_id, declined=inbound.decline is not None, conversation=conversation.id, turn=said.id, duration_ms=int((time.perf_counter() - started) * 1000))
    return Agreed(conversation.id, outcome)


async def resume(work: Saved) -> None:
    """The agree turn `work` holds finished by the runner that claimed it: calls that already ran are not run again, a run
    interrupted is recorded as one, and the outcome is kept on the person turn. A proposal gone by then ends the work
    with no outcome."""
    saved = work.checkpoint
    showing = Showing(saved.inbound, saved.turn)
    try:
        await _finished(work, saved, showing)
    except ProposalRefused as e:
        logs.warning(log, "agree.refused", proposal=_named(saved.inbound), resumed=True, reason=_REASONS[e.reason])
        await work.drop()
    except ClaimLost:
        return
    except Exception as e:
        logs.warning(log, "agree.failed", proposal=_named(saved.inbound), resumed=True, error=type(e).__name__)


def _checked(inbound: Inbound) -> int:
    if inbound.text or inbound.speaker_id is None or inbound.author != "person" or inbound.taint is not None:
        raise ValueError("an answer by a tap has no text and is a person's own, untainted turn")
    return _named(inbound)


def _named(inbound: Inbound) -> int:
    """The proposal the tap answers. Raises ValueError unless it is an agreement or a no, and not both."""
    if inbound.agree is not None and inbound.decline is None:
        return inbound.agree
    if inbound.decline is not None and inbound.agree is None:
        return inbound.decline
    raise ValueError("a tap agrees to one proposal or declines one")


def _refused(inbound: Inbound, reason: AgreeRefusal) -> AgreeRefused:
    logs.info(log, "agree.refused", proposal=_named(inbound), person=inbound.speaker_id, reason=reason)
    return AgreeRefused(reason)


async def _found(proposal_id: int) -> Proposal[Payload] | None:
    """The waiting proposal of that id, whatever its topic. Raises ProposalsUnavailable."""
    for topic in TOPICS:
        found = await services.get(Proposals).find(proposal_id, topic)
        if found is not None:
            return found
    return None


async def _open(inbound: Inbound, proposal_id: int) -> int:
    """The conversation the proposal was made in. Raises AgreeRefused unless it waits, was made to this speaker and has
    not lapsed; AgreeUnavailable, with it still waiting, when what they agree to could not be done now;
    ProposalsUnavailable, ToolsUnavailable."""
    found = await _found(proposal_id)
    if found is None:
        raise _refused(inbound, "gone")
    if found.household_id != inbound.household_id or found.made_by != inbound.speaker_id:
        raise _refused(inbound, "not_yours")
    if refusal(found, found.turn_id + 1, datetime.now(UTC), board.ttl_s(found.payload)) == "expired":
        raise _refused(inbound, "expired")
    if inbound.decline is None and not await proposal_carry.ready(found):
        logs.warning(log, "agree.failed", proposal=proposal_id, error="not_ready")
        raise AgreeUnavailable()
    return found.conversation_id


async def _finished(work: Saved, saved: Checkpoint, showing: Showing) -> AgreedOutcome:
    """What became of the proposal once it is answered, kept on the person turn through `work` and shown on the
    screens. Raises ProposalRefused when the proposal went before it could be taken, ClaimLost, InFlightUnavailable."""
    outcome = await work.guarded(_outcome(work, saved))
    await work.agreed(outcome)
    showing.stored()
    return outcome


async def _outcome(work: Saved, saved: Checkpoint) -> AgreedOutcome:
    """The outcome saved when it was already carried out, an interrupted one when that began and did not finish, else the
    proposal carried out (recorded begun before, and the outcome saved after). A no carries out nothing, so it is only
    taken: a runner that finds it already gone refuses it `gone`."""
    done = saved.progress.done.get(CALL_ID)
    if done is not None:
        return AgreedOutcome.from_json(json.loads(done.content))
    if CALL_ID in saved.started:
        return AgreedOutcome(interrupted=True)
    found = await _found(_named(saved.inbound))
    if found is None:
        raise ProposalRefused("none")
    words = await board.words(found)
    if saved.inbound.decline is not None:
        taken = await _taken(saved, found)
        dropped = [c.summary for c in taken.payload.calls] if isinstance(taken.payload, HeldCalls) else [words]
        return AgreedOutcome(tuple(AgreedCall(s, "declined") for s in dropped))
    await work.starting(ToolCall(CALL_ID, "carry_out", {}))
    outcome = AgreedOutcome(await _carried(saved, found, words))
    await work.ran(ToolResult(CALL_ID, json.dumps(outcome.to_json())))
    return outcome


async def _carried(saved: Checkpoint, found: Proposal[Payload], words: str) -> tuple[AgreedCall, ...]:
    """`found` taken and carried out, and what became of it. Raises ProposalRefused, ProposalsUnavailable."""
    if isinstance(found.payload, HeldCalls):
        landing = Landing(saved.inbound, (saved.conversation_id, saved.said_id), LIMITS)
        return await landing.agreed(CALL_ID, _named(saved.inbound))
    got = await proposal_carry.carry(CALL_ID, await _taken(saved, found))
    return (AgreedCall(words, "failed" if got.is_error else "ran"),)


async def _taken(saved: Checkpoint, found: Proposal[Payload]) -> Proposal[Payload]:
    """`found` consumed by the tap's own turn, which is stored after the one it was proposed in: of two taps at once, on
    either site, one gets it. Raises ProposalRefused, ProposalsUnavailable."""
    if saved.inbound.speaker_id is None:
        raise ValueError("nobody answers")
    return await services.get(Proposals).take_by_id(_named(saved.inbound), _topic(found.payload), saved.inbound.speaker_id,
                                                    saved.said_id, board.ttl_s(found.payload),
                                                    declined=saved.inbound.decline is not None)


def _topic(payload: Payload) -> Topic[Payload]:
    name = encode(payload)[0]
    return next(t for t in TOPICS if t.name == name)


@dataclass(frozen=True)
class Waiting:
    """The proposal a person can agree to, the turn it was held in, and her names for Agree and No thanks (None for the
    usual words)."""

    id: int
    turn_id: int
    yes_label: str | None = None
    no_label: str | None = None


async def waiting(person_id: int, household_id: int) -> Waiting | None:
    """The proposal `person_id` can agree to now and the turn it was held in, for a page to show Agree under that turn's
    answer; None when none waits, it has lapsed, or the store cannot be read."""
    try:
        found = await services.get(Proposals).pending(person_id, 0, OUTSIDE)
    except ProposalsUnavailable:
        logs.warning(log, "agree.unavailable", where="waiting")
        return None
    if found is None or found.id is None or found.household_id != household_id:
        return None
    if refusal(found, found.turn_id + 1, datetime.now(UTC), outside_config.load().proposal_ttl_s) is not None:
        return None
    return Waiting(found.id, found.turn_id, found.yes_label, found.no_label)
