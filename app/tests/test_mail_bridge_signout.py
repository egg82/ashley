"""A Proton connection that goes takes its account out of Bridge: the keeper against the real app and record, with a
fake Bridge whose vault lists the accounts it holds, so what a later pod starts from can be read."""

import asyncio
import json
from collections.abc import Generator, Mapping
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from ashley import services
from ashley.connections.sealing import VERSION, Sealer
from ashley.db.database import Database
from ashley.mail.proton_bridge import ProtonBridge
from ashley.mail.proton_bridge_postgres import PostgresProtonBridge, token_sha256
from ashley.main import create_app
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from keeper import Config, Keeper
from keeper_app import AppClient
from keeper_files import VAULT
from keeper_link import UserInfo
from keeper_orphans import CHECK_S, GRACE_S
from mail_bridge_support import KEY, proton_connection
from mail_keeper_support import TOKEN, Clock, FakeBridge, FakeProcess


class VaultBridge(FakeBridge):
    def __init__(self, home: Path) -> None:
        super().__init__()
        self.home = home

    def save(self) -> None:
        (self.home / VAULT).write_text(json.dumps(sorted(self.users_held)))

    def remove(self, user_id: str) -> None:
        super().remove(user_id)
        self.save()


@pytest.fixture
def client(db_url: str) -> Generator[TestClient]:
    app = create_app(Settings(database_url=db_url, build_version="t"))
    with TestClient(app, base_url="https://ashley.test") as c:
        services.register(ProtonBridge, PostgresProtonBridge(services.get(Database), Sealer({VERSION: KEY})))
        yield c


def sql(url: str, statement: str, *args: object) -> None:
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(statement.encode(), args)


def pod(url: str, client: TestClient, home: Path, epoch: int) -> tuple[Keeper, VaultBridge, Clock]:
    """A keeper booted for `epoch`, holding what the record's vault lists."""
    sql(url, "UPDATE proton_bridge SET epoch = %s, site = 'birch', pod = 'p', token_sha256 = %s", epoch,
        token_sha256(TOKEN))

    def transport(method: str, address: str, headers: Mapping[str, str], body: bytes | None,
                  timeout: float) -> tuple[int, bytes]:
        parts = urlsplit(address)
        got = client.request(method, f"{parts.path}?{parts.query}", headers=dict(headers), content=body)
        return got.status_code, got.content

    home.mkdir()
    clock = Clock()
    bridge = VaultBridge(home)
    keeper = Keeper(Config(epoch, 5.0, 30.0, home), AppClient("https://ashley.test", epoch, TOKEN, 5.0, transport),
                    lambda argv: None, lambda: FakeProcess(bridge), clock, clock.sleep)
    keeper.boot()
    held: list[str] = json.loads((home / VAULT).read_text()) if (home / VAULT).exists() else []
    for user in held:
        bridge.users_held[user] = UserInfo(user, "connected", True, (), "pw")
    return keeper, bridge, clock


def run_for(keeper: Keeper, clock: Clock, seconds: float) -> None:
    for _ in range(int(seconds // CHECK_S) + 1):
        keeper.step()
        clock.now += CHECK_S


def test_a_removed_connection_leaves_the_vault_every_later_pod_starts_from(db_url: str, client: TestClient,
                                                                           tmp_path: Path) -> None:
    gone, stays, removed_person = (asyncio.run(proton_connection(db_url)) for _ in range(3))
    keeper, bridge, clock = pod(db_url, client, tmp_path / "first", 1)
    assert client.portal is not None
    for connection, user in ((gone, "u-gone"), (stays, "u-stays"), (removed_person, "u-removed")):
        client.portal.call(services.get(ProtonBridge).add_account, connection, user, ())
        bridge.users_held[user] = UserInfo(user, "connected", True, (), "pw")
    bridge.save()
    sql(db_url, "UPDATE people SET removed_at = now() WHERE id = (SELECT person_id FROM connections WHERE id = %s)",
        removed_person)
    sql(db_url, "DELETE FROM connections WHERE id = %s", gone)

    run_for(keeper, clock, GRACE_S)

    assert sorted(bridge.users_held) == ["u-removed", "u-stays"]
    _, later, _ = pod(db_url, client, tmp_path / "other-site", 2)
    assert sorted(later.users_held) == ["u-removed", "u-stays"]


def test_the_last_account_goes_too_and_a_record_that_cannot_be_read_takes_none(db_url: str, client: TestClient,
                                                                              tmp_path: Path) -> None:
    keeper, bridge, clock = pod(db_url, client, tmp_path / "first", 1)
    bridge.users_held["u-orphan"] = UserInfo("u-orphan", "connected", True, (), "pw")
    bridge.save()
    sql(db_url, "ALTER TABLE proton_bridge_accounts RENAME TO away")
    run_for(keeper, clock, GRACE_S * 2)
    assert list(bridge.users_held) == ["u-orphan"] and not keeper.stopped.is_set()
    sql(db_url, "ALTER TABLE away RENAME TO proton_bridge_accounts")
    run_for(keeper, clock, GRACE_S)
    assert bridge.users_held == {}
