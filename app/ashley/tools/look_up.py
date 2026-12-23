"""`look_up`, a sub-agent she calls as one tool: it alone reads search results, through its own `Inference.step` loop
on the `look_up` task with only the search sources' tools, and hands back a short answer in fixed fields. So text
strangers wrote never enters her context, and nothing that reads it has a tool that acts on the house. Its sources are
made afresh for each call (`pages.Pages` among them), so what one look-up searched and read never reaches another.
What crosses back is bounded here, in code: the answer's length and the number and length of its sources and
references. A reference names a search result by its number `n` (`results.Results`, the turn's one count, which `find`
and the printers reads number from too) with its site, never its URL: it is how she puts a page or video on a bench
(`bench_reference`). The other results the answer used (a page it read, or one it names in `used`) are its `pages`, each
a number and a site. Both are records her reply may cite (`Reply.cites`), shown as a web card only if she does; the card
keeps the result's address and title, which never enter her context.

The `tools.call` line carries the outcome, the rounds and calls the loop took, whether it found an answer, and the
duration; never the question, the answer, the sources or a query."""

import json
import logging
import time
from collections.abc import Callable
from urllib.parse import urlsplit
from importlib import resources

from pydantic import BaseModel, ConfigDict, Field

from .. import logs
from ..receipts import Citable, Shown
from ..inference.model import DEFAULT_VARIANT, SystemPrompt, Task, ToolCall, ToolResult, ToolSpec
from . import reader, results
from .look_up_config import LookUpConfig
from .tools import Catalogue, Tools, ToolsUnavailable

log = logging.getLogger("ashley.tools")

NAME = "look_up"
TASK: Task = "look_up"
DESCRIPTION = ("Look something up on the web, find existing 3D models on Printables, or find places near the house. Returns a short answer and where it came "
               "from. Write the question in full, with any date, place or name it depends on: the look-up sees nothing "
               "else of the conversation. To put a page or video on a bench, ask for it in the question: the answer's `references` "
               "name results by number n. Put the numbers of the references and pages your reply rests on in `cites`, and each "
               "is shown beside it. To read a page's text on a bench, ask the look-up to read that page too.")
PARAMETERS = {"type": "object", "properties": {
    "question": {"type": "string"},
    "now": {"type": "string", "description": "The household's local date, weekday and time now, as your prompt gives it."}},
    "required": ["question", "now"]}
SPEC = ToolSpec(NAME, DESCRIPTION, PARAMETERS, reads=True, outside=True)
SOURCE_CHARS = 80
TITLE_CHARS = 200


class Reference(BaseModel):
    """A search result the answer points to as the page or video itself: `result` is its number, `what` a few words on it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    result: int = Field(description="The result number search_web gave.")
    what: str = Field(description="A few words on what the page or video is.")


class LookedUp(BaseModel):
    """The sub-agent's reply. Every field is required and has no default, so the schema a model is sent states each."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    found: bool = Field(description="True when the search results answer the question; false when they do not.")
    answer: str = Field(description="The answer in plain words, a sentence or two, numbers and times as the results "
                                    "give them. When nothing answers it, what was found instead.")
    sources: list[str] = Field(description="The sites (hosts) or place names the answer came from.")
    used: list[int] = Field(description="The numbers of the results the answer came from.")
    references: list[Reference] = Field(description="When the question asks for a page or video to show, the results "
                                                    "that are themselves one specific such page or video (never a "
                                                    "search page); otherwise empty.")


