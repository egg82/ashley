"""Kept files: a read's full records as JSON lines, scratch in the object store under their own prefix, apart from a
bench's files (`ashley.files.intake.PREFIX`): the sweep deletes one once it is `kept_ttl_s` old (`kept_sweep`), whatever
names it. A kept file is reached by a handle, a token `<payload>.<mac>` like a download link's (`links`): the payload
names the object (household, sha256), whether its records can carry text written outside the household, and when the
handle stops working; the mac is HMAC-SHA256 under the deployment's link key over `kept:` and the payload, so a link
is never a handle nor a handle a link. Pure; the clock is a parameter."""

import base64
import binascii
import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Literal

PREFIX = "kept/"
MEDIA_TYPE = "application/jsonl"
_PURPOSE = b"kept:"

Refusal = Literal["invalid", "expired", "not_yours"]
"""Why a handle is not honoured: `invalid` (malformed or forged), `expired` (past its end), `not_yours` (another
household's)."""


@dataclass(frozen=True)
class Claim:
    """What a valid handle names: object `household_id`/`sha256`, `outside` when its records can carry text written
    outside the household, and `expires_at`, when the handle stops (Unix seconds)."""

    household_id: int
    sha256: str
    outside: bool
    expires_at: int


def key_of(household_id: int, sha256: str) -> str:
    """Where a kept file's bytes are: under their household, as a bench file's are."""
    return f"{PREFIX}{household_id}/{sha256}"


def mint(key: bytes, claim: Claim) -> str:
    """The handle to `claim`."""
    payload = _b64(json.dumps({"h": claim.household_id, "s": claim.sha256, "o": claim.outside, "e": claim.expires_at},
                              separators=(",", ":")).encode())
    return f"{payload}.{_b64(_mac(key, payload))}"


def check(key: bytes, handle: str, household_id: int, now: float) -> Claim | Refusal:
    """The claim `handle` carries for `household_id` at `now`, or why it is refused."""
    payload, _, mac = handle.partition(".")
    try:
        if not hmac.compare_digest(_b64(_mac(key, payload)), mac):
            return "invalid"
        raw = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        claim = Claim(int(raw["h"]), str(raw["s"]), bool(raw["o"]), int(raw["e"]))
    except (ValueError, KeyError, TypeError, binascii.Error):
        return "invalid"
    if claim.household_id != household_id:
        return "not_yours"
    return claim if now < claim.expires_at else "expired"


def _mac(key: bytes, payload: str) -> bytes:
    return hmac.new(key, _PURPOSE + payload.encode(), hashlib.sha256).digest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")
