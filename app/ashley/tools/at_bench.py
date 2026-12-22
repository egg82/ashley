"""A bench's tools, answering that every call to them works that bench (`Tools.bench`), so a call held on it is run only
there (`senses.held_bench`). `ashley.channels.turn_tools` puts it round each source it builds for a bench."""

from collections.abc import Sequence

from ..inference.model import Tier, ToolCall, ToolResult
from ..senses.held_bench import OnBench
from .action_judge import Vetting
from .tools import Catalogue, Tools


class AtBench(Tools):
    def __init__(self, source: Tools, bench: OnBench) -> None:
        self._source = source
        self._bench = bench

    async def catalogue(self) -> Catalogue:
        return await self._source.catalogue()

    async def call(self, call: ToolCall) -> ToolResult:
        return await self._source.call(call)

    async def tier(self, call: ToolCall) -> Tier | None:
        return await self._source.tier(call)

    async def connection(self, call: ToolCall) -> int | None:
        return await self._source.connection(call)

    async def bench(self, call: ToolCall) -> OnBench | None:
        return self._bench

    async def vetted(self, call: ToolCall, words: Sequence[str]) -> Vetting | None:
        return await self._source.vetted(call, words)

    async def shown(self, call: ToolCall) -> str | None:
        return await self._source.shown(call)
