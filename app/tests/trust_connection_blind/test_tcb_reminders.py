"""A call with no connection behind it, a reminder, follows the person's own list and nobody else's. Each test shows the
reminder made first (the control), then holds it by the approval under test."""

from trust_connection_blind_support import REMINDERS, SETUP, World, as_, connect_ha, put, read, reminded, set_value, unasked


def test_a_persons_own_approval_holds_their_reminder_and_not_another_persons(world: World) -> None:
    p = world.people
    assert reminded(world, unasked(p.home, p.alana)), "control: with no approval a reminder is just made"
    set_value(world.client, REMINDERS, "offer")
    assert not reminded(world, unasked(p.home, p.alana))
    assert reminded(world, unasked(p.home, p.sam)), "Sam set no approval, so his reminder is made"


def test_an_approval_on_a_household_connection_does_not_hold_a_reminder(world: World) -> None:
    p = world.people
    cid = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", cid)
    assert reminded(world, unasked(p.home, p.alana))
    set_value(world.client, REMINDERS, "offer")
    assert not reminded(world, unasked(p.home, p.alana)), "control: her own list is what holds it"


def test_a_persons_own_list_keeps_only_the_kinds_with_no_connection(world: World) -> None:
    kinds = [r["kind"] for r in read(world.client).json()["rows"]]
    assert kinds == [REMINDERS]
    refused = put(world.client, {SETUP: "offer"})
    assert refused.status_code == 422 and refused.json()["reason"] == "not_here" and refused.json()["kind"] == SETUP
    assert put(world.client, {REMINDERS: "offer"}).status_code == 200, "control: the kind it keeps is taken"


def test_each_person_has_their_own_list(world: World) -> None:
    set_value(world.client, REMINDERS, "offer")
    as_(world.client, world.people, "sam")
    sam = read(world.client).json()["rows"][0]
    assert (sam["kind"], sam["value"]) == (REMINDERS, "act")
