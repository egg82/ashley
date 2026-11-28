"""`decline`: the person's no to what was held, by voice or typed. Offered where `carry_out` is; it consumes the proposal
and runs nothing, so a later yes finds nothing to carry out."""

from dataclasses import replace

from outside_ask_support import STANDING, TURN, Fake, asked, build, run
from ashley.senses.proposal_payloads import OUTSIDE
from ashley.tools.outside import CARRY_OUT, DECLINE, Outside


async def holding() -> tuple[Fake, Outside]:
    """A tainted turn that holds a call, and the next turn of the person's."""
    outside, inner, _ = build(tainted="look")
    await outside.call(asked("lamp", "a", room="porch"))
    return inner, Outside(inner, STANDING, (40, TURN + 1))


async def names(outside: Outside) -> list[str]:
    return [s.name for s in (await outside.catalogue()).specs]


def test_it_is_offered_where_carry_out_is_and_nowhere_else() -> None:
    async def go() -> None:
        inner, later = await holding()
        offered = await names(later)
        assert CARRY_OUT in offered and DECLINE in offered
        assert DECLINE not in await names(Outside(inner, STANDING, (40, TURN)))
        assert DECLINE not in await names(Outside(inner, replace(STANDING, private=False), (40, TURN + 1)))
        assert DECLINE not in await names(Outside(inner, STANDING, (40, TURN + 1), tainted="look"))
        empty, _, _ = build()
        assert DECLINE not in await names(empty)

    run(go())


def test_it_consumes_the_proposal_and_runs_nothing() -> None:
    async def go() -> None:
        outside, inner, memory = build(tainted="look")
        await outside.call(asked("lamp", "a", room="porch"))
        later = Outside(inner, STANDING, (40, TURN + 1))
        got = await later.call(asked(DECLINE, "d"))
        assert not got.is_error and "porch" not in got.content
        assert inner.ran == []
        assert await memory.pending(STANDING.speaker_id, 40, OUTSIDE) is None
        assert (await later.call(asked(CARRY_OUT, "y"))).is_error and inner.ran == []
        assert DECLINE not in await names(later)

    run(go())


def test_it_is_refused_in_a_tainted_turn_and_keeps_the_proposal() -> None:
    async def go() -> None:
        inner, later = await holding()
        await later.call(asked("look", "r"))
        got = await later.call(asked(DECLINE, "d"))
        assert got.is_error
        assert DECLINE in await names(Outside(inner, STANDING, (40, TURN + 2)))

    run(go())


def test_with_nothing_held_it_reaches_nothing() -> None:
    async def go() -> None:
        outside, inner, _ = build()
        assert (await outside.call(asked(DECLINE))).is_error and inner.ran == []

    run(go())
