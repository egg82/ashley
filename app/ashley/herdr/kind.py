"""The herdr bridge as a connection kind: a person's own Claude Code sessions, checked by the bridge answering
`whoami` for them. The address carries the bridge's certificate fingerprint (`https://host:7843#sha256=<hex>`), since
the row holds an address and one secret and the fingerprint is neither typed apart nor secret. A person holds up to
`most` of them, one per machine, each named by its label (`ashley.herdr.machines`)."""

from .. import services
from ..connections.kinds import CatalogueUnavailable, ConnectionKind, Refusal
from ..connections.model import Catalogued, CatalogueEntity, Opened
from ..connections.settings import EntityList, Setting
from .bridge import Bridge
from .cameras import DOMAIN, LOOK_CAMERAS, camera_id
from .model import Access, BridgeFailed, Reason

_REFUSED: dict[Reason, Refusal] = {"bad_token": "key_refused", "wrong_person": "key_refused",
                                   "herdr_unavailable": "unreachable", "unconfirmed": "unreachable"}


async def _check(base: str, token: str, person_id: int) -> Refusal | None:
    try:
        await services.get(Bridge).whoami(Access.of(base, token, person_id))
    except BridgeFailed as e:
        return _REFUSED.get(e.reason, "wrong_service")
    return None


async def _catalogue(opened: Opened) -> Catalogued:
    """The webcams the bridge lists, as the cameras a person may let her look through; none from a bridge too old to list
    them."""
    c = opened.connection
    if c.person_id is None:
        raise CatalogueUnavailable("a bridge is a person's own")
    try:
        found = await services.get(Bridge).cameras(Access.of(c.base_url, opened.secret, c.person_id))
    except BridgeFailed as e:
        if e.reason == "not_found":
            return Catalogued((), ())
        raise CatalogueUnavailable("the bridge did not answer") from e
    return Catalogued(tuple(CatalogueEntity(camera_id(c.id, b.id), b.name, DOMAIN, None) for b in found), ())


SETTINGS = (Setting(LOOK_CAMERAS, EntityList((DOMAIN,)), "read"),)

HERDR = ConnectionKind(
    name="herdr", title="Claude Code", what="your sessions",
    blurb="Let her list your Claude Code sessions, read their screens, send prompts, and start or close them, through "
          "the bridge you run beside your herdr. She does this only in your own chats. The bridge also lists the "
          "machine’s webcams. If you turn one on in its settings, anyone at home can ask her to look through it.",
    connected="Connected. She can reach your Claude Code sessions in your own chats.",
    removed="Removed. She can’t reach your Claude Code sessions now.",
    holders=frozenset({"person"}), schemes=frozenset({"https"}), address_placeholder="https://host:7843#sha256=<fingerprint>",
    secret_field="token", secret_label="Token, printed once when you set the bridge up", secret_noun="token",
    check=_check, pinned=True, ports=frozenset({"herdr", "camera"}), done_visibility="members", most=4, takes_description=True,
    settings=SETTINGS, catalogue=_catalogue,
    refusals={"bad_url": "Enter the bridge’s https address followed by #sha256= and the fingerprint it "
                         "printed (64 hex digits).",
              "key_refused": "The bridge turned that token away, or serves another person. Set it up again to get "
                             "a new token.",
              "unreachable": "Nothing answered at that address in time, or herdr is not running there.",
              "wrong_service": "What answered is not your bridge: its certificate has another fingerprint, or "
                               "it does not speak the bridge’s API."})
