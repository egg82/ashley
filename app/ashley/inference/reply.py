"""Her reply to a person, one field per medium. Pydantic is the one source: the type, its validator and the JSON
Schema every provider is sent."""

from collections.abc import Callable
from functools import cache
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from ..text import Cleaned

Says = Literal["reply", "offer", "none"]
"""Whether her reply is said (`reply`), is one short question offering to do something she overheard (`offer`), or is
not said at all (`none`). Code honours `offer` and `none` only where the turn offers them
(`ashley.channels.unprompted.says`)."""

Unoffered = Literal["choices", "aloud", "escalate", "unmeasured"]
"""A `Reply` field a turn may leave out of what it asks for, when nothing on that turn could honour it
(`ashley.channels.reply_fields`)."""

Ask = Literal["none", "time", "date"]
"""The fixed ask a person made, one code could answer without the model: the current `time` or `date`, else `none`.
Only counted today (`respond.done`, `voice.run`); nothing answers on it."""


def _all_required(schema: dict[str, Any]) -> None:
    """The schema a model is sent names every field required and carries no defaults, so it states each one; defaults
    are for callers. A default left in reaches the model as text in the field's description, and leans its answer."""
    schema["required"] = list(schema["properties"])
    for field in schema["properties"].values():
        field.pop("default", None)


class MemoryAct(BaseModel):
    """What she asks of her memory in one reply: `keep` what was just said, `correct` facts she holds, or `forget`
    them. `facts` are the ids from `What you remember` that a `correct` or `forget` is about; empty for `keep`."""

    model_config = ConfigDict(extra="forbid", frozen=True, json_schema_extra=_all_required)

    action: Literal["keep", "correct", "forget"] = Field(
        description="keep: remember or note something just said. correct: change a fact you hold. forget: erase a "
                    "fact you hold.")
    facts: tuple[int, ...] = Field(
        description="For correct and forget, the ids from `What you remember` of the facts it is about. Empty for "
                    "keep.")


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, json_schema_extra=_all_required)

    answers: bool = Field(
        default=True, description="True when this reply is the answer itself. False when it would only say you are about "
                                  "to do something (look up, build, run, change) instead of having done it: you are "
                                  "then asked again and must do it.")
    # Never delivered or stored: it gives an offer somewhere to go that is not `spoken` or `text`.
    offer: Cleaned | None = Field(
        default=None, description="Anything you would add once the answer is done: an offer of more help or detail, "
                                  "the rest of something, or an invitation to ask more. Null when there is none. "
                                  "`spoken` and `text` end where the answer ends and never carry it.")
    spoken: Cleaned = Field(description="What she says aloud: plain sentences for a voice, no markup, lists or links. "
                                        "It ends where the answer ends; an offer of more goes in `offer`.")
    text: Cleaned = Field(description="What she writes in a chat: may use short Markdown and links. It ends where the "
                                      "answer ends; an offer of more goes in `offer`.")
    choices: tuple[Cleaned, ...] = Field(
        default=(), description="When your reply asks a question with a few clear answers, each answer in a few words, "
                                "for the person to tap; still ask it in words. Otherwise empty.")
    to_phone: bool = Field(
        default=False, description="True to send `text` to the speaker's phone, only when `# Now` says you can: for "
                                   "what doesn't work aloud, such as a link, a list or something long to keep, "
                                   "or on a turn you were woken for, what the person should have on their phone. "
                                   "Otherwise false.")
    aloud: bool = Field(
        default=False, description="True to have `spoken` played in your voice on the page the person spoke to you "
                                   "from, only when `# Now` says you can: when they are talking with you rather than "
                                   "reading, and the answer works heard. `text` is shown either way. Otherwise "
                                   "false.")
    memory: MemoryAct | None = Field(
        default=None, description="Set only when the person asks you to act on what you remember: to remember, note "
                                  "or keep something, to correct something you hold, or to forget or remove it. "
                                  "Also when they say it is worth keeping. It is then done at once, with what was "
                                  "said before it. Null when they only tell you something or ask for something else; "
                                  "what is said to you is kept anyway once the conversation goes quiet.")
    used_facts: tuple[int, ...] = Field(
        default=(), description="The ids of the remembered facts this reply relies on, from `What you remember`; "
                                "empty when it relies on none.")
    cites: tuple[int, ...] = Field(
        default=(), description="The numbers n of the records your tool calls returned in this turn that this reply "
                                "is about or rests on, each of which is then shown beside it; empty when it rests "
                                "on none.")
    escalate: Cleaned | None = Field(
        default=None, description="Set only when this needs a stronger, slower mind than yours and you cannot answer "
                                  "it well yourself with your tools: a short line to the person in your own voice "
                                  "saying you will think it through and come back to them. It is said to them at "
                                  "once and the same question is then worked on by someone stronger; nothing else "
                                  "in this reply is used. Null for everything you can answer yourself, which is "
                                  "nearly everything.")
    owed: str | None = Field(
        default=None, description="Set only when you could not do what was just asked because a tool source is out of "
                                  "reach, and doing it later is still what they want, such as adding to a list or "
                                  "setting a reminder: the key of that source, `house` for the home and what is kept "
                                  "in it, `search` for looking things up. It is then done once the source answers and "
                                  "you tell them next time. Null for anything else: an ask the unreachable source "
                                  "does not bear on, one that only makes sense right now, a plain statement, "
                                  "a source whose tools you have not been offered yet (name its group in "
                                  "`use_tools` and do it), or when every source answered.")
    ask: Ask = Field(
        default="none", description="time or date only when what the person asked is just the current time or the "
                                    "current date, however they word it. none for everything else.")
    says: Says = Field(
        default="reply", description="none only on a turn you were woken for (a wake from the house, or the person "
                                     "pausing on a bench; the message says which) when nothing in it is worth saying "
                                     "to them now, or when `# Now` says you may stay silent; then nothing you write is "
                                     "sent. offer only when `# Now` says you may offer: `spoken` and `text` are then one "
                                     "short question asking whether they want you to do it. reply on every other turn.")
    # Last in the schema: its description was measured there.
    unmeasured: tuple[Cleaned, ...] = Field(
        default=(), description="Each figure your reply gives (a size, distance, weight, duration, temperature or "
                                "amount) that no tool result in this turn and nobody in the conversation gave you, and "
                                "that is not arithmetic on ones they gave: a usual value, a rule of thumb, or one you "
                                "suggest or estimate yourself. As you write it, with its unit. Empty when there is "
                                "none.")


