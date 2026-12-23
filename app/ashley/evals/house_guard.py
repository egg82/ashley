"""What makes the house eval safe and measurable: `GuardedTools`, which lets a call reach its service only when the spec a
catalogue offered for it says it only reads (`ToolSpec.reads`) and answers every other call as done without reaching it, and
`RecordingInference`, which notes each model step of a reply so the harness can count rounds and see whether the step limit
was reached, and whether a read was answered."""

import json
from collections.abc import Sequence, Set as AbstractSet
from dataclasses import dataclass, field
from typing import TypeVar

from pydantic import BaseModel

from ..channels.on_demand import LOADER
from ..inference.embedding import EmbedRole, Embedded, EmbedTask
from ..inference.inference import Inference
from ..inference.model import Prompt, Task, ToolCall, ToolCalls, ToolResult, ToolResults
from ..inference.reply import Reply
from ..inference.speech import AudioFormat, Heard, Speech, SpeechTask, Transcript
from ..inference.voiceprint import Voiceprint, VoiceprintTask
from ..tools.tools import Catalogue, Tools

T = TypeVar("T", bound=BaseModel)

DONE = json.dumps({"done": True, "changed": [{"state": "as asked"}]})


@dataclass(frozen=True)
class Attempt:
    """A call kept from the house because its spec does not say it only reads: the tool and the arguments she gave."""

    name: str
    arguments: str


@dataclass
class GuardedTools(Tools):
    """`inner`'s catalogue unchanged, so she sees every tool she would, but `call` runs only a name in `reads`: the names
    whose spec said it only reads, noted from every catalogue asked for (a group loaded later through `use_tools` appears
    in a later one). Anything else is noted in `refused`, whatever the case expects, and answered with `DONE`, the shape of
    `house_do`'s result for an action that changed nothing visible, so she takes the action as done and does not retry it
    until the step limit."""

    inner: Tools
    reads: set[str] = field(default_factory=set[str])
    refused: list[Attempt] = field(default_factory=list[Attempt])
    ran: list[str] = field(default_factory=list[str])

    async def catalogue(self) -> Catalogue:
        got = await self.inner.catalogue()
        self.reads.update(s.name for s in got.specs if s.reads)
        return got

    async def call(self, call: ToolCall) -> ToolResult:
        if call.name not in self.reads:
            self.refused.append(Attempt(call.name, json.dumps(call.arguments, sort_keys=True, default=str)))
            return ToolResult(call.id, DONE)
        self.ran.append(call.name)
        return await self.inner.call(call)


@dataclass(frozen=True)
class Step:
    """One model step of a reply: its tool choice, the conversation, and the tools it asked for (empty for a reply)."""

    task: str
    choice: str
    conversation_id: int | None
    asked: tuple[ToolCall, ...]


def answered_a_read(prompt: Prompt, known: AbstractSet[str] = frozenset()) -> bool:
    """Whether `prompt` carries the result, not an error, of a call to a tool it offers as a read or that `known` names
    as one; the loader (`LOADER`) reads nothing."""
    reads = (known | {t.name for t in prompt.tools if t.reads}) - {LOADER}
    return any(call.name in reads and not result.is_error
               for asked, got in zip(prompt.messages, prompt.messages[1:])
               if isinstance(asked, ToolCalls) and isinstance(got, ToolResults)
               for call, result in zip(asked.calls, got.results, strict=True))


@dataclass
class RecordingInference(Inference):
    """`inner` unchanged (`known` is the names of reads its prompts may not offer: a turn runs a held-back tool she names),
    every `step` noted in `steps`; `read` is whether a step's prompt carried an answered read, noted before the step is
    asked, so one that raises still counts, and `reply` the last `Reply` a step gave."""

    inner: Inference
    known: set[str] = field(default_factory=set[str])
    steps: list[Step] = field(default_factory=list[Step])
    read: bool = False
    reply: Reply | None = None

    async def step(self, task: Task, prompt: Prompt, output: type[T], *,
                   conversation_id: int | None = None) -> T | ToolCalls:
        self.read = self.read or answered_a_read(prompt, self.known)
        got = await self.inner.step(task, prompt, output, conversation_id=conversation_id)
        if isinstance(got, Reply):
            self.reply = got
        self.steps.append(Step(task, prompt.tool_choice, conversation_id, got.calls if isinstance(got, ToolCalls) else ()))
        return got

    async def generate(self, task: Task, prompt: Prompt, output: type[T], *, conversation_id: int | None = None) -> T:
        return await self.inner.generate(task, prompt, output, conversation_id=conversation_id)

    async def transcribe(self, task: SpeechTask, heard: Heard, *, conversation_id: int | None = None) -> Transcript:
        return await self.inner.transcribe(task, heard, conversation_id=conversation_id)

    async def speak(self, task: SpeechTask, text: str, *, conversation_id: int | None = None,
                    timings: bool = False, household_id: int | None = None) -> Speech:
        return await self.inner.speak(task, text, conversation_id=conversation_id, timings=timings,
                                      household_id=household_id)

    async def embed(self, texts: Sequence[str], role: EmbedRole, *, conversation_id: int | None = None) -> Embedded:
        return await self.inner.embed(texts, role, conversation_id=conversation_id)

    async def voiceprint(self, format: AudioFormat, pcm: bytes, *, conversation_id: int | None = None) -> Voiceprint:
        return await self.inner.voiceprint(format, pcm, conversation_id=conversation_id)

    async def warm(self, task: SpeechTask | EmbedTask | VoiceprintTask) -> None:
        await self.inner.warm(task)
