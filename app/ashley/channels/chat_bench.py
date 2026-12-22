"""The bench tools of a chat with no bench yet (`Inbound.chat_id`): the bench's own tools offered as on any bench, and
the bench made the first time she adds a piece (`bench_add`), unlisted and titled as the chat is, and set as the chat's
in one transaction (`Workshop.open_for_chat`). A chat given a bench meanwhile, on this pod or another, gets that one
and nothing is made, so a turn resumed elsewhere reaches the same bench. Every call after that is the bench's tools'."""

import time
from collections.abc import Callable, Mapping, Sequence

from .. import services
from ..chats.chats import ChatError, Chats
from ..inference.model import Tier, ToolCall, ToolResult
from ..tools import bench_results
from ..tools.action_judge import Vetting
from ..tools.bench_specs import INSTRUCTIONS, specs
from ..tools.bench_tools import RULES
from ..tools.composite import CompositeTools
from ..tools.tools import Catalogue, Tools
from ..workshop.model import Owner
from ..workshop.workshop import Workshop, WorkshopError

ADDS = "bench_add"


async def bench_of_chat(owner: Owner, chat_id: int) -> int:
    """The chat's bench, made now when it has none: unlisted, titled as the chat is. Raises ChatError, WorkshopError."""
    chat = await services.get(Chats).get(owner.household_id, owner.person_id, chat_id)
    if chat.bench_id is not None:
        return chat.bench_id
    made = await services.get(Workshop).open_for_chat(owner, chat_id, chat.title[:RULES.title_max_chars], listed=False)
    if made is not None:
        return made.id
    bench = (await services.get(Chats).get(owner.household_id, owner.person_id, chat_id)).bench_id
    assert bench is not None   # it had none to open, and a bench is never taken off a chat that stands
    return bench


class ChatBenchTools(Tools):
    def __init__(self, owner: Owner, chat_id: int, build: Callable[[int], Mapping[str, Tools]]) -> None:
        self._owner = owner
        self._chat = chat_id
        self._build = build   # the tools of a bench, by its id (`turn_tools`)
        self._inner: Tools | None = None

    async def catalogue(self) -> Catalogue:
        if self._inner is not None:
            return await self._inner.catalogue()
        return Catalogue(specs(RULES), INSTRUCTIONS)

    async def call(self, call: ToolCall) -> ToolResult:
        """Before the chat has a bench, `bench_add` makes it and anything else is `empty`, nothing being on it; a bench
        that cannot be made is `unavailable`. Never raises."""
        started = time.monotonic()
        if self._inner is None and call.name != ADDS:
            return bench_results.failed(call, started, "empty", "this chat has no bench yet; add a piece with bench_add")
        if self._inner is None:
            try:
                bench = await bench_of_chat(self._owner, self._chat)
            except (ChatError, WorkshopError, ValueError):
                return bench_results.failed(call, started, "unavailable", "the bench cannot be reached right now")
            self._inner = CompositeTools(self._build(bench))
        return await self._inner.call(call)


    async def tier(self, call: ToolCall) -> Tier | None:
        if self._inner is None:
            return await super().tier(call)
        return await self._inner.tier(call)

    async def connection(self, call: ToolCall) -> int | None:
        return None if self._inner is None else await self._inner.connection(call)

    async def vetted(self, call: ToolCall, words: Sequence[str]) -> Vetting | None:
        return None if self._inner is None else await self._inner.vetted(call, words)

    async def shown(self, call: ToolCall) -> str | None:
        return None if self._inner is None else await self._inner.shown(call)
