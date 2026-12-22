"""A household's chosen voice written in Postgres, table `household_voices`: one upsert or delete per write. Contract:
`voice_choice_write`."""

import logging

from .. import logs
from ..db.database import Database
from .postgres_voices import translated
from .voice_choice_write import VoiceChoiceWriter
from .voices import VoiceChoice

log = logging.getLogger("ashley.inference")
_PUT = (
    "INSERT INTO household_voices (household_id, provider, voice_id, name, person_id) VALUES (%s, %s, %s, %s, %s) "
    "ON CONFLICT (household_id) DO UPDATE SET provider = excluded.provider, voice_id = excluded.voice_id, "
    "name = excluded.name, person_id = excluded.person_id, set_at = now()")


class PostgresVoiceChoiceWriter(VoiceChoiceWriter):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def put(self, household_id: int, person_id: int, choice: VoiceChoice | None) -> None:
        with translated():
            async with self._database.connection() as conn:
                if choice is None:
                    await conn.execute("DELETE FROM household_voices WHERE household_id = %s", (household_id,))
                else:
                    await conn.execute(_PUT, (household_id, choice.provider, choice.voice.id, choice.voice.name,
                                              person_id))
        logs.info(log, "inference.voice_set", household=household_id, person=person_id,
                  outcome="cleared" if choice is None else "set", provider=choice and choice.provider,
                  voice=choice and choice.voice.id)
