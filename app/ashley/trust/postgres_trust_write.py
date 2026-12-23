"""TrustWriter in Postgres. One transaction per write: the scope's revision row is made if missing and locked, the
version compared, the loosening checked, its rows replaced, a log row written per changed kind and the log pruned."""

import logging
from collections.abc import Collection, Mapping

from .. import logs
from ..db.database import Database
from ..db.removed import not_removed
from .kinds import Kinds, Value, load
from .postgres import OWNER, args_of, translated, value_of
from .scope import Scope
from .trust import StoredTrust, TrustUnavailable
from .trust_write import RETAIN_DAYS, NotAllowed, TrustWriter, VersionConflict

log = logging.getLogger("ashley.trust")

PERSON = "SELECT 1 FROM people WHERE id = %(person)s AND household_id = %(household)s AND removed_at IS NULL FOR KEY SHARE"
CONNECTION = ("SELECT 1 FROM connections WHERE id = %(connection)s AND household_id = %(household)s "
              f"AND {not_removed('person_id')} FOR KEY SHARE")
MADE = ("INSERT INTO trust_revisions (household_id, person_id, connection_id, version) "
        "VALUES (%(household)s, %(person)s, %(connection)s, 0) ON CONFLICT DO NOTHING")
LOCK = f"SELECT version FROM trust_revisions WHERE {OWNER} FOR UPDATE"
CURRENT = f"SELECT kind, value FROM trust_settings WHERE {OWNER}"
CLEAR = f"DELETE FROM trust_settings WHERE {OWNER}"
INSERT = ("INSERT INTO trust_settings (household_id, person_id, connection_id, kind, value) "
          "VALUES (%(household)s, %(person)s, %(connection)s, %(kind)s, %(value)s)")
BUMP = ("UPDATE trust_revisions SET version = version + 1, updated_at = now() "
        f"WHERE {OWNER} RETURNING version, updated_at")
LOGGED = ("INSERT INTO trust_settings_log (household_id, person_id, connection_id, changed_by, kind, before, after) "
          "VALUES (%(household)s, %(person)s, %(connection)s, %(by)s, %(kind)s, %(before)s, %(after)s)")
PRUNE = "DELETE FROM trust_settings_log WHERE changed_at < now() - make_interval(days => %(days)s)"


class PostgresTrustWriter(TrustWriter):
    def __init__(self, database: Database, kinds: Kinds | None = None) -> None:
        self._database = database
        self._kinds = kinds or load()

    def _loosened(self, before: Mapping[str, Value], kept: Mapping[str, Value]) -> tuple[str, ...]:
        was, now = self._kinds.effective(before), self._kinds.effective(kept)
        return tuple(sorted(k for k in was if was[k] == "offer" and now[k] == "act"))

    async def put(self, scope: Scope, version: int, chosen: Mapping[str, Value], *, by: int,
                  ports: Collection[str] | None, may_loosen: bool) -> StoredTrust:
        kept = self._kinds.checked(chosen, ports)
        args = args_of(scope)
        owner = CONNECTION if scope.connection_id is not None else PERSON
        with translated():
            async with self._database.connection() as conn:
                if await (await conn.execute(owner, args)).fetchone() is None:
                    raise TrustUnavailable("no such person or connection in the household")
                await conn.execute(MADE, args)
                held = await (await conn.execute(LOCK, args)).fetchone()
                assert held is not None
                if held[0] != version:
                    raise VersionConflict
                before: dict[str, Value] = {r[0]: value_of(r[1]) for r in await (await conn.execute(CURRENT, args)).fetchall()}
                loosened = self._loosened(before, kept)
                if loosened and not may_loosen:
                    raise NotAllowed(loosened)
                await conn.execute(CLEAR, args)
                for kind, value in sorted(kept.items()):
                    await conn.execute(INSERT, {**args, "kind": kind, "value": value})
                row = await (await conn.execute(BUMP, args)).fetchone()
                changed = sorted(k for k in before.keys() | kept.keys() if before.get(k) != kept.get(k))
                for kind in changed:
                    await conn.execute(LOGGED, {**args, "by": by, "kind": kind, "before": before.get(kind),
                                                "after": kept.get(kind)})
                await conn.execute(PRUNE, {"days": RETAIN_DAYS})
        assert row is not None
        logs.info(log, "trust.changed", household=scope.household_id, person=scope.person_id,
                  connection=scope.connection_id, by=by, kinds=len(changed), changed=",".join(changed), version=row[0])
        return StoredTrust(row[0], kept, row[1])
