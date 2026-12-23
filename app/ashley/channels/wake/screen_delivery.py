"""Fired reminders routed to a screen (the kiosk), tried by the push singleton (`ashley.channels.push.later.drain`). Her
turn is already on the device's thread, which its page shows (`reminder_turn`); a try says her stored answer aloud on
that screen alone (`ashley.channels.kiosk.announce.say_on`), which reaches them when the page reports itself in the
foreground, someone is home or it cannot be known, and the clip is stored. Otherwise the reminder goes on to the phone
after its tries (`device_delivery`). `how` in the log is `said`, `not_showing` (no page of that screen in the
foreground), `nobody_home`, `no_line` (an answer with no words), `clips_unavailable` or `unknown` (the open screens
could not be read, or the reminder names none).

The clip is announced before the try is recorded, so a pod that dies between the two has it said again by the next try:
heard twice rather than never."""

from ... import services
from ...conversations.model import Turn
from ...live.screens import Screens, ScreensUnavailable
from ...senses.presence import Presence
from ...senses.wakes import Delivery
from ..kiosk import announce
from ..push.plain import plain_text
from . import device_delivery


async def deliver() -> int:
    """Try each fired reminder whose next try is at its screen; how many were tried."""
    return await device_delivery.deliver("screen", _said)


async def _said(delivery: Delivery, answer: Turn) -> tuple[bool, str]:
    if delivery.device_id is None:
        return False, "unknown"
    line = plain_text(answer.text).strip()
    if not line:
        return False, "no_line"
    try:
        open_screens = await services.get(Screens).open_screens(delivery.household_id, announce.PRESENT_S)
    except ScreensUnavailable:
        return False, "unknown"
    home = await services.get(Presence).home(delivery.household_id)
    to = announce.at_kiosk(delivery.household_id, delivery.device_id, open_screens, home)
    if not to:
        return False, "nobody_home" if home == frozenset() else "not_showing"
    clip = await announce.say_on(delivery.household_id, delivery.device_id, line, 0, to)
    return (False, "clips_unavailable") if clip is None else (True, "said")
