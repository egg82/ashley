"""A `Tools` for a turn nobody asked for, in front of the turn's own and behind `outside.Outside` (`decisions.md`, "What
she may just do is a setting kept per connection, over the floor"): a call of a kind whose approvals say offer first (`trust.kinds`)
is tier `asks`, so `Outside` holds it as a proposal by its one hold path. Whose approvals apply is decided per call, by the
connection the source says it goes through (`Tools.connection`): that connection's, whoever holds it. A call that goes
through none is the turn's person's own, and a turn that names no person keeps the source's tier. Any other call has the tier
the source gives, so this only ever raises a tier, never lowers one: a kind with a `floor` is left to the floor, and
`act` changes nothing. Choices are read once each, on the first call that needs them; choices that cannot be read, or a
connection that cannot be named for a kind that has one, are offer first for every kind. Logs `trust.offered` (tool,
kind) and `trust.unreadable` (household, person, connection), never arguments."""

import logging
from collections.abc import Mapping, Sequence

from .. import logs, services
from ..inference.model import Tier, ToolCall, ToolResult
from ..senses.held_bench import OnBench
from ..trust.kinds import Kind, Kinds, Value, load
from ..trust.scope import Scope
from ..trust.trust import Trust, TrustUnavailable
from .action_judge import Vetting
from .tools import Catalogue, Tools, ToolsUnavailable

log = logging.getLogger("ashley.tools")
_KINDS = load()


class Trusting(Tools):
    def __init__(self, source: Tools, household_id: int, person_id: int | None, kinds: Kinds | None = None) -> None:
        """`person_id` is the person the turn is for, None for a turn that names none."""
        self._source, self._household_id, self._person_id = source, household_id, person_id
        self._kinds = kinds or _KINDS
        self._values: dict[Scope, Mapping[str, Value]] = {}

    async def catalogue(self) -> Catalogue:
        return await self._source.catalogue()

    async def call(self, call: ToolCall) -> ToolResult:
        return await self._source.call(call)

    async def tier(self, call: ToolCall) -> Tier | None:
        """`asks` for a call of a kind with no floor that the approvals of its connection (or, with none, its person)
        say to offer first, or that cannot be read; else the source's tier."""
        floor = await self._source.tier(call)
        kind = self._kinds.of(call.name, call.arguments)
        if kind is None or kind.floor is not None or not await self._offers(call, kind):
            return floor
        logs.info(log, "trust.offered", tool=call.name, kind=kind.kind)
        return "asks"

    async def _offers(self, call: ToolCall, kind: Kind) -> bool:
        """Whether the approvals that decide `call` say to offer it first. A kind that goes through a connection which the
        source cannot name is offered, since no one's approvals can be read for it."""
        scope: Scope
        if kind.ports:
            try:
                named = await self._source.connection(call)
            except ToolsUnavailable:
                return True
            if named is None:
                return True
            scope = Scope.of_connection(self._household_id, named)
        elif self._person_id is not None:
            scope = Scope.of_person(self._household_id, self._person_id)
        else:
            return False
        return (await self._chosen(scope)).get(kind.kind, "offer") == "offer"

    async def connection(self, call: ToolCall) -> int | None:
        return await self._source.connection(call)

    async def bench(self, call: ToolCall) -> OnBench | None:
        return await self._source.bench(call)

    async def vetted(self, call: ToolCall, words: Sequence[str]) -> Vetting | None:
        return await self._source.vetted(call, words)

    async def shown(self, call: ToolCall) -> str | None:
        return await self._source.shown(call)

    async def _chosen(self, scope: Scope) -> Mapping[str, Value]:
        if scope not in self._values:
            try:
                self._values[scope] = self._kinds.effective((await services.get(Trust).stored(scope)).values)
            except TrustUnavailable:
                logs.warning(log, "trust.unreadable", household=scope.household_id, person=scope.person_id,
                             connection=scope.connection_id)
                self._values[scope] = {}
        return self._values[scope]