class LookUpTools(Tools):
    def __init__(self, sources: Callable[[], Tools], config: LookUpConfig) -> None:
        """`sources` makes the search sources for one look-up; it is called once for each `catalogue` and `call`."""
        self._sources = sources
        self._config = config
        self._system = {DEFAULT_VARIANT: SystemPrompt(resources.files("ashley.tools").joinpath("look_up.md")
                                                      .read_text(encoding="utf-8").strip())}

    async def catalogue(self) -> Catalogue:
        """One tool, `look_up`. Raises ToolsUnavailable when the search sources' catalogue does."""
        await self._sources().catalogue()
        return Catalogue((SPEC,), None)

    async def call(self, call: ToolCall) -> ToolResult:
        started = time.monotonic()
        loop = _Loop(reader.Took())
        if call.name != NAME:
            return loop.done(call, "unknown_tool", started, ToolResult(call.id, f"no tool named {call.name}", True))
        question = call.arguments.get("question")
        if not isinstance(question, str) or not question.strip():
            return loop.done(call, "error", started, ToolResult(call.id, "look_up needs a question", True))
        sources = self._sources()
        earlier = results.current().read()
        try:
            catalogue = await sources.catalogue()
            got = await reader.read(TASK, self._system, reader.asked(question.strip(), call.arguments.get("now")), sources,
                                    catalogue.specs, reader.Limits(self._config.max_rounds, self._config.result_chars),
                                    LookedUp, loop.took)
        except (ToolsUnavailable, reader.NoAnswer):
            return loop.done(call, "unavailable", started, ToolResult(call.id, "the look-up did not answer", True))
        loop.found = got.found
        read = [n for n in results.current().read() if n not in earlier]
        content, citable = self._bounded(got, read)
        return loop.done(call, "ok", started, ToolResult(call.id, content, citable=citable))

    def _bounded(self, got: LookedUp, read: list[int]) -> tuple[str, tuple[Citable, ...]]:
        """The answer's text with its fields bounded, and as records her reply may cite the references in it and the
        other results it used (those in `read`, then those it names), at most `max_sources` of the two together."""
        sources = [s[:SOURCE_CHARS] for s in got.sources[:self._config.max_sources]]
        body: dict[str, object] = {"found": got.found, "answer": got.answer[:self._config.answer_chars],
                                   "sources": sources}
        references = self._named([(r.result, r.what) for r in got.references], self._config.max_sources)
        named = {c.number for _, c in references}
        others = dict.fromkeys(n for n in (*read, *got.used) if n not in named)
        pages = self._named([(n, None) for n in others], self._config.max_sources - len(references))
        if references:
            body["references"] = [entry for entry, _ in references]
        if pages:
            body["pages"] = [entry for entry, _ in pages]
        return json.dumps(body, ensure_ascii=False), tuple(c for _, c in (*references, *pages))

    def _named(self, wanted: list[tuple[int, str | None]], most: int) -> list[tuple[dict[str, object], Citable]]:
        """The first `most` of `wanted` whose number names a result of this turn, each with its site (and the words
        given on it) and as the record she may cite; the others are dropped."""
        store = results.current()
        found: list[tuple[dict[str, object], Citable]] = []
        for number, what in wanted:
            url = store.url(number)
            if url is not None and len(found) < most:
                entry: dict[str, object] = {"n": number} if what is None else {"n": number, "what": what[:SOURCE_CHARS]}
                entry["site"] = urlsplit(url).hostname or ""
                found.append((entry, Citable(number, _card(url, store.title(number)))))
        return found


def _card(url: str, title: str) -> Shown | None:
    """The web card of a result; None for an address that is no web page or holds a character that does not print
    (a NUL or a lone surrogate cannot be stored). The title loses such characters, direction overrides among them."""
    if urlsplit(url).scheme not in ("http", "https") or not url.isprintable():
        return None
    plain = " ".join("".join(c if c.isprintable() else " " for c in title).split())
    return Shown("web", url, plain[:TITLE_CHARS] or None)


class _Loop:
    """What one call's loop took, for its log line."""

    def __init__(self, took: reader.Took) -> None:
        self.took = took
        self.found = False

    def done(self, call: ToolCall, outcome: str, started: float, result: ToolResult) -> ToolResult:
        logs.info(log, "tools.call", tool=call.name, outcome=outcome, rounds=self.took.rounds, calls=self.took.calls,
                  found=self.found, duration_ms=int((time.monotonic() - started) * 1000))
        return result
