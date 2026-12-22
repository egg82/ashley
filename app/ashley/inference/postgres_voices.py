"""A household's chosen voice read from Postgres, table `household_voices`. Contract: `voices`."""

from collections.abc import Generator
from contextlib import contextmanager

import psycopg

from ..db.database import Database, DatabaseUnavailable
from .speech import Voice
from .voices import HouseholdVoices, VoiceChoice, VoicesUnavailable


@contextmanager
def translated() -> Generator[None]:
    """A database out of reach as VoicesUnavailable."""
    try:
        yield
    except DatabaseUnavailable as e:
        raise VoicesUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise VoicesUnavailable("database unreachable") from e


class PostgresHouseholdVoices(HouseholdVoices):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def of_household(self, household_id: int) -> VoiceChoice | None:
        with translated():
            async with self._database.connection() as conn:
                row = await (await conn.execute(
                    "SELECT provider, voice_id, name FROM household_voices WHERE household_id = %s",
                    (household_id,))).fetchone()
        return None if row is None else VoiceChoice(row[0], Voice(row[1], row[2]))
