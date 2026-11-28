"""`Guilds` over Discord's REST API with `Authorization: Bot <token>`: `GET /users/@me/guilds` and
`GET /guilds/<id>/channels`. The token is asked for on each read and never logged."""

from collections.abc import Awaitable, Callable
from typing import Any

import httpx2
from pydantic import TypeAdapter, ValidationError

from ...connections.connections import ConnectionsUnavailable
from ...tools.discord_posts_http import API
from .guilds import Guilds, GuildsFailed, Named

TEXT = 0
"""Discord's channel type for a text channel."""
_ROWS = TypeAdapter(list[dict[str, Any]])


class HttpGuilds(Guilds):
    """`token` gives the bot's token, empty when there is none. `api` is Discord's REST root."""

    def __init__(self, token: Callable[[], Awaitable[str]], http: httpx2.AsyncClient, api: str = API) -> None:
        self._token = token
        self._http = http
        self._api = api

    async def servers(self) -> list[Named]:
        return _named(await self._get("/users/@me/guilds", {"limit": 200}))

    async def channels(self, guild_id: int) -> list[Named]:
        rows = await self._get(f"/guilds/{guild_id}/channels", {})
        return _named([r for r in rows if r.get("type") == TEXT], key=lambda r: (_position(r), int(r["id"])))

    async def _get(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            token = await self._token()
        except ConnectionsUnavailable as e:
            raise GuildsFailed("no_token") from e
        if not token:
            raise GuildsFailed("no_token")
        try:
            got = await self._http.get(f"{self._api}{path}", params=params, headers={"Authorization": f"Bot {token}"})
        except httpx2.HTTPError as e:
            raise GuildsFailed("unreachable") from e
        if got.status_code in (401, 403):
            raise GuildsFailed("refused")
        if got.status_code == 404:
            raise GuildsFailed("not_found")
        if got.status_code == 429 or got.status_code >= 500:
            raise GuildsFailed("unreachable")
        if got.status_code != 200:
            raise GuildsFailed("unexpected")
        try:
            return _ROWS.validate_json(got.content)
        except ValidationError as e:
            raise GuildsFailed("unexpected") from e


def _position(row: dict[str, Any]) -> int:
    position = row.get("position")
    return position if isinstance(position, int) else 0


def _named(rows: list[dict[str, Any]], key: Callable[[dict[str, Any]], Any] | None = None) -> list[Named]:
    try:
        return [Named(int(r["id"]), str(r["name"])) for r in (sorted(rows, key=key) if key else rows)]
    except (KeyError, ValueError, TypeError) as e:
        raise GuildsFailed("unexpected") from e
