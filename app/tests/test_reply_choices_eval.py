"""The choices eval: each case is asked of `Inference` as her real persona would be, and passes when her reply offers
two to `choices.MOST` answers where the case wants choices, and none where it does not."""

import asyncio
from collections.abc import Callable, Generator

import pytest
from ashley import services
from ashley.channels.choices import MOST
from ashley.evals import reply_choices
from ashley.inference.inference import Inference
from ashley.inference.reply import Reply
from respond_support import FakeInference

Case = dict[str, object]


@pytest.fixture
def inference() -> Generator[FakeInference]:
    made = FakeInference()
    services.register(Inference, made)
    yield made
    services.unregister(Inference)


def failed(inference: FakeInference, answer: Callable[[Case], tuple[str, ...]]) -> set[str]:
    cases = reply_choices.load()
    inference.script = [Reply(spoken="s", text="t", choices=answer(c)) for c in cases]
    return {r.case_id for r in asyncio.run(reply_choices.run(1, None)) if r.passed != r.runs}


def wanting() -> set[str]:
    return {str(c["id"]) for c in reply_choices.load() if c["choices"]}


def test_the_cases_cover_both_ways() -> None:
    assert len(wanting()) >= 3 and len(reply_choices.load()) - len(wanting()) >= 3


def test_a_model_that_answers_every_case_as_wanted_fails_none(inference: FakeInference) -> None:
    assert failed(inference, lambda c: ("a", "b") if c["choices"] else ()) == set()


def test_a_model_that_never_offers_fails_exactly_the_cases_that_want_choices(inference: FakeInference) -> None:
    assert failed(inference, lambda c: ()) == wanting()


def test_one_choice_or_more_than_the_page_keeps_passes_no_case(inference: FakeInference) -> None:
    assert failed(inference, lambda c: ("a",)) == {str(c["id"]) for c in reply_choices.load()}
    too_many = tuple(str(n) for n in range(MOST + 1))
    assert failed(inference, lambda c: too_many) == {str(c["id"]) for c in reply_choices.load()}


def test_an_unknown_case_is_refused() -> None:
    with pytest.raises(ValueError):
        asyncio.run(reply_choices.run(1, "nope"))
