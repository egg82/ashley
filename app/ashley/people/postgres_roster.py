"""The roster in Postgres: the insert `python -m ashley.people add-person` runs (`admin.ADD_PERSON`)."""

import logging

from .. import logs
from ..db.database import Database
from .admin import ADD_PERSON
from .model import Person
from .postgres import translated
from .roster import Roster

log = logging.getLogger("ashley.people")


class PostgresRoster(Roster):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, household_id: int, name: str, by: int) -> Person | None:
        with translated():
            async with self._database.connection() as conn:
                row = await (await conn.execute(ADD_PERSON, (name, household_id))).fetchone()
        if row is None:
            return None
        logs.info(log, "people.person_added", household=household_id, person=row[0], by=by)
        return Person(row[0], household_id, name)
