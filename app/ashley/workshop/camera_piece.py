"""A camera piece's body (kind `camera`, family `live`, format `camera`): a reference to one of the household's cameras,
which the client shows as it is now (`api.camera_piece`). One JSON object of `connection` (the id of the connection that
holds the camera) and `camera` (the camera's id as that connection lists it, 1 to 200 characters with no space or slash,
so never an address). The body names the camera and nothing of what it shows: no address, token or picture is stored, and
whether it may be shown is asked each time it is."""

import json
import re
from dataclasses import dataclass

from .json_shape import object_of

CAMERA_ID = re.compile(r"[^\s/\x00-\x1f]{1,200}")


@dataclass(frozen=True)
class CameraRef:
    connection: int
    camera: str


def reference_of(body: str) -> CameraRef | None:
    """The camera `body` names; None when it is empty or outside the shape above."""
    try:
        raw = object_of(json.loads(body))
    except ValueError:
        return None
    if raw is None or set(raw) != {"connection", "camera"}:
        return None
    connection, camera = raw["connection"], raw["camera"]
    if not isinstance(connection, int) or isinstance(connection, bool) or connection < 1:
        return None
    if not isinstance(camera, str) or CAMERA_ID.fullmatch(camera) is None:
        return None
    return CameraRef(connection, camera)


def encode(ref: CameraRef) -> str:
    return json.dumps({"connection": ref.connection, "camera": ref.camera})


def well_formed(body: str) -> bool:
    """Whether `body` is empty (a draft) or a camera reference of the shape above."""
    return not body.strip() or reference_of(body) is not None
