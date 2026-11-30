"""An errand's card (`GET /api/work/errands/{kind}/{id}`) read from the records that already hold it: the checks in
`wakes` (`Wakes.errand_checks`), what each check's turn did (`outside_actions`, by the check's cause), what her answer to
it cited (`Turn.shown`) and the proposals made in its turn (`ashley.channels.board.pending`); or, for a one-shot errand,
its row in `Errands`. Nothing here decides anything from her words."""

from collections import defaultdict
from zoneinfo import ZoneInfo

from .. import services
from ..channels import board
from ..conversations.conversations import Conversations
from ..conversations.model import Turn
from ..conversations.quiet import QUIET
from ..errands.errands import Errands
from ..people.model import Person as PersonRecord
from ..people.people import People
from ..senses.repeat import LOCAL_FORMAT
from ..senses.wakes import Check, Wakes
from .errand_card_models import ErrandAssumed, ErrandCard, ErrandCheck, ErrandForYou, ErrandStep
from .history import heard_by
from .receipt_models import wire_brought_up
from .work_models import ActionUndone

async def _words(me: PersonRecord, made_in: tuple[int, int] | None) -> str | None:
    """The person turn that asked, when it is kept and they may hear it."""
    if made_in is None:
        return None
    found = await services.get(Conversations).turns_by_id(me.household_id, (made_in[1],))
    return next((t.text for t in found if t.author != "ashley" and heard_by(t, me.id)), None)


def _step(d: board.Did) -> ErrandStep:
    undone = None if d.undone is None else ActionUndone(at=d.undone.at, how=d.undone.how)
    return ErrandStep(id=d.id, summary=d.summary, at=d.at, can_undo=d.undo is not None and d.undone is None, undone=undone)


def _check(check: Check, following: Check | None, answer: Turn | None, steps: list[board.Did]) -> ErrandCheck:
    quiet = answer is not None and answer.text == QUIET
    return ErrandCheck(id=check.id, at=check.reminder.due_at, notes=None if following is None else following.reminder.plan,
                       judged_quiet=quiet, told=check.delivered and not quiet,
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
    return [ErrandForYou(id=p.id, summary=p.summary, conversation_id=p.conversation_id, can_tap=p.tap)
            for p in await board.pending(me.household_id, me.id) if p.turn_id in turns]


async def open_errand(me: PersonRecord, first_check: int) -> ErrandCard | None:
    """The card of the open-ended errand of `me` whose first check is `first_check`; None when they have none such.
    Raises BoardUnavailable, ConversationsUnavailable, PeopleUnavailable, WakesUnavailable."""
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
    first = checks[0].reminder
    ends = first.ends_at
    confirmed = [c.assumed_confirmed_at for c in checks if c.assumed_confirmed_at is not None]
    return ErrandCard(
        kind="open_errand", id=first_check, asked_words=await _words(me, first.made_in), understood=first.brief,
        until_local=None if ends is None else ends.astimezone(zone).strftime(LOCAL_FORMAT),
        errand_checks=[_check(c, checks[i + 1] if i + 1 < len(checks) else None, answers.get(c.id), steps[c.id])
                for i, c in enumerate(checks)],
        earlier_pruned=checks[0].id != first_check,
        for_you=await _for_you(me, {a.answers for a in answers.values() if a.answers is not None}),
        assumed=[ErrandAssumed(said=a.said, taken_as=a.taken_as) for a in first.assumed],
        assumed_confirmed_at=min(confirmed, default=None))


async def one_shot(me: PersonRecord, errand_id: int) -> ErrandCard | None:
    """The card of the one-shot errand `errand_id` asked by `me`; None for one that is not theirs or not there. Raises
    BoardUnavailable, ConversationsUnavailable, ErrandsUnavailable."""
    found = await services.get(Errands).card(me.id, errand_id)
    if found is None:
        return None
    steps = sorted(await board.did_for(me.household_id, me.id, "errand", {errand_id}), key=lambda d: (d.at, d.id))
    return ErrandCard(kind="errand", id=errand_id, asked_words=await _words(me, (found.conversation_id, found.turn_id)),
                      state=found.state, errand_checks=[], earlier_pruned=False, for_you=[], told_at=found.told_at,
                      errand_steps=[_step(d) for d in steps])
