"""A kept file's handle (`ashley.files.kept`): it names the household's object and lasts until its end, and is refused
for another household, once expired, when any byte of it is changed, and when it is a download link (`files.links`) or
was signed as one."""

import base64
import hashlib
import hmac
import json

import pytest
from ashley.files import intake, kept, links

KEY = b"k" * 32
SHA = "a" * 64
CLAIM = kept.Claim(7, SHA, True, 1_000)


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def test_a_handle_gives_back_its_claim_until_it_ends() -> None:
    handle = kept.mint(KEY, CLAIM)
    assert kept.check(KEY, handle, 7, 999.9) == CLAIM
    assert kept.check(KEY, kept.mint(KEY, kept.Claim(7, SHA, False, 1_000)), 7, 0) == kept.Claim(7, SHA, False, 1_000)


def test_a_handle_is_expired_from_its_end_on() -> None:
    handle = kept.mint(KEY, CLAIM)
    assert kept.check(KEY, handle, 7, 1_000) == "expired"
    assert kept.check(KEY, handle, 7, 5_000) == "expired"


def test_another_households_handle_is_not_yours() -> None:
    assert kept.check(KEY, kept.mint(KEY, CLAIM), 8, 0) == "not_yours"


def flipped(text: str, at: int) -> str:
    return text[:at] + ("A" if text[at] != "A" else "B") + text[at + 1:]


def test_a_handle_changed_anywhere_or_signed_under_another_key_is_invalid() -> None:
    handle = kept.mint(KEY, CLAIM)
    payload, mac = handle.split(".")
    for at in range(len(handle)):
        if handle[at] != ".":
            assert kept.check(KEY, flipped(handle, at), 7, 0) == "invalid"
    assert kept.check(b"j" * 32, handle, 7, 0) == "invalid"
    assert kept.check(KEY, payload, 7, 0) == "invalid"
    assert kept.check(KEY, f"{payload}.", 7, 0) == "invalid"
    assert kept.check(KEY, f"{payload}.{mac}é", 7, 0) == "invalid"
    assert kept.check(KEY, "", 7, 0) == "invalid"


def test_a_payload_naming_another_household_cannot_be_grafted_onto_a_valid_mac() -> None:
    payload, mac = kept.mint(KEY, CLAIM).split(".")
    other = b64(json.dumps({"h": 8, "s": SHA, "o": True, "e": 1_000}, separators=(",", ":")).encode())
    assert other != payload and kept.check(KEY, f"{other}.{mac}", 8, 0) == "invalid"


def test_a_download_link_is_not_a_handle_nor_a_handle_a_link() -> None:
    link = links.mint(KEY, links.Grant(7, SHA, "image/png", True, 1_000)).url.removeprefix(links.PATH)
    assert links.check(KEY, link, 0) is not None
    assert kept.check(KEY, link, 7, 0) == "invalid"
    assert links.check(KEY, kept.mint(KEY, CLAIM), 0) is None


def test_a_handle_shaped_payload_signed_the_way_links_are_is_invalid() -> None:
    payload = b64(json.dumps({"h": 7, "s": SHA, "o": False, "e": 1_000}, separators=(",", ":")).encode())
    as_link = b64(hmac.new(KEY, payload.encode(), hashlib.sha256).digest())
    assert kept.check(KEY, f"{payload}.{as_link}", 7, 0) == "invalid"


@pytest.mark.parametrize("household", [7, 12])
def test_a_kept_files_key_is_its_households_and_apart_from_a_bench_files(household: int) -> None:
    assert kept.key_of(household, SHA) == f"kept/{household}/{SHA}"
    assert not kept.key_of(household, SHA).startswith(intake.PREFIX)
    assert intake.key_of(household, SHA) != kept.key_of(household, SHA)
