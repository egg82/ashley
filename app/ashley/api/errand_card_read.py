"""An errand's card (`GET /api/work/errands/{kind}/{id}`) read from the records that already hold it: the checks in
`wakes` (`Wakes.errand_checks`), what each check's turn did (`outside_actions`, by the check's cause), what her answer to
it cited (`Turn.shown`) and the proposals made in its turn (`ashley.channels.board.pending`), and the choices an answer
offered while it is the newest turn the person has (`Turn.choices`); or, for a one-shot errand, its row in `Errands`.
Nothing here decides anything from her words."""

from collections import defaultdict
from zoneinfo import ZoneInfo

from .. import services
from ..channels import board
from ..conversations.conversations import Conversations
from ..conversations.model import Turn
from ..conversations.quiet import QUIET
from ..errands.errands import Errands
from ..errands.model import Look
from ..people.model import Person as PersonRecord
from ..people.people import People
from ..senses.repeat import LOCAL_FORMAT
from ..senses.wakes import Check, Wakes
from .chat_standing import standing
from .errand_card_models import (
    ErrandAssumed,
    ErrandCard,
    ErrandCheck,
    ErrandForYou,
    ErrandQuestion,
    ErrandStep,
    ErrandToldIn,
)
from .history import heard_by
from .receipt_models import wire_brought_up
from .work_models import ActionUndone

async def _words(me: PersonRecord, made_in: tuple[int, int] | None) -> str | None:
    """The person turn that asked, when it is kept and they may hear it."""
    if made_in is None:
        return None
    found = await services.get(Conversations).turns_by_id(me.household_id, (made_in[1],))
    return next((t.text for t in found if t.author != "ashley" and heard_by(t, me.id)), None)


async def _told_in(me: PersonRecord, conversation_id: int | None) -> ErrandToldIn | None:
    if conversation_id is None:
        return None
    found = await services.get(Conversations).get(conversation_id)
    if found is None:
        return None
    chat_id, _ = await standing(me.household_id, me.id, found)
    return ErrandToldIn(channel=found.channel, place=found.place, chat_id=chat_id)


def _step(d: board.Did) -> ErrandStep:
    undone = None if d.undone is None else ActionUndone(at=d.undone.at, how=d.undone.how)
    return ErrandStep(id=d.id, summary=d.summary, at=d.at, can_undo=d.undo is not None and d.undone is None, undone=undone)


def _check(check: Check, following: Check | None, answer: Turn | None, steps: list[board.Did],
           look: Look | None = None) -> ErrandCheck:
    quiet = answer is not None and answer.text == QUIET and check.reminder.route != "next_reply"
    return ErrandCheck(id=check.id, at=check.reminder.due_at, notes=None if following is None else following.reminder.plan,
                       judged_quiet=quiet, finding=None if look is None else look.result,
                       told=look.told_at is not None if look is not None else check.delivered and not quiet,
                       errand_steps=[_step(d) for d in sorted(steps, key=lambda d: (d.at, d.id))],
                       brought_up=[] if answer is None else wire_brought_up(answer.shown))


async def _answers(household_id: int, checks: tuple[Check, ...]) -> dict[int, Turn]:
    found: dict[int, Turn] = {}
    for c in checks:
        answer = await services.get(Conversations).answer_to(household_id, f"wake:{c.id}")
        if answer is not None:
            found[c.id] = answer
    return found


async def _for_you(me: PersonRecord, turns: set[int]) -> list[ErrandForYou]:
    return [ErrandForYou(id=p.id, summary=p.summary, conversation_id=p.conversation_id, can_tap=p.tap,
                          yes_label=p.yes_label if p.tap else None, no_label=p.no_label if p.tap else None)
            for p in await board.pending(me.household_id, me.id) if p.turn_id in turns]


async def _question(me: PersonRecord, answers: dict[int, Turn]) -> ErrandQuestion | None:
    """The question an answer offered choices with, when that answer is the newest turn of the person's conversations:
    anything said after it, the person's answer typed elsewhere or the next check, takes it off."""
    asking = [a for a in answers.values() if a.choices and heard_by(a, me.id)]
    if not asking:
        return None
    newest = (await services.get(Conversations).of_person(me.household_id, me.id, 1)).items
    found = next((a for a in asking if newest and a.conversation_id == newest[0].id
                  and a.at == newest[0].last_activity_at), None)
    return None if found is None else ErrandQuestion(text=found.text, answer_choices=list(found.choices))


async def open_errand(me: PersonRecord, first_check: int) -> ErrandCard | None:
    """The card of the open-ended errand of `me` whose first check is `first_check`; None when they have none such.
    Raises BoardUnavailable, ConversationsUnavailable, ErrandsUnavailable, PeopleUnavailable, WakesUnavailable."""
    checks = await services.get(Wakes).errand_checks(me.household_id, me.id, first_check)
    if not checks:
        return None
    household = await services.get(People).household(me.household_id)
    zone = ZoneInfo("UTC" if household is None else household.timezone)
    answers = await _answers(me.household_id, checks)
    ids = {c.id for c in checks}
    steps: dict[int, list[board.Did]] = defaultdict(list)
    for d in await board.did_for(me.household_id, me.id, "open_errand", ids):
        if d.cause is not None:
            steps[d.cause.id].append(d)
    first, live = checks[0].reminder, checks[-1]
    looks = {f.wake_id: f for f in await services.get(Errands).looks(me.id, ids, len(ids))}
    look = next(iter(looks.values()), None)
    ends = first.ends_at
    return ErrandCard(
        kind="open_errand", id=first_check, asked_words=await _words(me, first.made_in), understood=live.reminder.brief,
        until_local=None if ends is None else ends.astimezone(zone).strftime(LOCAL_FORMAT),
        errand_checks=[_check(c, checks[i + 1] if i + 1 < len(checks) else None, answers.get(c.id), steps[c.id], looks.get(c.id))
                for i, c in enumerate(checks)],
        earlier_pruned=checks[0].id != first_check,
        for_you=await _for_you(me, {a.answers for a in answers.values() if a.answers is not None}),
        assumed=[ErrandAssumed(said=a.said, taken_as=a.taken_as) for a in live.reminder.assumed],
        told_at=None if look is None else look.told_at,
        told_in=None if look is None else await _told_in(me, look.told_conversation_id),
        assumed_confirmed_at=live.assumed_confirmed_at, question=await _question(me, answers))


async def one_shot(me: PersonRecord, errand_id: int) -> ErrandCard | None:
    """The card of the one-shot errand `errand_id` asked by `me`; None for one that is not theirs or not there. Raises
    BoardUnavailable, ConversationsUnavailable, ErrandsUnavailable."""
    found = await services.get(Errands).card(me.id, errand_id)
    if found is None:
        return None
    steps = sorted(await board.did_for(me.household_id, me.id, "errand", {errand_id}), key=lambda d: (d.at, d.id))
    return ErrandCard(kind="errand", id=errand_id, asked_words=await _words(me, (found.conversation_id, found.turn_id)),
                      state=found.state, errand_checks=[], earlier_pruned=False, for_you=[], told_at=found.told_at,
                      told_in=await _told_in(me, found.told_conversation_id),
                      errand_steps=[_step(d) for d in steps])
