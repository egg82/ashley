"""The reads of `Workshop` that go between person turns (`By.turn`) and the pieces their commands touched."""

from abc import ABC, abstractmethod

from .errors import WorkshopUnavailable
from .model import Owner


class TurnReads(ABC):
    """Inherited by `Workshop`, which is how callers reach these."""

    async def piece_turns(self, owner: Owner, pieces: frozenset[tuple[int, int]]
                          ) -> dict[tuple[int, int], tuple[tuple[int, bool], ...]]:
        """For each (bench id, piece id) of `pieces` on `owner`'s benches, the person turns whose accepted commands
        touched the piece, as `turn_pieces` counts a touch, the one that made it first; with each turn, whether the
        command was hers. A piece no turn touched, or on another's bench, has no entry. Raises WorkshopUnavailable.
        Reads only. Not abstract: an implementation that keeps no command log raises WorkshopUnavailable."""
        raise WorkshopUnavailable("this workshop keeps no command log")

    async def pieces_of_turns(self, owner: Owner, turns: frozenset[tuple[int, int]]
                              ) -> dict[tuple[int, int], tuple[tuple[int, bool], ...]]:
        """For each (bench id, person turn id) of `turns` on `owner`'s benches, the pieces still on the bench's layout or
        shelf that the turn's accepted commands touched, as `turn_pieces` counts a touch; with each, whether the command
        was hers. A turn that touched none, or on another's bench, has no entry. One statement however many turns. Raises
        WorkshopUnavailable. Reads only. Not abstract: an implementation that keeps no command log raises
        WorkshopUnavailable."""
        raise WorkshopUnavailable("this workshop keeps no command log")

    @abstractmethod
    async def turn_pieces(self, owner: Owner, bench_id: int, turns: frozenset[int]) -> dict[int, tuple[int, ...]]:
        """For each of `turns` (person turn ids, as `By.turn` holds them) that made accepted commands of hers on the
        bench, the sorted ids of the pieces they touched, both ends of a link; commands since undone count. A turn with
        none has no entry. Raises BenchNotFound; WorkshopUnavailable. Reads only."""

    async def own_turn_pieces(self, owner: Owner, bench_id: int, turns: frozenset[int]) -> dict[int, tuple[int, ...]]:
        """As `turn_pieces`, for the person's own commands made with one of `turns` (an upload or a change sent from a
        chat). Raises BenchNotFound; WorkshopUnavailable. Reads only. Not abstract: an implementation that keeps no
        command log raises WorkshopUnavailable."""
        raise WorkshopUnavailable("this workshop keeps no command log")
