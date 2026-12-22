"""The voices ElevenLabs offers every account, from `GET /v2/voices` (unbilled) on the same configured client as
`ElevenLabsSpeaker`. Only category `premade`: the account is the deployment's and every household on it reads this list,
so a clone or a design someone made in the account is never named here.
https://elevenlabs.io/docs/api-reference/voices/search"""

from typing import Any

import httpx2

from .provider import ProviderFailed, status_failure
from .speech import Voice

_PAGES = 5
"""How many pages of 100 are read at most."""


async def premade(client: httpx2.AsyncClient, timeout_s: float) -> tuple[Voice, ...]:
    """Every premade voice, by name; `timeout_s` bounds each page. Raises ProviderFailed."""
    found: dict[str, Voice] = {}
    token: str | None = None
    for _ in range(_PAGES):
        body = await _page(client, token, timeout_s)
        try:
            found |= {v["voice_id"]: Voice(str(v["voice_id"]), str(v["name"])) for v in body["voices"]
                      if v.get("category") == "premade" and v.get("name")}
            token = body["next_page_token"] if body["has_more"] else None
        except (KeyError, TypeError, AttributeError) as e:
            raise ProviderFailed("invalid_output", "not a list of voices") from e
        if token is None:
            break
    return tuple(sorted(found.values(), key=lambda v: v.name.casefold()))


async def _page(client: httpx2.AsyncClient, token: str | None, timeout_s: float) -> dict[str, Any]:
    params = {"category": "premade", "page_size": "100", "include_total_count": "false"}
    try:
        response = await client.get("/v2/voices", params=params if token is None else {**params, "next_page_token": token},
                                    timeout=timeout_s)
    except httpx2.HTTPError as e:
        raise ProviderFailed("unavailable", type(e).__name__) from e
    if response.is_error:
        raise ProviderFailed(status_failure(response.status_code), f"HTTP status={response.status_code}")
    try:
        return response.json()
    except ValueError as e:
        raise ProviderFailed("invalid_output", "not JSON") from e
