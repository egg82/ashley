"""The trust routes of a household connection: who may add and take off an approval, what is refused, and the
revision. Every refusal is followed by a read showing nothing was stored, and sits beside the same call allowed."""

from trust_connection_blind_support import REMOVALS, SETUP, World, as_, connect_ha, put, read, set_value, value_of


def test_a_member_adds_an_approval_to_a_household_connection(world: World) -> None:
    cid = connect_ha(world.client)
    as_(world.client, world.people, "sam")
    assert value_of(world.client, SETUP, cid) == "act", "control: nothing is approved yet"
    assert put(world.client, {SETUP: "offer"}, cid).status_code == 200
    assert value_of(world.client, SETUP, cid) == "offer"


def test_a_member_who_did_not_add_the_connection_cannot_take_an_approval_off(world: World) -> None:
    cid = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", cid)
    as_(world.client, world.people, "sam")
    before = read(world.client, cid).json()
    refused = put(world.client, {SETUP: "act"}, cid)
    assert refused.status_code == 403 and refused.json()["code"] == "not_yours"
    assert read(world.client, cid).json() == before


def test_an_admin_and_the_connections_adder_can_take_an_approval_off(world: World) -> None:
    cid = connect_ha(world.client)
    for who in ("ivy", "alana"):
        as_(world.client, world.people, "sam")
        set_value(world.client, SETUP, "offer", cid)
        as_(world.client, world.people, who)
        assert put(world.client, {SETUP: "act"}, cid).status_code == 200, who
        assert value_of(world.client, SETUP, cid) == "act"


def test_can_loosen_says_who_may_take_an_approval_off(world: World) -> None:
    cid = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", cid)
    seen: dict[str, dict[str, bool]] = {}
    for who in ("alana", "ivy", "sam"):
        as_(world.client, world.people, who)
        seen[who] = {r["kind"]: r["can_loosen"] for r in read(world.client, cid).json()["rows"]}
    assert seen["alana"][SETUP] and seen["ivy"][SETUP] and not seen["sam"][SETUP]
    assert not any(row[REMOVALS] for row in seen.values()), "a locked kind is loosened by no one"


def test_a_locked_kind_cannot_be_set_to_just_do_it(world: World) -> None:
    cid = connect_ha(world.client)
    before = read(world.client, cid).json()
    refused = put(world.client, {REMOVALS: "act"}, cid)
    assert refused.status_code == 422 and (refused.json()["kind"], refused.json()["reason"]) == (REMOVALS, "locked")
    assert read(world.client, cid).json() == before
    assert put(world.client, {SETUP: "act", REMOVALS: "offer"}, cid).status_code == 200, "control: offer is fine"
    rows = {r["kind"]: r for r in read(world.client, cid).json()["rows"]}
    assert rows[REMOVALS]["value"] == "offer" and rows[REMOVALS]["locked"] == "irreversible"


def test_a_kind_that_is_not_one_or_not_kept_here_is_refused_and_stores_nothing(world: World) -> None:
    cid = connect_ha(world.client)
    before = read(world.client, cid).json()
    unknown = put(world.client, {"nonsense": "offer"}, cid)
    elsewhere = put(world.client, {"messages": "offer"}, cid)
    assert (unknown.status_code, unknown.json()["reason"]) == (422, "unknown_kind")
    assert (elsewhere.status_code, elsewhere.json()["reason"]) == (422, "not_here")
    assert read(world.client, cid).json() == before


def test_a_write_at_an_old_revision_is_a_conflict_and_stores_nothing(world: World) -> None:
    cid = connect_ha(world.client)
    first = read(world.client, cid).json()["revision"]
    assert put(world.client, {SETUP: "offer"}, cid, revision=first).status_code == 200, "control: the current revision"
    stale = put(world.client, {SETUP: "act"}, cid, revision=first)
    assert stale.status_code == 409 and stale.json()["code"] == "version_conflict"
    assert value_of(world.client, SETUP, cid) == "offer"


def test_a_write_to_a_persons_own_list_at_an_old_revision_is_a_conflict(world: World) -> None:
    first = read(world.client).json()["revision"]
    assert put(world.client, {"reminders": "offer"}, revision=first).status_code == 200
    stale = put(world.client, {"reminders": "act"}, revision=first)
    assert stale.status_code == 409 and stale.json()["code"] == "version_conflict"
