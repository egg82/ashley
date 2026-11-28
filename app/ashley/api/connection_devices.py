"""The two connection choices that live on a device, each an admin's, each calling the writer `python -m
ashley.channels.devices` calls (`devices discord`, `devices house`), so the screen and the command are one path.

The Discord connection's server and home channel are picked from what the bot sees (`ashley.channels.discord.guilds`),
read now and never stored: `GET /api/connections/{id}/discord` says what the household's server device is set to,
`.../discord/servers` and `.../discord/channels?server=` list what the bot sees, `PUT .../discord` sets both, adding the
household's server device when it has none. `PUT /api/connections/{id}/house-device` makes one of the household's plain
devices its Home Assistant, on a connection whose kind serves the house port. A connection the person does not see, or of
another kind, is 404. When Discord cannot be asked the answer is 503, never an empty list.

Logs carry connection, household, person and device ids, a count and a failure's reason; never a server or channel name."""

import logging
from typing import Annotated, Any, Literal

import psycopg
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from .. import logs, services
from ..channels.devices import Devices, DevicesUnavailable
from ..channels.discord.guilds import Guilds, GuildsFailed, Named
from ..channels.discord.token_kind import NAME as DISCORD
from ..connections.connections import Connections, ConnectionsUnavailable
from ..connections.kinds import ConnectionKind, ConnectionKinds
from ..connections.model import Connection
from ..signin.model import SignedIn
from .admin_gate import ADMIN_ONLY, Admin
from .connection_device_models import (DiscordChoice, DiscordName, DiscordNames, DiscordPick, HouseDevicePick,
                                       Snowflake)
from .models import ErrorResponse

router = APIRouter()
log = logging.getLogger("ashley.api")
_BASE: dict[int | str, dict[str, Any]] = {
    **ADMIN_ONLY,
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    404: {"model": ErrorResponse, "description": "`not_found`: no such connection, or none of the right kind the person "
          "can see; for the channels, a server the bot is not in"},
    422: {"model": ErrorResponse, "description": "a body or parameter outside its schema gets FastAPI's own validation "
          "error, which is not this schema"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the database could not be reached, or Discord could "
          "not be asked (no bot token, the token turned away, no answer)"}}
_REFUSED: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorResponse, "description": "`refused`: not a server and channel the bot sees, a server another "
          "device already is, or a device that cannot be that"}}
_WHY = {"no_token": "no Discord bot token is set", "refused": "Discord turned the bot's token away",
        "unreachable": "Discord did not answer in time", "unexpected": "Discord's answer was not what was asked for",
        "not_found": "the bot is not in that server"}


def _error(status: int, code: Literal["not_found", "unavailable", "refused"], detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorResponse(code=code, detail=detail).model_dump())


def _unavailable() -> JSONResponse:
    return _error(503, "unavailable", "this is unavailable right now; try again shortly")


def _not_found() -> JSONResponse:
    return _error(404, "not_found", "there is no such connection")


async def _held(signed_in: SignedIn, connection_id: int, serves: Any) -> Connection | None:
    """The connection `connection_id` when the person sees it and its kind passes `serves`. Raises ConnectionsUnavailable."""
    person = signed_in.person
    held = next((c for c in await services.get(Connections).of_household(person.household_id, person.id)
                 if c.id == connection_id), None)
    kind = None if held is None else services.get(ConnectionKinds).get(held.kind)
    return held if held is not None and kind is not None and serves(held, kind) else None


def _is_discord(connection: Connection, kind: ConnectionKind) -> bool:
    return connection.kind == DISCORD


def _is_house(connection: Connection, kind: ConnectionKind) -> bool:
    return "house" in kind.ports and not kind.deployment and connection.person_id is None


def _named(found: list[Named]) -> DiscordNames:
    return DiscordNames(names=[DiscordName(discord_id=str(n.id), name=n.name) for n in found])


def _unread(signed_in: SignedIn, connection_id: int, e: GuildsFailed) -> JSONResponse:
    logs.warning(log, "connections.discord.unread", household=signed_in.person.household_id, connection=connection_id,
                 why=e.reason)
    if e.reason == "not_found":
        return _error(404, "not_found", _WHY[e.reason])
    return _error(503, "unavailable", _WHY[e.reason])


async def _mine(household_id: int) -> tuple[int, int, int] | None:
    """(device id, server id, home channel id) of the household's first Discord server device. Raises DevicesUnavailable."""
    found = [s for s in await services.get(Devices).discord_servers() if s.device.household_id == household_id]
    return None if not found else (found[0].device.id, found[0].guild_id, found[0].home_channel_id)


@router.get("/api/connections/{connection_id}/discord", response_model=DiscordChoice, responses=_BASE)
async def read_discord(signed_in: Admin, connection_id: int) -> DiscordChoice | JSONResponse:
    """200 `DiscordChoice`, both null before one is chosen; 401 `unauthorized`; 403 `admin_only`; 404 `not_found`; 503
    `unavailable`."""
    try:
        if await _held(signed_in, connection_id, _is_discord) is None:
            return _not_found()
        mine = await _mine(signed_in.person.household_id)
    except (ConnectionsUnavailable, DevicesUnavailable):
        return _unavailable()
    return DiscordChoice(server_id=None if mine is None else str(mine[1]),
                         home_channel_id=None if mine is None else str(mine[2]))


