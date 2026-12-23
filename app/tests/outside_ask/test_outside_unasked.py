"""A held call's proposal is unasked only where code knows it (`Standing.nobody_asked`): her own `unasked` argument moves
nothing, since outside words may have written it, and is not kept or shown with the call."""

from dataclasses import replace

import pytest

from ashley.senses.proposal_payloads import OUTSIDE, HeldCalls
from outside_ask_support import SPEAKER, STANDING, Fake, asked, build, run, spec


@pytest.mark.parametrize("nobody_asked", [True, None])
def test_a_held_call_takes_codes_answer_and_drops_her_argument(nobody_asked: bool | None) -> None:
    async def go() -> None:
        standing = replace(STANDING, nobody_asked=nobody_asked)
        outside, _, memory = build(Fake((spec("house_change"),)), standing, tainted="watch")
        await outside.call(asked("house_change", op="delete", unasked=True))
        stored = memory.rows[(SPEAKER, OUTSIDE.name, None)]
        assert stored.unasked is nobody_asked and isinstance(stored.payload, HeldCalls)
        [held] = stored.payload.calls
        assert held.arguments == {"op": "delete"} and "unasked" not in held.summary

    run(go())
