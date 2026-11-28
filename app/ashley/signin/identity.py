"""How sign-in names an account it may log: the system it signs in through, and a short hash of the account's id."""

import hashlib
from typing import LiteralString

SYSTEM = "oidc"
NOT_MAPPED: LiteralString = (
    "u.system = 'oidc' AND NOT EXISTS "
    "(SELECT 1 FROM accounts a WHERE a.system = u.system AND a.external_id = u.external_id)")
"""Which `signin_unmapped u` rows are still waiting for a person: shared by the command and the web route."""


def sub_prefix(sub: str) -> str:
    """The first 12 hex of the sub's SHA-256: enough for the admin to tell one refused account from another in a log
    line and find it in `python -m ashley.signin unmapped`, never the sub itself."""
    return hashlib.sha256(sub.encode()).hexdigest()[:12]
