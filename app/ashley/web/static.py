"""Serves the built web client (`app/build/`, written by `npm run build` in `app/web`) at `/`."""

from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from .server_paths import is_server_path

BUILD = Path(__file__).resolve().parents[2] / "build"

FRAME = "interactive-frame.html"
"""The one document an interactive piece's page runs in. It holds no data and needs no session: the client hands it the
page by postMessage."""
FRAME_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: "
                               "blob:; font-src data:; media-src data: blob:; form-action 'none'; base-uri 'none'; "
                               "frame-ancestors 'self'; sandbox allow-scripts",
    "Referrer-Policy": "no-referrer",
}


class ClientFiles(StaticFiles):
    """Files from the build; a server path (`ashley.web.server_paths`) is 404, and any other path that is not a file
    gets `index.html`, so the client's own router handles it. `FRAME` is served under `FRAME_HEADERS`."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        if is_server_path("/" + path):
            raise HTTPException(status_code=404)
        try:
            found = await super().get_response(path, scope)
            if path == FRAME:
                found.headers.update(FRAME_HEADERS)
            return found
        except HTTPException as e:
            if e.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


def mount_client(app: Starlette, build: Path = BUILD) -> bool:
    """Mount the client when it has been built; False when there is nothing to serve."""
    if not (build / "index.html").is_file():
        return False
    app.mount("/", ClientFiles(directory=build, html=True), name="client")
    return True
