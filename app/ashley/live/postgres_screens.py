"""Open screens in Postgres, table `live_screens`."""

import logging
from datetime import datetime
from typing import Any, Literal, LiteralString

import psycopg

from .. import logs
from ..db.database import Database, DatabaseUnavailable
from ..db.removed import not_removed
from .screens import OpenScreen, ScreenFeed, Screens, ScreensUnavailable

log = logging.getLogger("ashley.live.screens")

LEFT_BEHIND_S = 86400
"""How long a row survives with no heartbeat before the next opening in its household removes it. A closed screen still showing a feed is kept, its last heartbeat moved back by half of that: no longer
open to anything that asks who is looking, still there for the same token's next stream to carry the feed over."""


class PostgresScreens(Screens):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def opened(self, household_id: int, person_id: int, token: str | None = None) -> int:
        await self._prune(household_id)
        return await self._insert("person_id", household_id, person_id, token)

    async def device_opened(self, household_id: int, device_id: int, token: str | None = None) -> int:
        await self._prune(household_id)
        return await self._insert("device_id", household_id, device_id, token)

    async def person_visible(self, person_id: int, token: str, visible: bool, bench_chat: int | None = None) -> None:
        await self._run("UPDATE live_screens SET visible = %s, bench_chat = %s WHERE person_id = %s AND token = %s::uuid",
                        (visible, bench_chat, person_id, token))

    async def device_visible(self, device_id: int, token: str, visible: bool) -> None:
        await self._run("UPDATE live_screens SET visible = %s WHERE device_id = %s AND token = %s::uuid",
                        (visible, device_id, token))

    async def open_screens(self, household_id: int, within_s: float) -> tuple[OpenScreen, ...]:
        rows = await self._run("SELECT person_id, device_id, visible, bench_chat FROM live_screens WHERE household_id = %s "
                               f"AND seen_at > now() - make_interval(secs => %s) AND {not_removed('person_id')} ORDER BY id", (household_id, within_s))
        return tuple(OpenScreen(row[0], row[1], row[2], row[3]) for row in rows)

    async def show_feed(self, household_id: int, camera_id: str, until: datetime, people: tuple[int, ...],
                        devices: tuple[int, ...], within_s: float, cause: str | None = None,
                        at: datetime | None = None, picture: bool = False, recording: str | None = None) -> int:
        shown = await self._run(
            "UPDATE live_screens SET feed_camera = %s, feed_picture = %s, feed_recording = %s, feed_until = %s, "
            "feed_cause = %s, feed_at = %s "
            "WHERE household_id = %s AND visible "
            "AND seen_at > now() - make_interval(secs => %s) AND (person_id = ANY(%s) OR device_id = ANY(%s)) "
            "RETURNING id", (None if picture else camera_id, camera_id if picture else None, recording, until, cause, at,
                             household_id, within_s, list(people), list(devices)))
        return len(shown)

    async def feed_of(self, token: str, now: datetime, person_id: int | None = None,
                      device_id: int | None = None) -> ScreenFeed | None:
        found = await self._run(
            "SELECT coalesce(feed_camera, feed_picture), feed_until, feed_cause, feed_at, feed_camera IS NULL, "
            "feed_recording FROM live_screens WHERE token = %s::uuid "
            f"AND (person_id = %s OR device_id = %s) AND {not_removed('person_id')} ORDER BY id DESC LIMIT 1", (token, person_id, device_id))
        if not found or found[0][0] is None or found[0][1] <= now:
            return None
        return ScreenFeed(*found[0])

    async def dismiss_feed(self, token: str, person_id: int | None = None, device_id: int | None = None) -> None:
        await self._run(f"UPDATE live_screens SET {_NO_FEED} "
                        "WHERE (token = %s::uuid AND device_id = %s) OR (person_id = %s AND EXISTS ("
                        "SELECT 1 FROM live_screens WHERE token = %s::uuid AND person_id = %s))",
                        (token, device_id, person_id, token, person_id))

    async def clear_feed(self, household_id: int) -> int:
        cleared = await self._run(f"UPDATE live_screens SET {_NO_FEED} "
                                  "WHERE household_id = %s AND feed_until IS NOT NULL RETURNING id", (household_id,))
        return len(cleared)

    async def beat(self, screen_id: int) -> None:
        await self._run("UPDATE live_screens SET seen_at = now() WHERE id = %s", (screen_id,))

    async def closed(self, screen_id: int) -> None:
        await self._run("DELETE FROM live_screens WHERE id = %s AND (feed_until IS NULL OR feed_until <= now())",
                        (screen_id,))
        await self._run("UPDATE live_screens SET seen_at = now() - make_interval(secs => %s) WHERE id = %s",
                        (LEFT_BEHIND_S // 2, screen_id))

    async def looking(self, person_id: int, within_s: float) -> bool:
        found = await self._run("SELECT EXISTS (SELECT 1 FROM live_screens WHERE person_id = %s "
                                "AND seen_at > now() - make_interval(secs => %s))", (person_id, within_s))
        return bool(found[0][0])

    async def _prune(self, household_id: int) -> None:
        await self._run("DELETE FROM live_screens WHERE household_id = %s AND seen_at < now() - make_interval(secs => %s)",
                        (household_id, LEFT_BEHIND_S))

    async def _insert(self, owner: Literal["person_id", "device_id"], household_id: int, owner_id: int,
                      token: str | None) -> int:
        query: LiteralString = (_INSERT_PERSON if owner == "person_id" else _INSERT_DEVICE)
        made = await self._run(query, (household_id, owner_id, token, token, owner_id))
        if made[0][1] is not None:
            logs.info(log, "screen.feed_carried", screen_id=made[0][0], camera_id=made[0][1])
        return int(made[0][0])

    async def _run(self, query: LiteralString, params: tuple[Any, ...]) -> list[tuple[Any, ...]]:
        try:
            async with self._database.connection() as conn:
                cur = await conn.execute(query, params)
                return await cur.fetchall() if cur.description is not None else []
        except (DatabaseUnavailable, psycopg.Error) as e:
            raise ScreensUnavailable("database unavailable") from e


_NO_FEED: LiteralString = ("feed_camera = NULL, feed_picture = NULL, feed_recording = NULL, feed_until = NULL, "
                           "feed_cause = NULL, feed_at = NULL")

_INSERT_PERSON: LiteralString = (
    "INSERT INTO live_screens (household_id, person_id, token, feed_camera, feed_picture, feed_recording, feed_until, "
    "feed_cause, feed_at) "
    "SELECT %s, %s, %s::uuid, k.feed_camera, k.feed_picture, k.feed_recording, k.feed_until, k.feed_cause, k.feed_at "
    "FROM (SELECT 1) AS one LEFT JOIN LATERAL ("
    "SELECT feed_camera, feed_picture, feed_recording, feed_until, feed_cause, feed_at FROM live_screens "
    "WHERE token = %s::uuid AND person_id = %s AND feed_until > now() ORDER BY id DESC LIMIT 1) k ON true "
    "RETURNING id, coalesce(feed_camera, feed_picture)")
_INSERT_DEVICE: LiteralString = _INSERT_PERSON.replace("person_id", "device_id")
