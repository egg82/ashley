"""What a turn's `Inbound` says about agreeing to held calls (`ashley.tools.outside`) and whose setting decides what it
may just do (`ashley.tools.trusting`), read from the fields the adapter set, never from what was said."""

from ..tools.outside import Standing
from ..tools.tools import Tools
from ..tools.trusting import Trusting
from .audience import owner_alone
from .model import Inbound


def of(inbound: Inbound) -> Standing | None:
    """The speaker's standing; None when the channel names no speaker. The reply is `private` when it reaches the speaker
    alone (`audience.owner_alone`); the turn is `agreeing` when it is a person's own message with no tainted origin, and
    `unasked` when no person's message started it (`Inbound.unprompted`), with the record that did as its `cause`."""
    if inbound.speaker_id is None:
        return None
    return Standing(inbound.household_id, inbound.speaker_id, owner_alone(inbound),
                    inbound.author == "person" and inbound.taint is None, inbound.unprompted,
                    inbound.cause if inbound.unprompted else None)


def heard(inbound: Inbound) -> int | None:
    """The person a voice match names on a person's own, untainted message whose reply does not reach one person alone
    (a satellite, the tablet): they may agree to or decline what was held for them. None otherwise, and whenever the
    match decided no one."""
    if inbound.author != "person" or inbound.taint is not None or owner_alone(inbound):
        return None
    return inbound.heard_as


def trusting(inbound: Inbound, source: Tools) -> Tools:
    """`source` behind the approvals of the connection each call goes through, and the person's own for a call with none
    (`tools.trusting.Trusting`), on a turn no person's message started (`Inbound.unprompted`), whether it names a person or
    not; as it is on any other. A person's own message is their yes, so what they ask for in it is not offered back to
    them."""
    if not inbound.unprompted:
        return source
    return Trusting(source, inbound.household_id, inbound.speaker_id)
