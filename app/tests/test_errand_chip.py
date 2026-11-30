"""The handoff chip (#141): an errand `remind` starts for the speaker brings the errand up beside her words
(`ToolResult.shown`, kind `errand`, ref `open_errand:<first check>`), as `show_card` does, so what she says and what is
shown arrive together. A plain reminder, and an errand set for someone else, bring nothing up."""

import pytest
from ashley.api.receipt_models import BroughtUp
from ashley.receipts import Shown
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import run
from test_reminder_turn import world
from test_reminders_shaped import body, call, tomorrow_at, tools_for


@pytest.mark.xfail(strict=True, reason="errand is not a ShownKind yet (#141 step 6)")
def test_an_errand_is_a_kind_a_turn_can_bring_up_and_survives_its_json() -> None:
    for ref in ("open_errand:41", "errand:9"):
        shown = Shown("errand", ref)  # type: ignore[arg-type]
        assert Shown.from_json(shown.to_json()) == shown
        assert BroughtUp(kind="errand", ref=ref).kind == "errand"  # type: ignore[arg-type]


@pytest.mark.xfail(strict=True, reason="remind brings up no errand yet (#141 step 6)")
def test_remind_with_errand_hours_brings_the_errand_up_by_its_first_check(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            got = await call(tools_for(w), "remind", {"for": "Alana", "at": tomorrow_at(7), "what": "help me get up",
                                                      "errand_hours": 2})
            assert got.shown == (Shown("errand", f"open_errand:{body(got)['id']}"),)  # type: ignore[arg-type]
    run(go())


def test_a_plain_reminder_and_an_errand_for_someone_else_bring_nothing_up(db_url: str) -> None:
    async def go() -> None:
        async with world(db_url) as w:
            plain = await call(tools_for(w), "remind", {"for": "Alana", "at": tomorrow_at(7), "what": "bins"})
            theirs = await call(tools_for(w), "remind", {"for": "Sam", "at": tomorrow_at(7), "what": "find a plumber",
                                                         "errand_hours": 2})
            assert not plain.is_error and not theirs.is_error, theirs.content
            assert plain.shown == () and theirs.shown == ()
    run(go())
