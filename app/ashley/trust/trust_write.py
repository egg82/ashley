"""The TrustWriter service (`ashley.services`): a person's write of what she may just do. Only the person's route
(`ashley.api.trust`) and the wiring import this module; a boundary test holds that set to exactly those, so no
tool, channel or model call can make her less careful."""

from abc import abstractmethod
from collections.abc import Collection, Mapping

from ..services import Service
from .kinds import Value
from .scope import Scope
from .trust import StoredTrust, TrustUnavailable

RETAIN_DAYS = 400
"""How long the change log is kept; each write deletes what is older."""


class VersionConflict(Exception):
    """The scope's choices changed since the version the writer read."""


class NotAllowed(Exception):
    """The write would make her less careful (`act` where the choices in force say `offer`), which `may_loosen` did not
    allow. `kinds` are those it would loosen."""

    def __init__(self, kinds: tuple[str, ...]) -> None:
        super().__init__(",".join(kinds))
        self.kinds = kinds


class TrustWriter(Service):
    @classmethod
    def null(cls) -> "TrustWriter":
        return NullTrustWriter()

    @abstractmethod
    async def put(self, scope: Scope, version: int, chosen: Mapping[str, Value], *, by: int,
                  ports: Collection[str] | None, may_loosen: bool) -> StoredTrust:
        """Replace the whole of the scope's choices with `chosen` (a kind left out is unset), which must be what
        `version` was when read: compare-and-set, in one transaction with a log row per changed kind (naming `by`, the
        person who wrote), the log pruned past `RETAIN_DAYS`. `ports` are those of the connection serving the scope
        (None for a person's own), which say what kinds are kept there. Only a kind whose value differs from what it is
        unset is stored (`Kinds.checked`). Without `may_loosen`, a write that makes any kind `act` where `offer` is in
        force stores nothing. Logs `trust.changed` with kind names and a count. Raises TrustRefused, VersionConflict,
        NotAllowed, TrustUnavailable (also for a connection or person that is not the household's)."""


class NullTrustWriter(TrustWriter):
    async def put(self, scope: Scope, version: int, chosen: Mapping[str, Value], *, by: int,
                  ports: Collection[str] | None, may_loosen: bool) -> StoredTrust:
        raise TrustUnavailable("TrustWriter is not wired")
