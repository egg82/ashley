"""Helpers for the blind admin-forms suite (an admin forgets another person's voiceprints or maps their Discord
account). Two households, A and B in `home` and C in `other`, each signed in; `make_admin` raises a person to admin.
The contract is `openapi.json`, the route docstrings, `ashley.api.admin_gate` and the `Voices.forget` and
`Accounts.link` docstrings."""

import asyncio
from typing import Any

import psycopg
from ashley.people.postgres import PostgresPeople
from conversations_support import scalar
from discord_link_contract_support import WRITE, Web
from memory_support import pool

VOICE = "/api/memory/voice"
DISCORD = "/api/accounts/discord"
ID_A = "123456789012345678"
ID_B = "223456789012345678"


def make_admin(url: str, person: int) -> None:
    """Admin by the row and by every live session of theirs, so the answer does not depend on which one is read."""
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(b"UPDATE people SET admin = true WHERE id = %s", (person,))
        conn.execute(b"UPDATE sessions SET admin = true WHERE account_id IN "
                     b"(SELECT id FROM accounts WHERE person_id = %s)", (person,))


def enrol(url: str, household: int, person: int, device: int, vector: str = "[1,0]") -> None:
    scalar(url, "INSERT INTO voiceprints (household_id, person_id, model, vector, device_id) "
                "VALUES (%s, %s, 'titanet', %s::vector, %s) RETURNING id", (household, person, vector, device))


def prints(url: str, person: int) -> int:
    return int(scalar(url, "SELECT count(*) FROM voiceprints WHERE person_id = %s", (person,)))


def resolve(url: str, external_id: str) -> int | None:
    """The person a Discord sender is, through the path that resolves a sender (`People.person_for`)."""
    async def run() -> int | None:
        async with pool(url) as db:
            found = await PostgresPeople(db).person_for("discord", external_id)
            return None if found is None else found.id
    return asyncio.run(run())


def map_discord(w: Web, name: str | None, person: int, discord_id: Any, headers: dict[str, str] | None = None) -> Any:
    return w.call(name, "POST", f"{DISCORD}/{person}", WRITE if headers is None else headers,
                  json={"discord_id": discord_id})


def forget_of(w: Web, name: str | None, person: int, headers: dict[str, str] | None = None) -> Any:
    return w.call(name, "DELETE", f"{VOICE}/{person}", WRITE if headers is None else headers)
