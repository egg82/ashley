"""VoiceFocus in Postgres, table `voice_focus`: one row per person, timed by the database's clock."""

import psycopg

from ..db.database import Database, DatabaseUnavailable
from .model import Owner
from .voice_focus import VoiceFocus, VoiceFocusUnavailable

_RENEW = ("UPDATE voice_focus f SET renewed_at = clock_timestamp() FROM benches b "
          "WHERE f.household_id = %s AND f.person_id = %s AND b.id = f.bench_id AND b.closed_at IS NULL "
          "AND f.renewed_at > clock_timestamp() - make_interval(secs => %s) RETURNING f.bench_id")
_HOLD = ("INSERT INTO voice_focus (household_id, person_id, bench_id) "
         "SELECT household_id, owner_id, id FROM benches WHERE id = %s AND household_id = %s AND owner_id = %s "
         "ON CONFLICT (household_id, person_id) DO UPDATE SET bench_id = excluded.bench_id, "
         "renewed_at = clock_timestamp() RETURNING bench_id")
_END = "DELETE FROM voice_focus WHERE household_id = %s AND person_id = %s RETURNING bench_id"


class PostgresVoiceFocus(VoiceFocus):
    def __init__(self, database: Database, quiet_s: float) -> None:
        self._database = database
        self._quiet_s = quiet_s

    async def held(self, owner: Owner) -> int | None:
        try:
            async with self._database.connection() as conn:
                row = await (await conn.execute(_RENEW, (owner.household_id, owner.person_id, self._quiet_s))).fetchone()
                if row is None:
                    await conn.execute(_END, (owner.household_id, owner.person_id))
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise VoiceFocusUnavailable("database unreachable") from e
        return None if row is None else int(row[0])

    async def hold(self, owner: Owner, bench_id: int) -> bool:
        try:
            async with self._database.connection() as conn:
                row = await (await conn.execute(_HOLD, (bench_id, owner.household_id, owner.person_id))).fetchone()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise VoiceFocusUnavailable("database unreachable") from e
        return row is not None

    async def end(self, owner: Owner) -> bool:
        try:
            async with self._database.connection() as conn:
                row = await (await conn.execute(_END, (owner.household_id, owner.person_id))).fetchone()
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise VoiceFocusUnavailable("database unreachable") from e
        return row is not None
