"""A turn asks for the reply fields its medium and escalation can use (`ashley.channels.reply_fields`): a spoken turn
is not offered `choices` or `aloud`, a turn that does not escalate is not offered `escalate`, on every wire; a reply
that sets a field its turn was not offered reads as that field's default."""

import asyncio
from collections.abc import Callable, Generator, Mapping

import pytest
from ashley import services
from ashley.channels.escalation import Escalation
from ashley.channels.limits import Limits
from ashley.channels.model import Medium
from ashley.channels.tool_loop import Answer, answer
from ashley.inference import anthropic_wire, openai_responses_wire, openai_wire
from ashley.inference.inference import Inference
from ashley.inference.model import Message, SystemPrompt
from ashley.inference.reply import Reply
from ashley.tools.tools import Tools
from pydantic import BaseModel
from respond_support import FakeInference, FakeTools

LIMITS = Limits(max_tool_rounds=3, max_tool_result_chars=1000, recent_turns=1, relevant_turns=0, hold_after_s=6,
                deadline_s=40)
ESCALATION = Escalation(LIMITS)
EVERY = frozenset(Reply.model_fields)
WIRES: Mapping[str, Callable[[type[BaseModel]], dict[str, object]]] = {
    "anthropic": anthropic_wire.reply_schema, "chat": openai_wire.reply_schema,
    "responses": openai_responses_wire.reply_schema}
NOT_YET = pytest.mark.xfail(strict=True, reason="every turn is offered every Reply field")


@pytest.fixture
def inference() -> Generator[FakeInference]:
    fake = FakeInference(script=[Reply(spoken="Done.", text="Done.")])
    services.register(Inference, fake)
    services.register(Tools, FakeTools(()))
    yield fake
    services.unregister(Tools)
    services.unregister(Inference)


def asked(inference: FakeInference, medium: Medium, escalation: Escalation | None) -> type[BaseModel]:
    got = asyncio.run(answer("command", {"default": SystemPrompt("you are her")}, (Message("person", "hi"),), (),
                             LIMITS, medium=medium, escalation=escalation))
    assert isinstance(got, Answer)
    [output] = inference.outputs
    return output


@pytest.mark.parametrize(("medium", "escalation", "left_out"), [
    pytest.param("spoken", None, {"choices", "aloud", "escalate"}, marks=NOT_YET),
    pytest.param("spoken", ESCALATION, {"choices", "aloud"}, marks=NOT_YET),
    pytest.param("text", None, {"escalate"}, marks=NOT_YET),
    pytest.param("text", ESCALATION, set[str]()),
])
def test_each_wire_offers_the_fields_the_turn_can_use(inference: FakeInference, medium: Medium,
                                                      escalation: Escalation | None, left_out: set[str]) -> None:
    output = asked(inference, medium, escalation)
    for wire, schema_of in WIRES.items():
        schema = schema_of(output)
        properties = schema["properties"]
        required = schema["required"]
        assert isinstance(properties, dict) and isinstance(required, list), wire
        assert set(properties) == EVERY - left_out == set(required), wire
        assert schema["additionalProperties"] is False, wire


@NOT_YET
def test_a_field_the_turn_was_not_offered_reads_as_its_default(inference: FakeInference) -> None:
    output = asked(inference, "spoken", None)
    got = output.model_validate_json(
        '{"spoken": "Yes.", "text": "Yes.", "choices": ["yes", "no"], "aloud": true, "escalate": "Hold on."}')
    assert isinstance(got, Reply)
    assert (got.choices, got.aloud, got.escalate, got.spoken) == ((), False, None, "Yes.")


def test_a_field_the_turn_was_offered_is_read_back(inference: FakeInference) -> None:
    output = asked(inference, "text", ESCALATION)
    got = output.model_validate_json(
        '{"spoken": "Yes.", "text": "Yes.", "choices": ["yes", "no"], "aloud": true, "escalate": "Hold on."}')
    assert isinstance(got, Reply)
    assert (got.choices, got.aloud, got.escalate) == (("yes", "no"), True, "Hold on.")
