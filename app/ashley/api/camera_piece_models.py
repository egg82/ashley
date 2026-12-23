"""Wire models for a camera piece (`api.camera_piece`) and for putting one into a chat."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .screen_feed_models import FeedIceServer


class CameraShown(BaseModel):
    """A camera piece as it is now. `state`: `live` (open a feed with `ice_servers` and `data_channel`, as for a screen's
    feed), `still` (`picture`, a `data:` URL, `taken` when its source states a time), `no_picture` (the camera gives none
    now), `gone` (no camera that may be shown here has that id) or `unreachable` (its service did not answer). `title` is
    the camera's, null when it could not be had. `again_ms`: how long the page waits before it asks again."""

    model_config = ConfigDict(extra="forbid")

    state: Literal["live", "still", "no_picture", "gone", "unreachable"]
    title: str | None = None
    ice_servers: list[FeedIceServer] = []
    data_channel: str | None = None
    picture: str | None = None
    taken: datetime | None = None
    again_ms: int


class CameraOffer(BaseModel):
    """The page's WebRTC offer (SDP) for a camera piece's feed."""

    offer: Annotated[str, Field(min_length=1, max_length=65536)]


class CameraCandidate(BaseModel):
    """One of the page's ICE candidates for the feed `session_id`, as the browser's `RTCIceCandidateInit` names its fields."""

    session_id: Annotated[str, Field(min_length=1, max_length=200)]
    candidate: Annotated[str, Field(min_length=1, max_length=4096)]
    sdp_mid: Annotated[str, Field(max_length=200)] | None = None
    sdp_m_line_index: Annotated[int, Field(ge=0, le=1024)] | None = None
    username_fragment: Annotated[str, Field(max_length=200)] | None = None


class HouseCamera(BaseModel):
    """A camera that may be put on a project: its `title`, and the `connection` and `camera` a camera piece names it by."""

    connection: int
    camera: str
    title: str


class HouseCameras(BaseModel):
    """`unread` is true when a camera service could not be read, so its cameras are missing."""

    cameras: list[HouseCamera]
    unread: bool


class ChatCamera(BaseModel):
    """A camera to put into a chat, as `HouseCamera` names it."""

    model_config = ConfigDict(extra="forbid")

    connection: int
    camera: Annotated[str, Field(min_length=1, max_length=200)]
