"""Blind contract: an admin forgets another person's voiceprints (`DELETE /api/memory/voice/{person_id}`). A and B share
`home`, C has `other`; D is a third person of `home` with no session. A is the admin unless a test says otherwise."""

from collections.abc import Generator
from dataclasses import dataclass

import pytest
from af_support import enrol, forget_of, make_admin, prints
from conversations_support import db_url as db_url, migrated_template as migrated_template, person
from discord_link_contract_support import WRITE, Web, web
from voice_support import satellite_row


@dataclass
class World:
    w: Web
    d: int

    def count(self, name: str) -> int:
        return prints(self.w.url, self.d if name == "D" else self.w.who[name])

    def all(self) -> tuple[int, ...]:
        return tuple(self.count(n) for n in "ABCD")


@pytest.fixture
def world(db_url: str) -> Generator[World]:
    with web(db_url) as w:
        d = person(db_url, w.hh["home"], "D")
        home = satellite_row(db_url, w.hh["home"], name="kitchen echo").device.id
        far = satellite_row(db_url, w.hh["other"], name="far echo").device.id
        for who, n in (("A", 1), ("B", 3), ("C", 2)):
            for _ in range(n):
                enrol(db_url, w.hh["other" if who == "C" else "home"], w.who[who], far if who == "C" else home)
        for _ in range(2):
            enrol(db_url, w.hh["home"], d, home)
        make_admin(db_url, w.who["A"])
        yield World(w, d)


def test_an_admin_forgets_another_persons_prints_and_only_theirs(world: World) -> None:
    assert world.all() == (1, 3, 2, 2)
    r = forget_of(world.w, "A", world.w.who["B"])
    assert r.status_code == 200 and r.json() == {"deleted": 3}
    assert world.all() == (1, 0, 2, 2)


def test_a_person_with_no_prints_is_zero_deleted(world: World) -> None:
    assert forget_of(world.w, "A", world.w.who["B"]).json() == {"deleted": 3}
    again = forget_of(world.w, "A", world.w.who["B"])
    assert again.status_code == 200 and again.json() == {"deleted": 0}
    assert world.all() == (1, 0, 2, 2)


def test_an_admin_may_forget_a_third_person_without_a_session(world: World) -> None:
    r = forget_of(world.w, "A", world.d)
    assert r.status_code == 200 and r.json() == {"deleted": 2}
    assert world.all() == (1, 3, 2, 0)


def test_a_member_is_refused_admin_only_and_nothing_goes(world: World) -> None:
    assert forget_of(world.w, "A", world.w.who["B"]).status_code == 200  # the control: the admin may
    refused = forget_of(world.w, "B", world.w.who["A"])
    assert refused.status_code == 403 and refused.json()["code"] == "admin_only"
    assert world.all() == (1, 0, 2, 2)


def test_a_member_cannot_forget_their_own_prints_by_this_route_either(world: World) -> None:
    refused = forget_of(world.w, "B", world.w.who["B"])
    assert refused.status_code == 403 and refused.json()["code"] == "admin_only"
    assert world.all() == (1, 3, 2, 2)


def test_a_person_of_another_household_is_not_found_and_nothing_goes(world: World) -> None:
    assert forget_of(world.w, "A", world.w.who["B"]).status_code == 200  # the control
    r = forget_of(world.w, "A", world.w.who["C"])
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert world.all() == (1, 0, 2, 2)


def test_an_admin_of_the_other_household_cannot_reach_the_first(world: World) -> None:
    make_admin(world.w.url, world.w.who["C"])
    r = forget_of(world.w, "C", world.w.who["B"])
    assert r.status_code == 404
    assert world.all() == (1, 3, 2, 2)


def test_an_unknown_person_is_not_found(world: World) -> None:
    r = forget_of(world.w, "A", 987654)
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert world.all() == (1, 3, 2, 2)


def test_an_admins_own_id_forgets_their_own_prints(world: World) -> None:
    # The contract: "that person's prints went", for "a person of their own household": the admin is one.
    r = forget_of(world.w, "A", world.w.who["A"])
    assert r.status_code == 200 and r.json() == {"deleted": 1}
    assert world.all() == (0, 3, 2, 2)


@pytest.mark.parametrize("bad", [0, -1])
def test_an_id_below_one_is_422_and_nothing_goes(world: World, bad: int) -> None:
    assert forget_of(world.w, "A", world.w.who["B"]).status_code == 200  # the control
    assert forget_of(world.w, "A", bad).status_code == 422
    assert world.all() == (1, 0, 2, 2)


def test_no_session_is_401_and_nothing_goes(world: World) -> None:
    assert forget_of(world.w, "A", world.w.who["B"]).status_code == 200  # the control
    assert forget_of(world.w, None, world.w.who["C"]).status_code == 401
    assert forget_of(world.w, None, world.d).status_code == 401
    assert world.all() == (1, 0, 2, 2)


def test_a_write_from_another_site_is_forbidden_and_nothing_goes(world: World) -> None:
    assert forget_of(world.w, "A", world.d, WRITE).status_code == 200  # the control
    r = forget_of(world.w, "A", world.w.who["B"], {"Origin": "https://elsewhere.test"})
    assert r.status_code == 403 and r.json()["code"] == "forbidden"
    assert world.all() == (1, 3, 2, 0)
