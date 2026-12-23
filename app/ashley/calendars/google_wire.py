"""One capped GET of Google Calendar's REST API (https://developers.google.com/workspace/calendar/api/v3/reference) as
JSON, with the access token as a bearer. A redirect is not followed, so the token goes only where it was sent."""

import json
from typing import Any

import httpx2
from pydantic import BaseModel, ValidationError

from .google_config import GoogleCalendarConfig
from .model import CalendarsFailed

API = "https://www.googleapis.com/calendar/v3"


class NoSuchCalendar(Exception):
    """Google answered 404: the account no longer has the calendar asked for."""


class GoogleWire:
    def __init__(self, http: httpx2.AsyncClient, config: GoogleCalendarConfig) -> None:
        """`http` must not follow redirects."""
        self._http = http
        self._config = config

    async def get[S: BaseModel](self, token: str, path: str, params: dict[str, str | int], shape: type[S]) -> S:
        """`path` under the API, its parts already URL-quoted, answered as `shape`. Raises NoSuchCalendar for 404 and
        CalendarsFailed: `refused` for 401 and 403, `unrecognised` for an answer that is not `shape` or is over the cap,
        `unreachable` for anything else (429 among them)."""
        try:
            async with self._http.stream("GET", API + path, params=params, timeout=self._config.timeout_s,
                                         headers={"authorization": f"Bearer {token}", "accept": "application/json"}) as r:
                _judge(r.status_code)
                chunks: list[bytes] = []
                size = 0
                async for chunk in r.aiter_bytes():
                    chunks.append(chunk)
                    size += len(chunk)
                    if size > self._config.page_bytes:
                        raise CalendarsFailed("unrecognised")
        except httpx2.HTTPError as e:
            raise CalendarsFailed("unreachable") from e
        try:
            parsed: Any = json.loads(b"".join(chunks))
            return shape.model_validate(parsed)
        except (ValueError, ValidationError) as e:
            raise CalendarsFailed("unrecognised") from e


def _judge(status: int) -> None:
    if status == 404:
        raise NoSuchCalendar
    if status in (401, 403):
        raise CalendarsFailed("refused")
    if not 200 <= status < 300:
        raise CalendarsFailed("unreachable")
