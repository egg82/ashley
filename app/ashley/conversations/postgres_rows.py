"""Rows to values."""

import logging
from datetime import UTC, datetime
from typing import Any, get_args

from .. import logs
from ..cause import cause_of
from .model import AgreedOutcome, Attachment, Author, Channel, Conversation, Heard, Kind, Receipts, Shown, State, Summary, Turn
from .policy import KINDS as KIND_NAMES

log = logging.getLogger(__name__)

KINDS: dict[str, Kind] = {k: k for k in KIND_NAMES}
CHANNELS: dict[str, Channel] = {c: c for c in get_args(Channel)}
AUTHORS: dict[str, Author] = {a: a for a in get_args(Author)}
HEARD: dict[str, Heard] = {h: h for h in get_args(Heard)}

TURN_COLUMNS = "id, author, speaker_id, text, at, follows, conversation_id, answers, carried_from, continued_on, attachment_title, attachment, spoken, receipts, agreed, visibility, owner_id, shown, cause_kind, cause_id, choices, unmeasured"


def utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC)


def turn_from(row: tuple[Any, ...]) -> Turn:
    attached = None if row[11] is None else Attachment(row[10], row[11])
    shown = tuple(s for x in row[17] if (s := Shown.from_json(x)) is not None)
    if len(shown) < len(row[17]):
        logs.info(log, "shown.skipped", turn=row[0], count=len(row[17]) - len(shown))
    return Turn(row[0], AUTHORS[row[1]], row[2], row[3], utc(row[4]), row[5], row[6], row[7], row[8], row[9], attached,
                row[12], None if row[13] is None else Receipts.from_json(row[13]),
                None if row[14] is None else AgreedOutcome.from_json(row[14]), HEARD[row[15]], row[16],
                shown, cause_of(row[18], row[19]), tuple(str(c) for c in row[20]),
                tuple(str(f) for f in row[21]))


def conversation_from(row: tuple[Any, ...], participants: frozenset[int], turns: tuple[Turn, ...],
                      state: State, channel: str | None, place: str | None, eval: bool,
                      chat_id: int | None = None) -> Conversation:
    """`row` is id, household_id, kind, started_at, last_activity_at."""
    return Conversation(row[0], row[1], KINDS[row[2]], participants, utc(row[3]), utc(row[4]), state, turns,
                        None if channel is None else CHANNELS[channel], place,
                        eval, chat_id)


def summary_from(row: tuple[Any, ...], state: State) -> Summary:
    """`row` is id, kind, started_at, last_activity_at, channel, place, turn count."""
    return Summary(row[0], KINDS[row[1]], state, utc(row[2]), utc(row[3]), None if row[4] is None else CHANNELS[row[4]], row[5], row[6])
