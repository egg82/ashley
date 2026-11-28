"""A mailbox is a connection: its approvals decide the send made through it, kept to a person or handed to the
household. Each test shows the send held by default first (a sent email is out), then lets it through with the approval
removed, so a pass is the approval and not the mail."""

from trust_connection_blind_support import MESSAGES, World, add_mailbox, as_, hand_over, put, read, sent, set_value, unasked


def test_a_persons_own_mailbox_approval_decides_their_send_and_not_another_persons(world: World) -> None:
    p = world.people
    alana, sam = add_mailbox(world, "alana", "alana"), add_mailbox(world, "sam", "sam")
    assert not sent(world, unasked(p.home, p.alana)), "control: unset, a send is offered first"
    as_(world.client, p, "alana")
    set_value(world.client, MESSAGES, "act", alana)
    assert sent(world, unasked(p.home, p.alana))
    assert not sent(world, unasked(p.home, p.sam)), "Sam's mailbox still has its own approval"
    as_(world.client, p, "sam")
    set_value(world.client, MESSAGES, "act", sam)
    assert sent(world, unasked(p.home, p.sam)), "control: Sam's own mailbox can send once he approves it"


def test_another_persons_own_mailbox_trust_is_not_found_to_everyone_else(world: World) -> None:
    alana = add_mailbox(world, "alana", "alana")
    assert read(world.client, alana).status_code == 200, "control: the owner reads it"
    as_(world.client, world.people, "sam")
    assert read(world.client, alana).status_code == 404
    assert put(world.client, {MESSAGES: "act"}, alana, revision=0).status_code == 404
    as_(world.client, world.people, "alana")
    assert read(world.client, alana).json()["rows"][0]["value"] == "offer", "nothing was stored"


def test_a_mailbox_handed_to_the_household_keeps_the_approvals_it_had(world: World) -> None:
    p = world.people
    open_box, held_box = add_mailbox(world, "alana", "open"), add_mailbox(world, "alana", "held")
    set_value(world.client, MESSAGES, "act", open_box)
    assert hand_over(world.client, open_box).status_code == 200 and hand_over(world.client, held_box).status_code == 200
    as_(world.client, p, "sam")
    assert read(world.client, open_box).json()["rows"][0]["value"] == "act"
    assert read(world.client, held_box).json()["rows"][0]["value"] == "offer", "control: the other kept what it had"


def test_a_handed_mailbox_is_decided_by_its_approval_in_another_members_turn(world: World) -> None:
    p = world.people
    box = add_mailbox(world, "alana", "alana")
    assert hand_over(world.client, box).status_code == 200
    assert not sent(world, unasked(p.home, p.sam)), "control: handed with no approval removed, Sam's send is offered first"
    set_value(world.client, MESSAGES, "act", box)
    assert sent(world, unasked(p.home, p.sam))


def test_the_person_who_shared_a_mailbox_can_still_take_an_approval_off_it_and_a_member_cannot(world: World) -> None:
    box = add_mailbox(world, "alana", "alana")
    assert hand_over(world.client, box).status_code == 200
    as_(world.client, world.people, "sam")
    refused = put(world.client, {MESSAGES: "act"}, box)
    assert refused.status_code == 403 and refused.json()["code"] == "not_yours"
    assert read(world.client, box).json()["rows"][0]["value"] == "offer", "nothing was stored"
    as_(world.client, world.people, "alana")
    assert put(world.client, {MESSAGES: "act"}, box).status_code == 200
    assert read(world.client, box).json()["rows"][0]["value"] == "act"
