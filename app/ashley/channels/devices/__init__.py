"""The Devices service (`ashley.services`): which device a sign-in token belongs to, which devices are voice
satellites, and which are households' Discord servers. A device's token is issued once by
`python -m ashley.channels.devices add` and only its SHA-256 is stored, so a database read never yields a usable
token. Callers import only this module and `model`; the Postgres implementation lives beside it.

Tokens are never logged, nor their hashes; device ids are."""

from abc import abstractmethod

from ...services import Service
from ...conversations.model import Kind
from ..model import Audience, Capability, Device, DiscordServer, Listed, Medium, Satellite


class DevicesUnavailable(Exception):
    """The database could not be reached. Transient: the caller may retry."""


class Devices(Service):
    @classmethod
    def null(cls) -> "Devices":
        return NullDevices()

    @abstractmethod
    async def by_token(self, token: str) -> Device | None:
        """The device `token` signs in, None when it signs in none (unknown, revoked, or empty). Raises
        DevicesUnavailable."""

    @abstractmethod
    async def allow(self, device_id: int) -> bool:
        """Count one request by the device and say whether it is within its rate (`device_rate.json`), shared by every
        pod on either site. Over the rate it is False and still counted. Raises DevicesUnavailable."""

    @abstractmethod
    async def satellites(self) -> list[Satellite]:
        """Every unrevoked device with an ESPHome host, across all households, ordered by device id. One connection
        singleton holds them all, so it asks for all. Raises DevicesUnavailable."""

    @abstractmethod
    async def discord_servers(self) -> list[DiscordServer]:
        """Every unrevoked device with a Discord server, across households, ordered by device id. Raises
        DevicesUnavailable."""

    @abstractmethod
    async def of_household(self, household_id: int) -> list[Listed]:
        """The household's unrevoked devices, ordered by device id. Raises DevicesUnavailable."""

    async def add(self, household_id: int, name: str, place: str, audience: Audience, medium: Medium, kind: Kind,
                  remembers: bool = True, capabilities: frozenset[Capability] = frozenset()) -> tuple[Device, str]:
        """A new device and its token, shown here once and stored only as its SHA-256: the writer `devices add` and the
        Devices screen share. Raises UnknownHousehold, DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")

    async def revoke(self, device_id: int) -> bool:
        """Stop the device's token signing in; False when no unrevoked device has that id. Raises DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")

    async def set_satellite(self, device_id: int, host: str, room_speaker: str | None) -> bool:
        """Make the device a satellite at `host`, its reply on `room_speaker` or its own speaker when None; False when no
        unrevoked device has that id. Raises DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")

    async def set_controls(self, device_id: int, takes: bool) -> bool:
        """Say whether the device takes touch controls; False when no unrevoked device has that id. Raises
        DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")

    async def set_discord_server(self, device_id: int, guild_id: int, home_channel_id: int) -> bool:
        """Make the device a household's Discord server with its home channel; False when no unrevoked device has that
        id. Raises psycopg.errors.UniqueViolation when another unrevoked device already has that server,
        psycopg.errors.CheckViolation for a device that takes controls or is the house; DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")

    async def set_house(self, device_id: int) -> bool:
        """Make the device the household's Home Assistant, which may hand in wakes; False when no unrevoked device has
        that id. Raises psycopg.errors.CheckViolation for a satellite, a Discord server or a device that takes controls;
        DevicesUnavailable."""
        raise DevicesUnavailable("Devices is not wired")


class NullDevices(Devices):
    """Signs in nothing: what an unwired process sees. Raises DevicesUnavailable, so a missing registration is a 503
    rather than every device being told its token is wrong."""

    async def by_token(self, token: str) -> Device | None:
        raise DevicesUnavailable("Devices is not wired")

    async def allow(self, device_id: int) -> bool:
        raise DevicesUnavailable("Devices is not wired")

    async def satellites(self) -> list[Satellite]:
        raise DevicesUnavailable("Devices is not wired")

    async def discord_servers(self) -> list[DiscordServer]:
        raise DevicesUnavailable("Devices is not wired")

    async def of_household(self, household_id: int) -> list[Listed]:
        raise DevicesUnavailable("Devices is not wired")
