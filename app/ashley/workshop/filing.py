"""What filing one bench into another did (`workshop.Workshop.file`), and what a filed piece was."""

from dataclasses import dataclass
from typing import Literal

from .reasons import Reason


@dataclass(frozen=True)
class Filed:
    """`outcome` is `filed`; `in_project` when the bench to file was listed or had no chat on it; or the reason the
    bench filed into refused the first command that it refused. Nothing changed on either bench unless `filed`. `pieces` is how many pieces were carried over and `chats` how many chats
    moved with them; both 0 when refused."""

    outcome: Literal["filed", "in_project"] | Reason
    pieces: int
    chats: int


@dataclass(frozen=True)
class FiledFrom:
    """The piece a filed one is a copy of: `piece_id` on bench `bench_id`, the chat's own, closed by the filing."""

    bench_id: int
    piece_id: int
