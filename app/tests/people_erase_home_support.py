"""The household the erasure's tests run over: Ana, Ben and Cy, and Kim and Lee of another, each with rows everywhere
(`people_erase_support`). Ben was removed a moment more than the period ago."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import psycopg
import pytest
from admin_role_support import Deployment, deployment, set_admin
from ashley.db.database import Database
from ashley.people import admin
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template, scalar
from people_erase_rows_support import Marks, Row, Seeds, Tables, dump
from people_erase_support import opened, refused, seed
from removal_support import KEEP_DAYS


@dataclass(frozen=True)
class Home:
    people: Deployment
    before: Tables
    marks: Marks
    kims: Marks
    cys: Marks

    @property
    def url(self) -> str:
        return self.people.url

    @property
    def ben(self) -> int:
        return self.people.ben


def removed(url: str, person: int, ago: str) -> None:
    scalar(url, "UPDATE people SET removed_at = now() - %s::interval WHERE id = %s RETURNING id", (ago, person))


def row_of(url: str, table: str, where: str, value: object) -> Row:
    return scalar(url, f"SELECT to_jsonb(t) FROM {table} t WHERE {where} = %s", (value,))


@pytest.fixture
def home(db_url: str) -> Home:
    found = deployment(db_url)
    set_admin(db_url, found.ana)
    set_admin(db_url, found.ben)
    with psycopg.connect(db_url) as conn:
        lee = admin.add_person(conn, found.other, "Lee")
        conn.execute("UPDATE people SET quiet_from = 22, quiet_to = 7, quiet_timezone = 'UTC'")
        seeds = Seeds(conn)
        seed(seeds, found.first, found.ben, found.cy, one_each=True)
        seed(seeds, found.first, found.cy, found.ben, one_each=False)
        seed(seeds, found.other, found.kim, lee, one_each=True)
        for person, name in ((found.ben, "ben"), (found.kim, "kim")):
            refused(seeds, person, "oidc", f"sub-{name}", name)
    removed(db_url, found.ben, f"{KEEP_DAYS} days")
    for person in (found.ben, found.kim):
        seeds.marks[person].gone.append(("accounts", row_of(db_url, "accounts", "external_id",
                                                            f"sub-{'ben' if person == found.ben else 'kim'}")))
    seeds.marks[found.ben].ends.append(row_of(db_url, "people", "id", found.ben))
    return Home(found, dump(db_url), seeds.marks[found.ben], seeds.marks[found.kim], seeds.marks[found.cy])


def over[T](url: str, call: Callable[[Database], Awaitable[T]]) -> T:
    async def scenario() -> T:
        async with opened(url) as database:
            return await call(database)
    return asyncio.run(asyncio.wait_for(scenario(), 25))


def erased(url: str, person: int) -> bool:
    return bool(scalar(url, "SELECT erased_at IS NOT NULL FROM people WHERE id = %s", (person,)))


def unmarked(url: str, *people: int) -> Tables:
    """Every table, with the marks of each person's finished erasure taken off."""
    for person in people:
        assert erased(url, person)
        scalar(url, "UPDATE people SET erasing_at = NULL, erased_at = NULL WHERE id = %s RETURNING id", (person,))
    return dump(url)
