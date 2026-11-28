"""Whose approvals decide a call nobody asked for (`ashley.tools.trusting`): the connection the call goes through, whoever
holds it. A household connection's rows decide a house call, in a turn that names no person too; a person's mailbox rows
decide that person's send and no other mailbox's; a call that goes through no connection is the person's own. Each case
has a control that differs only in the rows consulted."""

from dataclasses import dataclass
from typing import Any

import pytest
from ashley import services
from ashley.inference.model import ToolCall
from ashley.senses.outside_record import OutsideRecord
from ashley.senses.proposals import Proposals
from ashley.tools.outside import Outside, Standing
from ashley.tools.outside_config import load as outside_config
from ashley.tools.trusting import Trusting
from ashley.trust.kinds import Value
from ashley.trust.scope import Scope
from ashley.trust.trust import StoredTrust, Trust
from outside_ask_support import CONVERSATION, HOUSEHOLD, SPEAKER, TURN, Fake, Memory, asked, run, said, spec
from outside_record_support import MemoryRecord
from ashley.senses.outside_record import Cause

HOUSE, ALANA_MAIL, SAM_MAIL = 7, 11, 12
UNASKED = Standing(HOUSEHOLD, SPEAKER, private=True, agreeing=False, unasked=True, cause=Cause("reminder", 9))
TOOLS = (spec("house_change"), spec("mail_send"), spec("remind"))
SETUP = {"op": "write", "kind": "automation"}
HELD, REFUSED = outside_config().held, outside_config().needs_private


class Keyed(Trust):
    """Stored choices by scope; a scope not listed is one nothing was stored for."""

    def __init__(self, rows: dict[Scope, dict[str, Value]]) -> None:
        self.rows, self.read = rows, list[Scope]()

    async def stored(self, scope: Scope) -> StoredTrust:
        self.read.append(scope)
        return StoredTrust(1, self.rows.get(scope, {}))


@dataclass
class Named(Fake):
    """Says each call goes through the connection `names` gives for its tool (and `mailbox` argument for a send)."""

    names: dict[str, int] | None = None

    async def connection(self, call: ToolCall) -> int | None:
        if call.name == "mail_send":
            return {"alana": ALANA_MAIL, "sam": SAM_MAIL}.get(str(call.arguments.get("mailbox")))
        return (self.names or {}).get(call.name)


def mine(connection: int) -> Scope:
    return Scope.of_connection(HOUSEHOLD, connection)


def through(trust: Keyed, tool: str, arguments: dict[str, Any], standing: Standing | None,
            person: int | None = SPEAKER) -> tuple[str, list[str], list[Scope]]:
    """(what the call said, what ran, the scopes read) for one call of an unasked turn."""
    out: list[tuple[str, list[str], list[Scope]]] = []

    async def go() -> None:
        services.register(Proposals, Memory())
        services.register(OutsideRecord, MemoryRecord())
        services.register(Trust, trust)
        fake = Named(TOOLS, names={"house_change": HOUSE})
        source = Trusting(fake, HOUSEHOLD, person)
        outside = Outside(source, standing, (CONVERSATION, TURN), None, None, None, said, unasked=True)
        await outside.catalogue()
        got = await outside.call(asked(tool, **arguments))
        out.append((got.content, [c.name for c in fake.ran], trust.read))

    try:
        run(go())
    finally:
        services.unregister(Trust)
    return out[0]


@pytest.mark.parametrize("standing", [UNASKED, None], ids=["a person's turn", "a turn that names no person"])
def test_a_household_connections_row_decides_a_house_call(standing: Standing | None) -> None:
    person = SPEAKER if standing is not None else None
    ask = Keyed({mine(HOUSE): {"house_setup": "offer"}})
    content, ran, read = through(ask, "house_change", SETUP, standing, person)
    assert ran == [] and content in (HELD, REFUSED), "the connection's approval holds it, or refuses it with no one to ask"
    assert read == [mine(HOUSE)]
    control, ran_control, _ = through(Keyed({mine(HOUSE): {}}), "house_change", SETUP, standing, person)
    assert ran_control == ["house_change"] and control == "ok", "no approval on the connection, so she does it"


def test_a_person_who_has_their_own_row_does_not_decide_what_a_household_connection_does() -> None:
    own = Keyed({Scope.of_person(HOUSEHOLD, SPEAKER): {"house_setup": "offer", "messages": "offer"}})
    _, ran, read = through(own, "house_change", SETUP, UNASKED)
    assert ran == ["house_change"] and read == [mine(HOUSE)], "the person's list is not read for a call with a connection"


def test_a_persons_mailbox_row_decides_that_persons_send_and_no_other_mailbox() -> None:
    rows = Keyed({mine(ALANA_MAIL): {"messages": "act"}, mine(SAM_MAIL): {}})
    _, ran, _ = through(rows, "mail_send", {"mailbox": "alana"}, UNASKED)
    assert ran == ["mail_send"], "her mailbox's own rows say she may just send"
    rows.read.clear()
    content, ran_other, read = through(rows, "mail_send", {"mailbox": "sam"}, UNASKED)
    assert ran_other == [] and content == HELD, "control: a mailbox with no rows keeps sending as asks first"
    assert read == [mine(SAM_MAIL)]


def test_a_send_that_names_no_mailbox_is_offered_first_whatever_the_persons_own_rows_say() -> None:
    own = Keyed({Scope.of_person(HOUSEHOLD, SPEAKER): {"messages": "act"}})
    _, ran, read = through(own, "mail_send", {"mailbox": "nobody"}, UNASKED)
    assert ran == [] and read == []


def test_a_call_that_goes_through_no_connection_is_the_persons_own() -> None:
    own = Scope.of_person(HOUSEHOLD, SPEAKER)
    _, ran, read = through(Keyed({own: {"reminders": "offer"}}), "remind", {}, UNASKED)
    assert ran == [] and read == [own]
    _, control, _ = through(Keyed({own: {}}), "remind", {}, UNASKED)
    assert control == ["remind"]
    _, nobody, read_nobody = through(Keyed({}), "remind", {}, None, None)
    assert nobody == ["remind"] and read_nobody == [], "a turn that names no person has no one's own list"
