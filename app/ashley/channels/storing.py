"""What of her reply is stored and queued with it (`respond` step 7): the turn answering a person's, and what goes out
through the `Outbox` in the same transaction."""

import logging

from .. import logs
from ..conversations.model import NewTurn, Receipts, Shown
from ..inference.reply import Reply
from ..people.model import Person
from . import aloud, choices, history, to_phone, unmeasured, unprompted
from .model import Inbound, Outbound
from .outbox import Pushed
from .push.later import PREFIX as PUSH_PREFIX, thread
from .render import delivered, render

log = logging.getLogger("ashley.channels")

NOTHING = "I looked into it and found nothing to tell."
"""What is held for a look that ended with no words of hers, so it is never silent."""


def stored(reply: Reply, inbound: Inbound, speaker: Person | None, phone: int | None, conversation_id: int,
           said_id: int, queued: tuple[Pushed, ...] = (),
           receipts: Receipts | None = None, shown: tuple[Shown, ...] = ()) -> tuple[NewTurn, tuple[Pushed, ...]]:
    """Her turn answering the person turn `said_id` and what is queued with it: `queued` and the copy to the phone, in
    which case the turn holds `text`, private to the speaker, and `held` (a standing errand's finding Initiative kept quiet); else the field the medium delivers, heard as the
    channel's turns are; on an unprompted turn that does not go out, `unprompted.QUIET`. The turn carries `receipts`
    (what code shows beside her words), and on a spoken channel nothing of them is said: they go to the speaker's phone,
    in the copy when she chose to send one, else on their own (`receipt_push`), as a held change does from a channel
    that offers no Agree. The turn carries `spoken` when the
    message offered her to answer aloud and she did (`aloud.spoken`), `shown`, what her calls brought up beside her
    words, the answers she offered to her own question (`choices.kept`) and the figures nothing measured
    (`unmeasured.kept`), all of which only a page draws."""
    heard = reply
    reply = unprompted.as_said(reply, inbound)
    copy = to_phone.copy(reply, phone, inbound.household_id, conversation_id, receipts)
    alone = receipt_push(receipts, inbound, phone, conversation_id, silent=reply is not heard,
                         speaker_id=None if speaker is None else speaker.id) if copy is None else None
    queued = (*queued, *((alone,) if alone is not None else ()),
              *held(heard, inbound, said_id, conversation_id))
    voice = aloud.spoken(reply, inbound, conversation_id)
    offered = choices.kept(reply, inbound)
    figures = unmeasured.kept(reply, inbound)
    if inbound.unprompted:
        logs.info(log, "wake.outcome", conversation=conversation_id,
                  outcome="phone" if copy is not None else "thread" if reply is heard else "silent")
    if copy is not None:
        said = NewTurn("ashley", reply.text, None, *history.heard(inbound, speaker, to_phone=True), answers=said_id,
                       spoken=voice, receipts=receipts, shown=shown, choices=offered, unmeasured=figures)
        return said, (*queued, copy)
    return NewTurn("ashley", delivered(reply, inbound.medium), None, *history.heard(inbound, speaker),
                   answers=said_id, spoken=voice, receipts=receipts, shown=shown, choices=offered, unmeasured=figures), queued


def receipt_push(receipts: Receipts | None, inbound: Inbound, phone: int | None,
                 conversation_id: int, silent: bool = False, speaker_id: int | None = None) -> Pushed | None:
    """The receipts alone, queued for the phone of `phone` (`to_phone.reachable`), when the turn is on a spoken channel,
    which says none of them, or `silent`: she was woken and kept it to herself, so no reply carries them: an `Outbound`
    with no body. A change held for an OK (`Receipts.proposal_id`) on a channel that offers no Agree (not a page, not
    their phone's own thread: a Discord DM) goes to `speaker_id`'s phone the same way, so its notification's Agree
    answers it on the go. None when there are none (the choice rows of `Receipts.facts` are the bench page's alone) or the
    receipts go out with her reply; and
    when the speaker has no phone to reach it is logged `receipts.unshown` (conversation, medium, done, held) and the
    stored turn is where they are kept."""
    if receipts is None or not (receipts.done or receipts.held):
        return None
    if not (inbound.medium == "spoken" or (silent and inbound.unprompted)):
        return _agree_push(receipts, inbound, speaker_id, conversation_id)
    if phone is None:
        logs.info(log, "receipts.unshown", conversation=conversation_id, medium=inbound.medium, done=len(receipts.done),
                  held=len(receipts.held))
        return None
    return Pushed(inbound.household_id, thread(phone), Outbound(conversation_id, "text", "", receipts=receipts))


def _agree_push(receipts: Receipts, inbound: Inbound, speaker_id: int | None, conversation_id: int) -> Pushed | None:
    if speaker_id is None or receipts.proposal_id is None or inbound.paged or inbound.thread.startswith(PUSH_PREFIX):
        return None
    return Pushed(inbound.household_id, thread(speaker_id), Outbound(conversation_id, "text", "", receipts=receipts))


def held(reply: Reply, inbound: Inbound, said_id: int, conversation_id: int) -> tuple[Pushed, ...]:
    """What of a standing errand's round `Initiative` kept quiet, for the asker's next reply to tell (`Pushed.held`): her
    words when she had something to say (`says` not `none`) and the turn did not go out (the person's own quiet hours).
    On a check whose words wait for her next reply (`Inbound.tells_next`), her words whatever her `says`, which the store
    keeps only when the check is the errand's last (`Pushed.look`). Nothing for any other turn."""
    if inbound.tells_next:
        return (Pushed(inbound.household_id, inbound.thread, Outbound(conversation_id, inbound.medium, reply.text or
                       NOTHING), said_id, held=True, asker=inbound.speaker_id, look=inbound.errand),)
    if inbound.method is None or not inbound.later or reply.says == "none" or not reply.text:
        return ()
    if unprompted.speaks(reply, inbound):
        return ()
    return (Pushed(inbound.household_id, inbound.thread, Outbound(conversation_id, inbound.medium, reply.text),
                   said_id, held=True, asker=inbound.speaker_id),)


async def pushed(reply: Reply, inbound: Inbound, conversation_id: int, receipts: Receipts | None = None,
                 said_id: int | None = None) -> tuple[Pushed, ...]:
    """Her answer as queued for the thread, when it goes out after the response through the `Outbox`: never on an
    unprompted turn that `Initiative` keeps quiet. `said_id` is the person turn it answers."""
    if inbound.later_by != "outbox" or not await unprompted.decided(reply, inbound, conversation_id):
        return ()
    body = await render(reply, inbound.medium, inbound.household_id)
    return (Pushed(inbound.household_id, inbound.thread, Outbound(
        conversation_id, inbound.medium, body, receipts=receipts), said_id),)
