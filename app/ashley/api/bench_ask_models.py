"""Why each of her turns on a bench was made, as the stage log shows it."""

from typing import Literal

from pydantic import BaseModel

from .outside_models import ActionCause


class TurnAsk(BaseModel):
    """What started the turn `turn_id` of hers, one of the `by_turn` of `BenchDetail.recent`. `by` `person`: a message,
    said by `speaker` (their name, null when unknown) and shown as `excerpt`, its first words; `household`: nobody's
    message, and `cause` is the record that woke her (null for a turn kept before causes were, which the screen words
    as her own). A turn the person may not hear (said privately to someone else) has no row, and a turn she took in a
    turn of hers outside any conversation has none."""

    turn_id: int
    by: Literal["person", "household"]
    speaker: str | None
    excerpt: str | None
    cause: ActionCause | None
