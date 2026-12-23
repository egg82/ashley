"""What the Errands store hands out."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

State = Literal["due", "running", "done", "given_up"]
Reason = Literal["attempts", "expired", "interrupted", "refused"]
Visibility = Literal["shared", "private"]


@dataclass(frozen=True)
class Errand:
    """A claimed errand: the ask is the person turn `turn_id` of `conversation_id`, `source` the key of the tool source
    it needed, and `attempt` which run this is (1 for the first)."""

    id: int
    household_id: int
    asker_id: int
    conversation_id: int
    turn_id: int
    source: str
    attempt: int
    visibility: Visibility


@dataclass(frozen=True)
class Done:
    """A finished errand: `result` is what she says she did, `visibility` how widely the ask was heard."""

    id: int
    asker_id: int
    source: str
    result: str
    visibility: Visibility
    finished_at: datetime


@dataclass(frozen=True)
class Held:
    """An errand of the asker's that is still open or whose result is not yet told: `state` is `due` or `running`
    (waiting on its source, then being carried out) or `done`; `ask` is the start of the person turn that asked
    (people's data, never logged), `at` when it was asked, or finished when `done`."""

    id: int
    source: str
    state: Literal["due", "running", "done"]
    ask: str
    at: datetime


@dataclass(frozen=True)
class Card:
    """A one-shot errand as its asker's card reads it: where it stands (`state`), the person turn that asked (`turn_id`
    of `conversation_id`), and when it was asked (`at`) and told (`told_at`, None until it is). `told_conversation_id`
    is where it was told, None until it is and when the place was not kept."""

    id: int
    state: State
    conversation_id: int
    turn_id: int
    at: datetime
    told_at: datetime | None
    told_conversation_id: int | None


@dataclass(frozen=True)
class Look:
    """What an errand held for her next reply (`Reminder.route` `next_reply`) found: `wake_id` its last check, `result`
    her words (people's data, never logged), when it finished, and when and where it was told, None until it is."""

    wake_id: int
    result: str
    finished_at: datetime
    told_at: datetime | None
    told_conversation_id: int | None


@dataclass(frozen=True)
class Counts:
    """What a sweep gave up on: `interrupted` running errands and `expired` due ones."""

    interrupted: int
    expired: int
