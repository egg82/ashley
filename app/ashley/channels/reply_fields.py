"""Which `Reply` a turn asks the model for, by its medium and its escalation. The turn's every step asks for it
(`tool_loop`), and so does the wake's warm-up of the turn's first step (`first_step.warm`), so both send one schema."""

from collections.abc import Awaitable, Callable

from .. import services
from ..inference.inference import Inference
from ..inference.model import Prompt, Task, ToolCalls
from ..inference.reply import Reply
from .model import Medium

Asking = Callable[[Task, Prompt, int | None], Awaitable[Reply | ToolCalls]]
"""One model step of a turn: its task, prompt and conversation."""


def for_turn(medium: Medium, escalates: bool) -> type[Reply]:
    """The reply a turn in `medium`, escalating or not (`channels.escalation`), asks for."""
    return Reply


def asking(medium: Medium, escalates: bool) -> Asking:
    """`Inference.step` asking for `for_turn`'s reply."""
    output = for_turn(medium, escalates)

    async def step(kind: Task, prompt: Prompt, conversation_id: int | None) -> Reply | ToolCalls:
        return await services.get(Inference).step(kind, prompt, output, conversation_id=conversation_id)
    return step
