"""A reminder falling due, taken up by the `wakes` singleton (`runner`): her turn on it (`reminder_turn`), and, when it
repeats, when it is due next: the first occurrence after now or after its own time, whichever is later, in the
household's zone (`ashley.senses.repeat.next_after`). So an occurrence missed while she was down fires once, late, and
the next is still to come, never every missed one in turn. An errand never repeats by rule: its next check is the one
its turn sets (`ashley.tools.errand_step`), stored by then."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from ... import services
from ...people.people import People
from ...senses.repeat import next_after
from ...senses.asked import Asked
from ...senses.wakes import Outcome, Reminder, Wakes
from ..respond import RespondRefused, respond
from . import reminder_device, reminder_turn


async def fired(wake_id: int, reminder: Reminder) -> tuple[Outcome, datetime | None]:
    """What came of it (`turn`, `failed` when the model refused, `no_person` when whom it is for is no
    longer of the household; who asked may since have been removed from it) and its next occurrence, or None for a one-off. Its turn is on the device its route names
    when that device still fits (`reminder_device.of`), else the phone's. Raises PeopleUnavailable, DevicesUnavailable
    and RespondUnavailable, which leave it due, as WakesUnavailable does."""
    household = await services.get(People).household(reminder.household_id)
    if household is None:
        return "no_person", None
    zone = ZoneInfo(household.timezone)
    nxt = None if reminder.repeat is None else next_after(reminder.repeat, max(datetime.now(UTC), reminder.due_at), zone)
    person = next((p for p in household.people if p.id == reminder.person_id), None)
    made_by = next((p for p in household.ever if p.id == reminder.made_by), None)
    if person is None or made_by is None:
        return "no_person", nxt
    try:
        listed = await reminder_device.of(reminder)
        asked = await _asked(wake_id, reminder)
        await respond(reminder_turn.inbound(wake_id, reminder, person, made_by,
                                            None if listed is None else listed.device, zone, asked))
    except RespondRefused:
        return "failed", nxt
    return "turn", nxt


async def _asked(wake_id: int, reminder: Reminder) -> tuple[Asked, ...]:
    """What the errand's earlier checks asked its person's OK for, oldest first; nothing for a reminder that is no
    errand. Raises WakesUnavailable."""
    if reminder.ends_at is None:
        return ()
    wakes = services.get(Wakes)
    first = (await wakes.first_checks(reminder.household_id, (wake_id,))).get(wake_id, wake_id)
    checks = await wakes.errand_checks(reminder.household_id, reminder.person_id, first)
    return tuple(c.asked for c in checks if c.id < wake_id and c.asked is not None)
