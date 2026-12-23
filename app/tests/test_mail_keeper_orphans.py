"""The keeper signing out accounts the app's record names no longer (`deploy/mail-bridge/keeper_orphans.py`): only an id
named in every answer for `GRACE_S`, and nothing when the app gives no usable answer."""

from pathlib import Path

import pytest
from keeper_link import BridgeError, LoginEvent, UserInfo
from keeper_orphans import CHECK_S, GRACE_S
from mail_keeper_support import Rig, rig


def booted(tmp_path: Path) -> Rig:
    r = rig(tmp_path / "home")
    r.home.mkdir()
    r.keeper.boot()
    for name in ("kept", "gone"):
        r.bridge.users_held[name] = UserInfo(name, "connected", True, (), "pw")
    r.app.unnamed = {"gone"}
    return r


def passes(r: Rig, seconds: float) -> None:
    """The keeper's steps over `seconds`, one per check."""
    for _ in range(int(seconds // CHECK_S)):
        r.clock.now += CHECK_S
        r.keeper.step()


def removed(r: Rig) -> list[str]:
    return [a for a in r.bridge.asked if a.startswith("remove")]


def test_an_unnamed_account_is_signed_out_only_after_the_grace_and_a_named_one_never(tmp_path: Path) -> None:
    r = booted(tmp_path)
    r.keeper.step()
    passes(r, GRACE_S - CHECK_S)
    assert removed(r) == []
    passes(r, CHECK_S)
    assert removed(r) == ["remove gone"] and list(r.bridge.users_held) == ["kept"]


@pytest.mark.parametrize("answer", [503, 409, 404, 200, 204, None])
def test_no_usable_answer_signs_nothing_out_and_starts_the_grace_again(tmp_path: Path, answer: int | None) -> None:
    r = booted(tmp_path)
    r.keeper.step()
    passes(r, GRACE_S - CHECK_S)
    r.app.forced["unnamed"] = answer
    passes(r, GRACE_S * 2)
    assert removed(r) == [] and not r.keeper.stopped.is_set()
    del r.app.forced["unnamed"]
    passes(r, GRACE_S)
    assert removed(r) == []
    passes(r, CHECK_S)
    assert removed(r) == ["remove gone"]


def test_an_account_named_again_starts_over(tmp_path: Path) -> None:
    r = booted(tmp_path)
    r.keeper.step()
    passes(r, GRACE_S - CHECK_S)
    r.app.unnamed = set()
    passes(r, CHECK_S)
    r.app.unnamed = {"gone"}
    passes(r, GRACE_S)
    assert removed(r) == []


@pytest.mark.parametrize("step", ["login", "verified", "second_factor", "mailbox_password"])
def test_a_login_step_gives_every_account_the_grace_again(tmp_path: Path, step: str) -> None:
    r = booted(tmp_path)
    r.keeper.step()
    passes(r, GRACE_S - CHECK_S)
    r.bridge.logins = [LoginEvent("tfa")]
    if step == "login":
        r.keeper.login("alana", "pw")
    elif step == "verified":
        r.keeper.verified_login("pw")
    elif step == "second_factor":
        r.keeper.second_factor("1")
    else:
        r.keeper.mailbox_password("pw")
    passes(r, GRACE_S)
    assert removed(r) == []


def test_the_account_a_login_just_answered_has_the_whole_grace_to_be_stored(tmp_path: Path) -> None:
    """The login waited on Bridge longer than the grace, during which the checks ran."""
    r = booted(tmp_path)
    r.bridge.logins = [LoginEvent("finished", user_id="gone")]
    r.bridge.on_login = lambda: passes(r, GRACE_S - CHECK_S)
    assert r.keeper.login("alana", "pw")["step"] == "connected"
    passes(r, GRACE_S)
    assert removed(r) == []


def test_a_sign_out_bridge_refuses_is_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r = booted(tmp_path)
    asked: list[str] = []

    def refuse(user_id: str) -> None:
        asked.append(user_id)
        raise BridgeError("no")

    monkeypatch.setattr(r.bridge, "remove", refuse)
    r.keeper.step()
    passes(r, GRACE_S + CHECK_S)
    assert asked == ["gone", "gone"] and not r.keeper.stopped.is_set()
