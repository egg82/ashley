"""The wire models of the two connection choices that live on a device: the Discord server and home channel, and the
house device (`ashley.api.connection_devices`). A Discord id is a snowflake, which a browser's number cannot hold, so it
travels as a string of digits."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def _fits_bigint(digits: str) -> str:
    if int(digits) > 2**63 - 1:
        raise ValueError("not a Discord id")
    return digits


Snowflake = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,18}$"), AfterValidator(_fits_bigint)]


class DiscordChoice(BaseModel):
    """What the household's Discord server device is set to: null for each of the two not yet chosen."""

    server_id: Snowflake | None
    home_channel_id: Snowflake | None


class DiscordPick(BaseModel):
    """`PUT /api/connections/{id}/discord`: the server and her home text channel in it."""

    model_config = ConfigDict(extra="forbid")

    server_id: Snowflake
    home_channel_id: Snowflake


class DiscordName(BaseModel):
    """A server or a text channel the bot sees: Discord's id and the name its owner gave it."""

    discord_id: Snowflake
    name: str


class DiscordNames(BaseModel):
    """What the bot sees now, in Discord's order. Never stored."""

    names: list[DiscordName]


class HouseDevicePick(BaseModel):
    """`PUT /api/connections/{id}/house-device`: the household's device that is its Home Assistant."""

    model_config = ConfigDict(extra="forbid")

    device_id: int = Field(ge=1)
