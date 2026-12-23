"""The wire shape of the household's board on a shared screen: what she did lately that anyone there may read."""

from datetime import datetime

from pydantic import BaseModel

from ..senses.outside_record import UndoneHow


class KioskBoardRow(BaseModel):
    """One thing she did: `summary` what it came to in code's words, `at` when, `undone_how` where an Undo of it stands,
    null when none was taken. It names no person and offers no action."""

    id: int
    summary: str
    at: datetime
    undone_how: UndoneHow | None


class KioskBoard(BaseModel):
    """The newest rows first; empty when she has done nothing lately that the household may read."""

    lately: list[KioskBoardRow]
