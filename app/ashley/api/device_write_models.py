"""The wire shapes of changing a device: adding one, its satellite settings, its touch controls capability."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from .models import ListedDevice

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Speaker = Annotated[str, StringConstraints(pattern=r"^media_player\.[a-z0-9_]+$", max_length=255)]


class AddDeviceRequest(BaseModel):
    """A device to sign in, shared by the household or by whoever is there. `kind` is the conversation it opens;
    `takes_controls` is only for a text screen; `remembered` false keeps its conversations out of memory."""

    model_config = ConfigDict(extra="forbid")

    name: Text
    place: Text
    audience: Literal["household", "present"]
    medium: Literal["spoken", "text"]
    kind: Literal["command", "chat", "brainstorm"]
    takes_controls: bool = False
    remembered: bool = True

    @model_validator(mode="after")
    def _controls_need_text(self) -> Self:
        if self.takes_controls and self.medium != "text":
            raise ValueError("only a text screen takes controls")
        return self


class AddedDevice(BaseModel):
    """The new device as listed and its `token`, which is shown here once: only its SHA-256 is stored, so a lost token means
    revoking the device and adding another."""

    listed: ListedDevice
    token: str


class SatelliteSettings(BaseModel):
    """Where a spoken device is reached and where its reply plays: `host` its ESPHome host name or IP, null while it has
    none; `room_speaker` a Home Assistant `media_player` entity id, null for its own speaker."""

    host: str | None
    room_speaker: str | None


class SatelliteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    room_speaker: Speaker | None = None


class ControlsCapability(BaseModel):
    """Whether a text screen shows touch controls."""

    model_config = ConfigDict(extra="forbid")

    takes: bool
