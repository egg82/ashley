"""On a shared device, a voice match that names the proposer may say yes or no to what was held for them: `carry_out` and
`decline` are offered when `heard` is that person, and never when it is None or someone else. What she reads back there
names nothing private: each call by its label and how it went, never its summary or what it returned."""

from outside_ask_support import SPEAKER, TURN, Fake, asked, build, run
from ashley.channels import standing
from ashley.channels.model import Inbound
from ashley.inference.model import ToolResult
from ashley.channels.model import Taint
from ashley.tools.outside import CARRY_OUT, DECLINE, Outside


async def held_for_speaker() -> Fake:
    outside, inner, _ = build(tainted="look")
    await outside.call(asked("lamp", "a", room="porch"))
    return inner


def heard(inner: Fake, who: int | None, tainted: str | None = None) -> Outside:
    """The next turn, on a satellite whose channel names no one (no standing), with `who` heard."""
    return Outside(inner, None, (40, TURN + 1), tainted=tainted, heard=who)


async def names(outside: Outside) -> list[str]:
    return [s.name for s in (await outside.catalogue()).specs]


def test_both_are_offered_when_the_voice_is_the_proposer_and_not_otherwise() -> None:
    async def go() -> None:
        inner = await held_for_speaker()
        offered = await names(heard(inner, SPEAKER))
        assert CARRY_OUT in offered and DECLINE in offered
        for other in (None, SPEAKER + 1):
            assert not {CARRY_OUT, DECLINE} & set(await names(heard(inner, other)))
            assert (await heard(inner, other).call(asked(CARRY_OUT))).is_error
        assert CARRY_OUT not in await names(heard(inner, SPEAKER, tainted="look"))
        assert inner.ran == []

    run(go())


def test_carrying_out_by_voice_runs_the_stored_call_and_says_nothing_private() -> None:
    async def go() -> None:
        inner = await held_for_speaker()
        inner.results["lamp"] = ToolResult("x", "porch lamp on at 40%")
        got = await heard(inner, SPEAKER).call(asked(CARRY_OUT, "z"))
        assert not got.is_error and [(c.name, dict(c.arguments)) for c in inner.ran] == [("lamp", {"room": "porch"})]
        assert "porch" not in got.content and "40%" not in got.content

    run(go())


def test_declining_by_voice_drops_it() -> None:
    async def go() -> None:
        inner = await held_for_speaker()
        assert not (await heard(inner, SPEAKER).call(asked(DECLINE, "d"))).is_error
        assert CARRY_OUT not in await names(heard(inner, SPEAKER)) and inner.ran == []

    run(go())


def voice(heard_as: int | None, taint: Taint | None = None) -> Inbound:
    return Inbound(1, "device:3", "yes do it", "command", "spoken", "household", None, True, "kitchen", "voice",
                   heard_as=heard_as, taint=taint)


def test_the_standing_reads_heard_as_only_on_an_untainted_person_turn_that_is_not_private() -> None:
    assert standing.heard(voice(SPEAKER)) == SPEAKER
    assert standing.heard(voice(None)) is None
    assert standing.heard(voice(SPEAKER, taint="stranger")) is None
