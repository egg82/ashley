"""The Trust service (`ashley.services`): what was stored about the kinds of action she may just do, per connection or
per person for a call with no connection (`trust.scope`, `trust.kinds`). Reading is open to whatever behaves by it; writing is `trust_write`, which only the person's route and
the wiring import (`tests/test_settings_boundary.py`), so nothing she does can loosen it."""

from abc import abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from ..services import Service
from .kinds import Value
from .scope import Scope


class TrustUnavailable(Exception):
    """What a person set could not be read or written. A reader that cannot read it treats every kind as offer first."""


@dataclass(frozen=True)
class StoredTrust:
    """A scope's stored choices: `version` counts its writes (0 for one never set), `values` the kinds whose value
    differs from what it is unset, `updated_at` the last write (None for none)."""

    version: int = 0
    values: Mapping[str, Value] = field(default_factory=dict[str, Value])
    updated_at: datetime | None = None


class Trust(Service):
    @classmethod
    def null(cls) -> "Trust":
        return NullTrust()

    @abstractmethod
    async def stored(self, scope: Scope) -> StoredTrust:
        """The scope's choices, version 0 and none for one never set. Raises TrustUnavailable."""


class NullTrust(Trust):
    """What an unwired process sees: nothing can be read, which every reader takes as offer first."""

    async def stored(self, scope: Scope) -> StoredTrust:
        raise TrustUnavailable("Trust is not wired")
