"""`Reply.choices`: the answers her reply offers to its own question. Every wire is sent it as a required list of
strings; her text turn keeps them, within `choices.json`'s bounds and with blank or repeated labels left out; a spoken
turn keeps none (she says them instead), nor does a turn that does not go out; `respond.done` counts them, never their
words."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from ashley import logs
from ashley.channels import unprompted
from ashley.channels.respond import respond
from ashley.inference import anthropic_wire, openai_wire
from ashley.inference.reply import Reply
from contract.conversations_support import events
from respond_support import ALANA, Fakes, inbound, wired as wired

BOUNDS = Path(__file__).parent.parent / "ashley" / "channels" / "choices.json"
TUE, THU = "Tue 4:30", "Thu 9:00"
ASKS = "Tue 4:30 or Thu 9:00?"
XFAIL = pytest.mark.xfail(strict=True, reason="Reply.choices is not built yet (#403)")


def offered(*labels: str) -> Reply:
    return Reply.model_validate({"spoken": ASKS, "text": ASKS, "choices": list(labels)})


def kept(wired: Fakes) -> tuple[str, ...]:
    [turn] = [t for t in wired.conversations.added if t.author == "ashley"]
    return getattr(turn, "choices")


def web() -> Any:
    return replace(inbound("book the dentist", thread=f"person:{ALANA.id}:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner")


@XFAIL
@pytest.mark.parametrize("build", (anthropic_wire.reply_schema, openai_wire.reply_schema),
                         ids=("anthropic", "openai-compatible"))
def test_the_field_is_a_required_list_of_strings_on_every_wire(build: Callable[[type[Reply]], object]) -> None:
    schema: Any = json.loads(json.dumps(build(Reply)))
    field = schema["properties"]["choices"]
    assert field["type"] == "array" and field["items"]["type"] == "string"
    assert "choices" in schema["required"] and "default" not in field


@XFAIL
def test_a_reply_offers_no_choices_unless_it_sets_them() -> None:
    assert getattr(Reply(spoken="x", text="x"), "choices") == ()


@XFAIL
def test_her_text_turn_keeps_the_choices_she_offered_in_order(wired: Fakes) -> None:
    wired.inference.script = [offered(TUE, THU)]
    asyncio.run(respond(web()))
    assert kept(wired) == (TUE, THU)


@XFAIL
def test_a_spoken_turn_keeps_none_and_says_her_words(wired: Fakes) -> None:
    wired.inference.script = [offered(TUE, THU)]
    out = asyncio.run(respond(inbound("book the dentist", medium="spoken")))
    assert out.body == ASKS and kept(wired) == ()


@XFAIL
def test_blank_repeated_overlong_and_extra_labels_are_left_out(wired: Fakes) -> None:
    bounds = json.loads(BOUNDS.read_text())
    most, chars = bounds["most"], bounds["label_chars"]
    labels = [TUE, "  ", TUE, "x" * (chars + 1), *(f"option {n}" for n in range(most + 2))]
    wired.inference.script = [offered(*labels)]
    asyncio.run(respond(web()))
    assert kept(wired) == (TUE, *(f"option {n}" for n in range(most - 1)))


@XFAIL
def test_a_reply_that_does_not_go_out_offers_nothing() -> None:
    overheard = replace(inbound("book the dentist"), overhears=True)
    quiet = offered(TUE, THU).model_copy(update={"says": "none"})
    assert getattr(unprompted.as_said(quiet, overheard), "choices") == ()


@XFAIL
def test_the_turn_log_counts_the_choices_and_never_their_words(wired: Fakes, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    wired.inference.script = [offered(TUE, THU)]
    asyncio.run(respond(web()))
    out = capsys.readouterr().out
    [done] = events(out, "respond.done")
    assert done["choices"] == 2
    assert TUE not in out and THU not in out
