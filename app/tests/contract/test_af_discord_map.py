"""Blind contract: an admin maps a Discord id to another person (`POST /api/accounts/discord/{person_id}`). A and B share
`home`, C has `other`. A is the admin unless a test says otherwise. Who a Discord sender is comes from
`People.person_for`."""

import logging
from collections.abc import Generator

import psycopg
import pytest
from af_support import ID_A, ID_B, make_admin, map_discord, resolve
from conversations_support import db_url as db_url, migrated_template as migrated_template
from discord_link_contract_support import Web, web


@pytest.fixture
def w(db_url: str) -> Generator[Web]:
    with web(db_url) as made:
        make_admin(db_url, made.who["A"])
        yield made


def test_an_admin_maps_a_discord_id_to_another_person_of_their_household(w: Web) -> None:
    assert resolve(w.url, ID_A) is None
    r = map_discord(w, "A", w.who["B"], ID_A)
    assert r.status_code == 204 and r.content == b""
    assert resolve(w.url, ID_A) == w.who["B"]
    assert w.discord_rows() == [(w.who["B"], ID_A)]


def test_the_mapping_is_in_the_targets_household(w: Web) -> None:
    map_discord(w, "A", w.who["B"], ID_A)
    assert scalar_household(w, ID_A) == w.hh["home"]


def scalar_household(w: Web, external_id: str) -> int:
    with psycopg.connect(w.url) as conn:
        row = conn.execute(b"SELECT household_id FROM accounts WHERE system = 'discord' AND external_id = %s",
                           (external_id,)).fetchone()
    assert row is not None
    return int(row[0])


def test_mapping_what_is_already_theirs_is_the_same_204(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], ID_A).status_code == 204
    again = map_discord(w, "A", w.who["B"], ID_A)
    assert again.status_code == 204
    assert w.discord_rows() == [(w.who["B"], ID_A)]


def test_an_admin_may_map_their_own_person(w: Web) -> None:
    assert map_discord(w, "A", w.who["A"], ID_A).status_code == 204
    assert resolve(w.url, ID_A) == w.who["A"]


def test_an_id_another_person_has_is_taken_and_nobodys_account_changes(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], ID_A).status_code == 204  # the control
    r = map_discord(w, "A", w.who["A"], ID_A)
    assert r.status_code == 409 and r.json()["code"] == "taken"
    assert resolve(w.url, ID_A) == w.who["B"]
    assert w.discord_rows() == [(w.who["B"], ID_A)]


def test_an_id_an_other_household_person_has_is_taken_too(w: Web) -> None:
    with psycopg.connect(w.url, autocommit=True) as conn:
        conn.execute(b"INSERT INTO accounts (household_id, person_id, system, external_id) "
                     b"VALUES (%s, %s, 'discord', %s)", (w.hh["other"], w.who["C"], ID_B))
    r = map_discord(w, "A", w.who["B"], ID_B)
    assert r.status_code == 409 and r.json()["code"] == "taken"
    assert w.discord_rows() == [(w.who["C"], ID_B)]


def test_a_member_is_refused_admin_only_and_nothing_is_mapped(w: Web) -> None:
    assert map_discord(w, "A", w.who["A"], ID_B).status_code == 204  # the control: the admin may
    refused = map_discord(w, "B", w.who["B"], ID_A)
    assert refused.status_code == 403 and refused.json()["code"] == "admin_only"
    assert resolve(w.url, ID_A) is None
    assert w.discord_rows() == [(w.who["A"], ID_B)]


def test_a_person_of_another_household_is_not_found_and_nothing_is_mapped(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], ID_B).status_code == 204  # the control
    r = map_discord(w, "A", w.who["C"], ID_A)
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert resolve(w.url, ID_A) is None
    assert w.discord_rows() == [(w.who["B"], ID_B)]


def test_an_unknown_person_is_not_found(w: Web) -> None:
    r = map_discord(w, "A", 987654, ID_A)
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert w.discord_rows() == []


@pytest.mark.parametrize("bad", ["", "1234567890123456", "123456789012345678901", "12345678901234567x",
                                 " 123456789012345678", 123456789012345678, None])
def test_a_malformed_discord_id_is_422_and_nothing_is_mapped(w: Web, bad: object) -> None:
    assert map_discord(w, "A", w.who["B"], ID_A).status_code == 204  # the control
    assert map_discord(w, "A", w.who["B"], bad).status_code == 422
    assert w.discord_rows() == [(w.who["B"], ID_A)]


def test_the_two_ends_of_the_id_length_are_accepted(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], "1" * 17).status_code == 204
    assert map_discord(w, "A", w.who["B"], "2" * 20).status_code == 204


def test_a_person_id_below_one_is_422(w: Web) -> None:
    assert map_discord(w, "A", 0, ID_A).status_code == 422
    assert w.discord_rows() == []


def test_no_session_is_401_and_nothing_is_mapped(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], ID_B).status_code == 204  # the control
    assert map_discord(w, None, w.who["B"], ID_A).status_code == 401
    assert w.discord_rows() == [(w.who["B"], ID_B)]


def test_a_write_from_another_site_is_forbidden_and_nothing_is_mapped(w: Web) -> None:
    assert map_discord(w, "A", w.who["B"], ID_B).status_code == 204  # the control
    r = map_discord(w, "A", w.who["B"], ID_A, {"Origin": "https://elsewhere.test"})
    assert r.status_code == 403 and r.json()["code"] == "forbidden"
    assert w.discord_rows() == [(w.who["B"], ID_B)]


def test_the_raw_discord_id_is_never_logged(w: Web, caplog: pytest.LogCaptureFixture,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    caplog.set_level(logging.DEBUG)
    assert map_discord(w, "A", w.who["B"], ID_A).status_code == 204
    assert map_discord(w, "A", w.who["A"], ID_A).status_code == 409
    assert map_discord(w, "B", w.who["B"], ID_B).status_code == 403
    assert map_discord(w, "A", w.who["C"], ID_B).status_code == 404
    assert map_discord(w, "A", w.who["B"], "12345").status_code == 422
    assert caplog.records, "the capture saw nothing, so it proves nothing"
    out = capsys.readouterr()
    assert "link.mapped" in out.out + out.err, "the capture saw no event lines, so it proves nothing"
    text = "\n".join([f"{r.getMessage()} {r.__dict__}" for r in caplog.records] + [out.out, out.err])
    assert ID_A not in text and ID_B not in text
