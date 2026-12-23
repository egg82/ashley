"""Bambuddy as a connection kind: the household's 3D printing and its printers' cameras, checked by one read of its
printers."""

from .. import services
from ..connections.kinds import CatalogueUnavailable, ConnectionKind, Refusal
from ..connections.model import Catalogued, CatalogueEntity, Opened
from ..connections.settings import EntityList, Setting
from . import client, wire
from .cameras import DOMAIN, LOOK_CAMERAS, camera_id
from .check import printers_seen
from .client import Bambuddy

NAME = "bambuddy"

_REFUSED: dict[client.Reason, Refusal] = {"refused": "key_refused", "unreachable": "unreachable",
                                          "not_bambuddy": "wrong_service", "not_found": "wrong_service",
                                          "rejected": "wrong_service"}


async def _check(base: str, api_key: str, person_id: int) -> Refusal | None:
    try:
        await printers_seen(base, api_key)
    except client.BambuddyFailed as e:
        return _REFUSED[e.reason]
    return None


async def _catalogue(opened: Opened) -> Catalogued:
    """The printers Bambuddy has, as the cameras a person may let her look through."""
    try:
        got = wire.parsed(wire.Printers, await services.get(Bambuddy).get(
            opened.connection.base_url, opened.secret, "/api/v1/printers/", {}))
    except client.BambuddyFailed as e:
        raise CatalogueUnavailable("Bambuddy did not answer") from e
    return Catalogued(tuple(CatalogueEntity(camera_id(p.id), p.name, DOMAIN, None) for p in got.root), ())


SETTINGS = (Setting(LOOK_CAMERAS, EntityList((DOMAIN,)), "read"),)

BAMBUDDY = ConnectionKind(
    name=NAME, title="Bambuddy", what="3D printing",
    blurb="Let her see what the printers are doing, which filament is loaded and in stock, and what a model in the "
          "library needs. She can also queue a print once you agree. The key needs to read status, the library and the "
          "inventory. For cameras and timelapses, let it view cameras and read archives. For queueing, let it queue "
          "and manage the library. She doesn’t need permission to control a printer.",
    connected="Connected. She can see the household’s printers and filament.",
    removed="Removed. She can’t see the printers now.",
    holders=frozenset({"household"}), schemes=frozenset({"http", "https"}), address_placeholder="https://bambuddy.example",
    secret_field="api_key", secret_label="API key, from Bambuddy’s settings", secret_noun="key", check=_check,
    ports=frozenset({"printing", "stock", "camera"}), done_visibility="members", settings=SETTINGS, catalogue=_catalogue,
    refusals={"bad_url": "Enter Bambuddy’s http or https address, with nothing after it but a path.",
              "key_refused": "Bambuddy turned that key away. Make one in Bambuddy’s settings with permission to read "
                             "status, and paste it here.",
              "unreachable": "Nothing answered at that address in time.",
              "wrong_service": "What answered at that address is not Bambuddy."})
