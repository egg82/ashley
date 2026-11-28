"""The port to what her Discord bot can see of the servers it is in (`ashley.services`): the servers, and a server's text
channels, read over Discord's REST API with the bot's token in force (`token_in_force`). It changes nothing. Names are
the household's own data: callers log ids and counts, never a name."""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Literal

from ...services import Service

Reason = Literal["no_token", "refused", "not_found", "unreachable", "unexpected"]
"""Why a read failed: no bot token is set, or it cannot be read; Discord turned the token or the permission away (401,
403); no such server (404); no answer, a rate limit or a server error; an answer that is not what was asked for."""


class GuildsFailed(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


@dataclass(frozen=True)
class Named:
    """A server or a text channel: Discord's snowflake `id` and the `name` its owner gave it."""

    id: int
    name: str


class Guilds(Service):
    @classmethod
    def null(cls) -> "Guilds":
        return NullGuilds()

    @abstractmethod
    async def servers(self) -> list[Named]:
        """The servers the bot is in, in the order Discord lists them (up to 200). Raises GuildsFailed."""

    @abstractmethod
    async def channels(self, guild_id: int) -> list[Named]:
        """The server's text channels, in their order on the server. Raises GuildsFailed; `not_found` for a server the bot
        is not in."""


class NullGuilds(Guilds):
    async def servers(self) -> list[Named]:
        raise GuildsFailed("no_token")

    async def channels(self, guild_id: int) -> list[Named]:
        raise GuildsFailed("no_token")
