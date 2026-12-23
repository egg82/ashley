"""The outside record in lists, for tests that wire `OutsideRecord` without a database: what `done` was given, the
list entities `wrote` named and the entries `quieted` was given."""

from collections.abc import Sequence
from datetime import datetime

from ashley.senses.outside_record import CauseKind, DoneAction, HouseholdAction, OutsideRecord, QuietEntry, QuietLately, Recorded, Settled


class MemoryRecord(OutsideRecord):
    """The outside record in lists: what `done` was given, and the list entities `wrote` named."""

    def __init__(self) -> None:
        self.actions: list[DoneAction] = []
        self.writes: set[tuple[int, str]] = set()
        self.quiet: list[QuietEntry] = []

    async def done(self, action: DoneAction) -> None:
        self.actions.append(action)

    async def of_turn(self, conversation_id: int, turn_id: int) -> tuple[DoneAction, ...]:
        return tuple(a for a in self.actions if (a.conversation_id, a.turn_id) == (conversation_id, turn_id))

    async def of_person(self, household_id: int, person_id: int, limit: int) -> tuple[Recorded, ...]:
        mine = [Recorded(i, a) for i, a in enumerate(self.actions, 1) if (a.household_id, a.person_id) == (household_id, person_id)]
        return tuple(reversed(mine))[:limit]

    async def of_household(self, household_id: int, limit: int) -> tuple[HouseholdAction, ...]:
        shared = [HouseholdAction(i, a.label, a.summary, a.at, None) for i, a in enumerate(self.actions, 1)
                  if (a.household_id, a.visibility) == (household_id, "shared")]
        return tuple(reversed(shared))[:limit]

    async def of_causes(self, household_id: int, person_id: int, kind: CauseKind, ids: Sequence[int]) -> tuple[Recorded, ...]:
        return tuple(r for r in await self.of_person(household_id, person_id, len(self.actions))
                     if r.action.cause is not None and r.action.cause.kind == kind and r.action.cause.id in ids)

    async def one(self, household_id: int, person_id: int, action_id: int) -> Recorded | None:
        return next((r for r in await self.of_person(household_id, person_id, len(self.actions)) if r.id == action_id), None)

    async def claim_undo(self, household_id: int, person_id: int, action_id: int, claim_s: float) -> bool:
        raise NotImplementedError

    async def settle_undo(self, action_id: int, how: Settled | None) -> None:
        raise NotImplementedError

    async def wrote(self, household_id: int, entity: str, at: datetime) -> None:
        self.writes.add((household_id, entity))

    async def written(self, household_id: int, entities: Sequence[str]) -> bool:
        return any((household_id, e) in self.writes for e in entities)

    async def quieted(self, entry: QuietEntry) -> None:
        self.quiet.append(entry)

    async def quiet_of_person(self, household_id: int, person_id: int, latest: int) -> QuietLately | None:
        mine = [e for e in reversed(self.quiet) if (e.household_id, e.person_id) == (household_id, person_id)]
        return QuietLately(len(mine), len(self.quiet), tuple(mine[:latest])) if mine else None
