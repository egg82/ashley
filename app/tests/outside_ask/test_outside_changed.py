"""What is shown beside her reply for a call whose result says it changed something (`ToolResult.changed`): a receipt
headed by the tool's label, with code's summary as detail where the reply reaches the person alone, in a turn tainted
or not; none for a result that changed nothing or failed; one receipt for a judged change, the judge's, never two; and
`Landing` keeps each, through a resumed turn's checkpoint too."""

from collections.abc import Generator
from dataclasses import replace

import pytest
from ashley import services
from ashley.channels import checkpoint
from ashley.channels.landing import Landing
from ashley.channels.limits import load as load_limits
from ashley.channels.model import Inbound
from ashley.channels.tool_loop import Progress
from ashley.inference.model import Message, SystemPrompt, ToolCall, ToolCalls, ToolResult, ToolResults, ToolSpec
from ashley.inference.reply import Reply
from ashley.channels.storing import receipt_push
from ashley.receipts import Receipt, Receipts
from ashley.tools.action_judge import ActionJudge, Verdict
from ashley.tools.outside import Standing
from outside_ask_support import CONVERSATION, HOUSEHOLD, SPEAKER, TURN, Fake, asked, build, run, spec
from test_outside_explanations import Fixed

DO = ToolSpec("house_do", "do", {"type": "object"}, label="Ran an action in the house")
SET = ToolSpec("remind", "remind", {"type": "object"}, tier="runs", label="Set a reminder")
DID = ToolResult("x", '{"done": true}', changed=True)
TOOLS = (spec("look", reads=True, outside=True), DO, SET, spec("plain"))
SHOWN = Receipt("Ran an action in the house", "Ran an action in the house (action: light.turn_on)")
SHARED = Standing(HOUSEHOLD, SPEAKER, private=False, agreeing=False)
LIMITS = load_limits()
WEB = Inbound(household_id=HOUSEHOLD, thread="person:7:web", text="hi", kind="chat", medium="text", audience="owner",
              speaker_id=SPEAKER, shared=False, place=None, channel="web", taint=None)
SAID = Reply(spoken="Done.", text="Done.")


@pytest.fixture(autouse=True)
def judge_says_run() -> Generator[None]:
    services.register(ActionJudge, Fixed(Verdict("run", "asked_directly", "You asked for it.")))
    yield
    services.unregister(ActionJudge)


def fake(**results: ToolResult) -> Fake:
    return Fake(TOOLS, dict(results))


def test_a_change_in_an_untainted_turn_carries_a_receipt_of_its_label_and_codes_summary() -> None:
    async def go() -> None:
        outside, _, _ = build(fake(house_do=DID))
        await outside.catalogue()
        got = await outside.call(asked("house_do", "a", action="light.turn_on", data="SECRET-TEXT"))
        assert got.receipts == (SHOWN,) and "SECRET-TEXT" not in str(got.receipts)

    run(go())


def test_a_shared_reply_shows_the_label_alone_and_a_label_with_nothing_more_to_say_has_no_detail() -> None:
    async def go() -> None:
        outside, _, _ = build(fake(house_do=DID, remind=DID), standing=SHARED)
        await outside.catalogue()
        assert (await outside.call(asked("house_do", "a", action="light.turn_on"))).receipts == (Receipt(SHOWN.headline),)
        mine, _, _ = build(fake(remind=DID))
        await mine.catalogue()
        assert (await mine.call(asked("remind", "b", what="bins"))).receipts == (Receipt("Set a reminder"),)

    run(go())


def test_a_result_that_changed_nothing_or_failed_carries_none() -> None:
    async def go() -> None:
        outside, _, _ = build(fake(plain=ToolResult("x", "held for their OK"),
                                   house_do=ToolResult("x", "refused", True, changed=True)))
        await outside.catalogue()
        assert (await outside.call(asked("plain", "a"))).receipts == ()
        assert (await outside.call(asked("house_do", "b", action="light.turn_on"))).receipts == ()

    run(go())


def test_a_tainted_turn_shows_a_judged_change_once_by_the_judge_and_a_runs_change_by_its_result() -> None:
    async def go() -> None:
        outside, _, _ = build(fake(house_do=DID, remind=DID))
        await outside.catalogue()
        await outside.call(asked("look", "r"))
        judged = await outside.call(asked("house_do", "a", action="light.turn_on"))
        ran = await outside.call(asked("remind", "b"))
        receipts = await outside.receipts()
        assert judged.receipts == () and receipts is not None and [r.headline for r in receipts.done] == [DO.label]
        assert ran.receipts == (Receipt("Set a reminder"),)

    run(go())


def test_landing_shows_each_change_of_the_turn_beside_her_reply_and_a_turn_that_changed_nothing_shows_none() -> None:
    async def go() -> None:
        landing = Landing(WEB, (CONVERSATION, TURN), LIMITS)
        landing.inner = fake(house_do=DID)
        await landing.catalogue()
        await landing.call(asked("house_do", "a", action="light.turn_on"))
        await landing.call(asked("plain", "b"))
        await landing.closing(SAID)
        assert landing.receipts is not None and landing.receipts.changed == (SHOWN,)
        quiet = Landing(WEB, (CONVERSATION, TURN + 1), LIMITS)
        quiet.inner = fake()
        await quiet.catalogue()
        await quiet.call(asked("plain", "c"))
        await quiet.closing(SAID)
        assert quiet.receipts is None

    run(go())


def test_a_resumed_turn_shows_the_changes_its_calls_made_before_it_was_resumed() -> None:
    async def go() -> None:
        call = ToolCall("a", "house_do", {"action": "light.turn_on"})
        result = replace(DID, call_id="a", receipts=(SHOWN,))
        progress = Progress((Message("person", "hi"), ToolCalls((call,)), ToolResults((result,))), 1, 1)
        text = checkpoint.dumps(checkpoint.Checkpoint(WEB, CONVERSATION, TURN, SPEAKER, {"default": SystemPrompt("s")},
                                                      progress))
        [*_, saved] = checkpoint.loads(text).progress.entries
        assert isinstance(saved, ToolResults) and saved.results == (result,)
        landing = Landing(WEB, (CONVERSATION, TURN), LIMITS)
        landing.resuming(checkpoint.loads(text).progress.entries, {})
        await landing.closing(SAID)
        assert landing.receipts is not None and landing.receipts.changed == (SHOWN,)

    run(go())


def test_what_a_spoken_turn_changed_is_kept_with_the_turn_and_never_sent_to_a_phone_on_its_own() -> None:
    spoken = replace(WEB, medium="spoken")
    assert receipt_push(Receipts(changed=(SHOWN,)), spoken, 3, CONVERSATION) is None
    judged = receipt_push(Receipts((Receipt("Opened the garage door"),), changed=(SHOWN,)), spoken, 3, CONVERSATION)
    assert judged is not None and judged.outbound.receipts is not None and judged.outbound.receipts.ran == (
        Receipt("Opened the garage door"), SHOWN)
    assert Receipts.from_json(Receipts(changed=(SHOWN,)).to_json()) == Receipts(changed=(SHOWN,))
