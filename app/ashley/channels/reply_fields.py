"""Which `Reply` a turn asks the model for: the fields its medium and its escalation can use (`decisions.md`, "A turn
asks for the reply fields it can use"). The turn's every step asks for it (`tool_loop`), and so does the wake's
warm-up of the turn's first step (`first_step.warm`), so both send one schema."""

from collections.abc import Awaitable, Callable

from .. import services
from ..inference.inference import Inference
from ..inference.model import Prompt, Task, ToolCalls
from ..inference.reply import Reply, Unoffered, offering, plain
from .model import Medium

Asking = Callable[[Task, Prompt, int | None], Awaitable[Reply | ToolCalls]]
"""One model step of a turn: its task, prompt and conversation."""


def for_turn(medium: Medium, escalates: bool) -> type[Reply]:
    """The reply a turn in `medium`, escalating or not (`channels.escalation`), asks for: a spoken turn leaves out
    `choices` (a voice says them, `channels.choices`), `aloud` (offered only on a text turn, `channels.aloud.offered`)
    and `unmeasured` (only a page shows it, `channels.unmeasured`); a turn that does not escalate leaves out `escalate`."""
    left_out: set[Unoffered] = {"choices", "aloud", "unmeasured"} if medium == "spoken" else set()
    return offering(frozenset(left_out if escalates else {*left_out, "escalate"}))


def asking(medium: Medium, escalates: bool) -> Asking:
    """`Inference.step` asking for `for_turn`'s reply, which it hands on as `Reply` itself (`reply.plain`)."""
    output = for_turn(medium, escalates)

    async def step(kind: Task, prompt: Prompt, conversation_id: int | None) -> Reply | ToolCalls:
        got = await services.get(Inference).step(kind, prompt, output, conversation_id=conversation_id)
        return got if isinstance(got, ToolCalls) else plain(got)
    return step
