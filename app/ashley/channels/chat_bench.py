"""The bench tools of a chat with no bench yet (`Inbound.chat_id`): the bench's own tools offered as on any bench, and
the bench made the first time she adds a piece (`bench_add`), unlisted and titled as the chat is, and set as the chat's
in one transaction (`Workshop.open_for_chat`). A chat given a bench meanwhile, on this pod or another, gets that one
and nothing is made. Every call after that is the bench's tools'. A turn resumed elsewhere starts on the bench its
checkpoint names (`Checkpoint.chat_bench`).

A chat filed into a project while her turn works its own bench takes the turn with it (`Filed`, kept by
`channels.landing`): from the first call the closed bench refuses, the turn's bench tools are the project's."""

import time
from collections.abc import Callable, Iterable, Mapping, Sequence

from .. import services
from ..chats.chats import ChatError, ChatNotFound, Chats
from ..inference.model import Tier, ToolCall, ToolCalls, ToolResult
from ..senses.held_bench import UNKNOWN, OnBench
from ..tools import bench_results
from ..tools.action_judge import Vetting
from ..tools.arrival import Arrival
from ..tools.bench_specs import INSTRUCTIONS, specs
from ..tools.bench_tools import RULES
from ..tools.composite import CompositeTools
from ..tools.tools import Catalogue, Tools
from ..workshop import facts
from ..workshop.model import Bench, Owner
from ..workshop.workshop import Workshop, WorkshopError

ADDS = "bench_add"
READS = "bench_read"
REREAD = ("this chat was filed into a project while you worked, and its pieces were copied there under new ids. This call "
          "was not made there. Read the bench again with bench_read, see what is already on it, then go on with the ids it "
          "gives")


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


def stands_alone(call: ToolCall) -> bool:
    """Whether `call` adds a piece that names no other: no `links`, and no facts row citing a piece. Such a call means the
    same on any bench. A bench refuses it `closed` before anything is written, so it may be made again on another."""
    body = call.arguments.get("body")
    return (call.name == ADDS and not call.arguments.get("links")
            and not (isinstance(body, str) and facts.pieces_cited(body)))


class Filed:
    """The project `bench` a turn's chat was filed into while the turn ran, whose bench tools are `names`. A piece's id and
    a change's seq are per bench, so until the step after she has read the project the ones she holds may be the closed
    bench's: only reading it, and a piece that names no other, reach it before then."""

    def __init__(self, bench: int, names: frozenset[str]) -> None:
        self.bench = bench
        self._names = names
        self._read = False
        self._known = False

    def holds_back(self, call: ToolCall) -> bool:
        return not self._known and call.name in self._names and call.name != READS and not stands_alone(call)

    def ran(self, call: ToolCall, got: ToolResult) -> None:
        self._read = self._read or (call.name == READS and not got.is_error)

    def stepping(self) -> bool:
        """A model step begins: what the project's read gave is in front of her, for the calls it asks for. Whether she
        has read it."""
        self._known = self._read
        return self._known

    def refused(self, call: ToolCall, started: float) -> ToolResult:
        return bench_results.failed(call, started, "filed", REREAD, bench=self.bench)


async def filed_into(owner: Owner, chat_id: int, closed: int) -> int | None:
    """The bench the chat is on now that its bench `closed` refused a call; None when it is still that one (a person
    closed it) or the chat cannot be read."""
    try:
        now = (await services.get(Chats).get(owner.household_id, owner.person_id, chat_id)).bench_id
    except ChatError:
        return None
    return None if now == closed else now


async def added_on(owner: Owner, chat_id: int, asked: Iterable[ToolCalls]) -> Bench | None:
    """The bench now of a chat whose turn asked for an add in `asked` and whose checkpoint names no bench: one stored
    before `Checkpoint.chat_bench`, or whose first add was cut off. Unlisted, it is the chat's own, which the turn's ids
    are of; listed, the chat may have been filed since. None when no add was asked for, or the chat has no bench or is
    gone. Raises ChatError, WorkshopError when that cannot be read."""
    if not any(c.name == ADDS for a in asked for c in a.calls):
        return None
    try:
        bench = (await services.get(Chats).get(owner.household_id, owner.person_id, chat_id)).bench_id
    except ChatNotFound:
        return None
    return None if bench is None else (await services.get(Workshop).read(owner, bench)).bench


class ChatBenchTools(Tools):
    def __init__(self, owner: Owner, chat_id: int, build: Callable[[int], Mapping[str, Tools]],
                 arrival: Arrival) -> None:
        """Works `arrival.chat_bench` when the turn already knows it, and sets it when her first add makes or finds it."""
        self._owner = owner
        self._chat = chat_id
        self._build = build   # the tools of a bench, by its id (`turn_tools`)
        self._arrival = arrival
        known = arrival.chat_bench
        self._inner: Tools | None = None if known is None else CompositeTools(build(known))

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
            self._arrival.chat_bench = bench
        return await self._inner.call(call)


    async def tier(self, call: ToolCall) -> Tier | None:
        if self._inner is None:
            return await super().tier(call)
        return await self._inner.tier(call)

    async def connection(self, call: ToolCall) -> int | None:
        return None if self._inner is None else await self._inner.connection(call)

    async def vetted(self, call: ToolCall, words: Sequence[str]) -> Vetting | None:
        return None if self._inner is None else await self._inner.vetted(call, words)

    async def bench(self, call: ToolCall) -> OnBench | None:
        """Before the chat has a bench, the chat's for an add that links to no piece; any other names a piece of a bench
        there is not, so its bench is unknown."""
        if self._inner is not None:
            return await self._inner.bench(call)
        return OnBench(chat=self._chat) if call.name == ADDS and not call.arguments.get("links") else UNKNOWN

    async def shown(self, call: ToolCall) -> str | None:
        return None if self._inner is None else await self._inner.shown(call)