def _leaving_out(fields: frozenset[Unoffered]) -> Callable[[dict[str, Any]], None]:
    def schema(edited: dict[str, Any]) -> None:
        for name in fields:
            del edited["properties"][name]
        _all_required(edited)
    return schema


@cache
def offering(left_out: frozenset[Unoffered]) -> type[Reply]:
    """`Reply` as a turn that cannot use `left_out` asks for it: the schema a model is sent lacks those fields, and a
    reply read back that sets one anyway takes its default, so the field cannot be set on that turn. `Reply` itself
    when nothing is left out, so a turn offered every field sends the schema it always did. What it reads is handed on
    as `plain`."""
    if not left_out:
        return Reply

    class Offered(Reply):
        model_config = ConfigDict(title="Reply", json_schema_extra=_leaving_out(left_out))

        @field_validator(*left_out, mode="before")
        @classmethod
        def _unoffered(cls, value: object, info: ValidationInfo) -> object:
            return Reply.model_fields[info.field_name or ""].default

    return Offered


def plain(reply: Reply) -> Reply:
    """`reply` as `Reply` itself, not `offering`'s subclass, so it compares, checkpoints and logs as any other reply."""
    if type(reply) is Reply:
        return reply
    return Reply.model_construct(reply.model_fields_set, **{name: getattr(reply, name) for name in Reply.model_fields})
