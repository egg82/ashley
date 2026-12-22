"""What filing one bench into another did (`workshop.Workshop.file`)."""

from dataclasses import dataclass
from typing import Literal

from .commands import Reason


@dataclass(frozen=True)
class Filed:
    """`outcome` is `filed`, or the reason the bench filed into refused the first command that it refused, in which
    case nothing changed on either bench. `pieces` is how many pieces were carried over and `chats` how many chats
    moved with them; both 0 when refused."""

    outcome: Literal["filed"] | Reason
    pieces: int
    chats: int