@router.get("/api/connections/{connection_id}/discord/servers", response_model=DiscordNames, responses=_BASE)
async def discord_servers(signed_in: Admin, connection_id: int) -> DiscordNames | JSONResponse:
    """200 `DiscordNames`, the servers the bot is in, read now; 401 `unauthorized`; 403 `admin_only`; 404 `not_found`; 503
    `unavailable`, also when Discord could not be asked."""
    try:
        if await _held(signed_in, connection_id, _is_discord) is None:
            return _not_found()
        found = await services.get(Guilds).servers()
    except ConnectionsUnavailable:
        return _unavailable()
    except GuildsFailed as e:
        return _unread(signed_in, connection_id, e)
    logs.info(log, "connections.discord.servers", household=signed_in.person.household_id, connection=connection_id,
              count=len(found))
    return _named(found)


@router.get("/api/connections/{connection_id}/discord/channels", response_model=DiscordNames, responses=_BASE)
async def discord_channels(signed_in: Admin, connection_id: int,
                           server: Annotated[Snowflake, Query()]) -> DiscordNames | JSONResponse:
    """200 `DiscordNames`, the server's text channels, read now; 401 `unauthorized`; 403 `admin_only`; 404 `not_found`, also
    for a server the bot is not in; 422 FastAPI's validation error; 503 `unavailable`, also when Discord could not be
    asked."""
    try:
        if await _held(signed_in, connection_id, _is_discord) is None:
            return _not_found()
        found = await services.get(Guilds).channels(int(server))
    except ConnectionsUnavailable:
        return _unavailable()
    except GuildsFailed as e:
        return _unread(signed_in, connection_id, e)
    logs.info(log, "connections.discord.channels", household=signed_in.person.household_id, connection=connection_id,
              count=len(found))
    return _named(found)


async def _sees(server: int, channel: int) -> bool:
    """Whether the bot is in `server` and it has the text channel `channel`. Raises GuildsFailed."""
    if server not in {s.id for s in await services.get(Guilds).servers()}:
        return False
    return channel in {c.id for c in await services.get(Guilds).channels(server)}


async def _held_elsewhere(server: int, household_id: int) -> bool:
    """Whether another household's device already is `server`, asked before a server device is added so a refused pick
    leaves none behind. Raises DevicesUnavailable."""
    return any(s.guild_id == server and s.device.household_id != household_id
               for s in await services.get(Devices).discord_servers())


async def _server_device(household_id: int) -> int | None:
    """The household's Discord server device, a new one when it has none. Raises DevicesUnavailable."""
    mine = await _mine(household_id)
    if mine is not None:
        return mine[0]
    device, _ = await services.get(Devices).add(household_id, "Discord", "Discord", "household", "text", "chat")
    return device.id


@router.put("/api/connections/{connection_id}/discord", response_model=DiscordChoice, responses={**_BASE, **_REFUSED})
async def put_discord(signed_in: Admin, connection_id: int, body: DiscordPick) -> DiscordChoice | JSONResponse:
    """200 `DiscordChoice` as stored; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`; 409 `refused`
    for a server and channel the bot does not see, a server another device already is, or a device that cannot be one;
    422 FastAPI's validation error; 503 `unavailable`, also when Discord could not be asked."""
    person = signed_in.person
    server, channel = int(body.server_id), int(body.home_channel_id)
    try:
        if await _held(signed_in, connection_id, _is_discord) is None:
            return _not_found()
        if not await _sees(server, channel):
            return _error(409, "refused", "that is not a server and text channel the bot sees")
        if await _held_elsewhere(server, person.household_id):
            return _error(409, "refused", "another household already has that server")
        device = await _server_device(person.household_id)
        assert device is not None
        if not await _set_server(device, server, channel):
            return _error(409, "refused", "another household already has that server")
    except (ConnectionsUnavailable, DevicesUnavailable):
        return _unavailable()
    except GuildsFailed as e:
        return _unread(signed_in, connection_id, e)
    logs.info(log, "connections.discord.set", household=person.household_id, person=person.id, connection=connection_id,
              device=device)
    return DiscordChoice(server_id=body.server_id, home_channel_id=body.home_channel_id)


async def _set_server(device_id: int, server: int, channel: int) -> bool:
    """False when another unrevoked device already has the server. Raises DevicesUnavailable."""
    try:
        return await services.get(Devices).set_discord_server(device_id, server, channel)
    except psycopg.errors.UniqueViolation:
        return False


@router.put("/api/connections/{connection_id}/house-device", response_model=HouseDevicePick,
            responses={**_BASE, **_REFUSED})
async def put_house_device(signed_in: Admin, connection_id: int, body: HouseDevicePick) -> HouseDevicePick | JSONResponse:
    """200 `HouseDevicePick` as stored; 401 `unauthorized`; 403 `admin_only` or `forbidden`; 404 `not_found`, also for a
    device the household does not have; 409 `refused` for a satellite, a Discord server or a device that takes controls;
    422 FastAPI's validation error; 503 `unavailable`."""
    person = signed_in.person
    try:
        if await _held(signed_in, connection_id, _is_house) is None:
            return _not_found()
        found = next((d for d in await services.get(Devices).of_household(person.household_id)
                      if d.device.id == body.device_id), None)
        if found is None:
            return _error(404, "not_found", "the household has no such device")
        if found.form not in ("other", "house") or found.takes_controls:
            return _error(409, "refused", "a satellite, a Discord server or a touch screen cannot be the house")
        await services.get(Devices).set_house(body.device_id)
    except (ConnectionsUnavailable, DevicesUnavailable):
        return _unavailable()
    except psycopg.errors.CheckViolation:
        return _error(409, "refused", "a satellite, a Discord server or a touch screen cannot be the house")
    logs.info(log, "connections.house_device.set", household=person.household_id, person=person.id,
              connection=connection_id, device=body.device_id)
    return HouseDevicePick(device_id=body.device_id)
