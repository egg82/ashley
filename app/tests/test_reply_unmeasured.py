"""`Reply.unmeasured`: the figures her reply says nothing measured. Every wire is sent it last, as a required list of
strings; her text turn keeps them as she wrote them, within `unmeasured.json`'s bounds and with blank or repeated ones
left out; a spoken turn keeps none, nor does a turn that does not go out; `respond.done` counts them, never the
figures; her turn reads them back on a page and the person's carries none."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from ashley import logs
from ashley.api.models import ChatConversation
from ashley.channels import unmeasured, unprompted
from ashley.channels.respond import respond
from ashley.inference import anthropic_wire, openai_responses_wire, openai_wire
from ashley.inference.reply import Reply
from contract.conversations_support import events
from fastapi.testclient import TestClient
from respond_support import ALANA, Fakes, inbound, wired as wired
from test_chat_routes import client as client, outbox as outbox

BOUNDS = Path(__file__).parent.parent / "ashley" / "channels" / "unmeasured.json"
FAR, WARM = "500 to 650 feet", "240 °C"
SAYS = "500 to 650 feet usually stops it, and PETG likes 240 °C."


def stating(*figures: str) -> Reply:
    return Reply.model_validate({"spoken": SAYS, "text": SAYS, "unmeasured": list(figures)})


def kept(wired: Fakes) -> tuple[str, ...]:
    [turn] = [t for t in wired.conversations.added if t.author == "ashley"]
    return turn.unmeasured


def web() -> Any:
    return replace(inbound("how big", thread=f"person:{ALANA.id}:web", speaker_id=ALANA.id, kind="chat"),
                   audience="owner")


@pytest.mark.parametrize("build", (anthropic_wire.reply_schema, openai_wire.reply_schema,
                                   openai_responses_wire.reply_schema),
                         ids=("anthropic", "openai-compatible", "responses"))
def test_the_field_is_the_last_a_required_list_of_strings_on_every_wire(
        build: Callable[[type[Reply]], object]) -> None:
    schema: Any = json.loads(json.dumps(build(Reply)))
    assert list(schema["properties"])[-1] == "unmeasured" and "unmeasured" in schema["required"]
    field = schema["properties"]["unmeasured"]
    assert field["type"] == "array" and field["items"]["type"] == "string" and "default" not in field


def test_a_reply_lists_no_figure_unless_it_sets_one() -> None:
    assert Reply(spoken="x", text="x").unmeasured == ()


def test_her_text_turn_keeps_the_figures_as_she_wrote_them_in_order(wired: Fakes) -> None:
    wired.inference.script = [stating(FAR, WARM)]
    asyncio.run(respond(web()))
    assert kept(wired) == (FAR, WARM)


def test_a_spoken_turn_keeps_none(wired: Fakes) -> None:
    wired.inference.script = [stating(FAR)]
    asyncio.run(respond(inbound("how big", medium="spoken")))
    assert kept(wired) == ()
    assert unmeasured.kept(stating(FAR), inbound("how big", medium="spoken")) == ()


def test_blank_repeated_overlong_and_extra_figures_are_left_out(wired: Fakes) -> None:
    bounds = json.loads(BOUNDS.read_text())
    most, chars = bounds["most"], bounds["figure_chars"]
    wired.inference.script = [stating(FAR, "  ", FAR, "9" * (chars + 1), *(f"{n} m" for n in range(most + 2)))]
    asyncio.run(respond(web()))
    assert kept(wired) == (FAR, *(f"{n} m" for n in range(most - 1)))


def test_a_reply_that_does_not_go_out_lists_nothing() -> None:
    overheard = replace(inbound("how big"), overhears=True)
    quiet = stating(FAR).model_copy(update={"says": "none"})
    assert unprompted.as_said(quiet, overheard).unmeasured == ()


def test_the_turn_log_counts_the_figures_and_never_says_them(wired: Fakes, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    wired.inference.script = [stating(FAR, WARM)]
    asyncio.run(respond(web()))
    out = capsys.readouterr().out
    [done] = events(out, "respond.done")
    assert done["unmeasured"] == "2"
    assert FAR not in out and WARM not in out


def test_her_turn_reads_back_with_the_figures_and_the_persons_with_none(client: TestClient, wired: Fakes) -> None:
    wired.inference.script = [stating(FAR, WARM)]
    assert client.post("/api/chat/messages", json={"text": "how big"}).status_code == 200
    read = client.get("/api/chat/conversation")
    assert read.status_code == 200
    asked, hers = ChatConversation.model_validate(read.json()).turns
    assert (asked.author, asked.unmeasured_figures) == ("person", [])
    assert (hers.author, hers.unmeasured_figures) == ("ashley", [FAR, WARM])
