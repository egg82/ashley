"""A household connection's approval decides a house change made in a turn nobody asked for. Each test first shows the
change running with no approval (the control: the change, the turn and the tool are fine), then sets the approval and
shows it held. A person's own message is never offered back."""

from trust_connection_blind_support import SETUP, World, as_, asked, call, changed, connect_ha, set_value, unasked


def test_an_approval_on_the_household_connection_holds_a_change_in_a_persons_unasked_turn(world: World) -> None:
    cid = connect_ha(world.client)
    turn = unasked(world.people.home, world.people.alana)
    assert changed(world, turn), "control: a house setup has a way back, so with no approval it is just done"
    set_value(world.client, SETUP, "offer", cid)
    assert not changed(world, turn)
    assert "porch" in world.house.configs_of["automation"], "control: the first change did land, so the house takes writes"


def test_the_approval_holds_the_change_for_every_member_not_only_the_one_who_set_it(world: World) -> None:
    cid = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", cid)
    for who in (world.people.alana, world.people.sam, world.people.ivy):
        assert not changed(world, unasked(world.people.home, who)), who
    set_value(world.client, SETUP, "act", cid)
    for who in (world.people.alana, world.people.sam, world.people.ivy):
        assert changed(world, unasked(world.people.home, who)), f"control: with the approval taken off, {who} runs"


def test_a_persons_own_message_asking_for_the_change_is_never_offered_back(world: World) -> None:
    cid = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", cid)
    assert not changed(world, unasked(world.people.home, world.people.alana)), "control: the same approval holds an unasked turn"
    assert changed(world, asked(world.people.home, world.people.alana))


def test_another_households_approval_does_not_hold_this_households_change(world: World) -> None:
    mine = connect_ha(world.client)
    as_(world.client, world.people, "kim")
    theirs = connect_ha(world.client)
    set_value(world.client, SETUP, "offer", theirs)
    as_(world.client, world.people, "alana")
    assert changed(world, unasked(world.people.home, world.people.alana)), "control: Kim's approval is not Alana's"
    set_value(world.client, SETUP, "offer", mine)
    assert not changed(world, unasked(world.people.home, world.people.alana))


def test_a_delete_stays_held_whatever_the_approval_says_because_the_floor_holds_it(world: World) -> None:
    connect_ha(world.client)
    turn = unasked(world.people.home, world.people.alana)
    delete = {"op": "delete", "kind": "automation", "id": "arrive"}
    world.house.done.clear()
    call(world.client, turn, "house_change", delete)
    assert world.house.done == [] and "arrive" in world.house.configs_of["automation"]
    assert changed(world, turn), "control: a setup that is not a delete runs"
