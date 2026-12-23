"""The ResourceListers service (`ashley.services`): how what a connection reaches besides its kind's own `resources` is
read from its service, by the name of the connection's kind. An adapter that serves a port over resources (a Google
account's calendars) registers its lister with itself; `resource_sync.sync` runs them."""

from collections.abc import Mapping

from ..services import Service
from .kinds import Resources
from .model import ResourceKind


class ResourceListers(Service):
    """The registered listers: for a connection kind's name, the lister of each `ResourceKind`, which answers resources
    of that kind alone. Unregistered: none."""

    def __init__(self, listers: Mapping[str, Mapping[ResourceKind, Resources]] | None = None) -> None:
        self._listers = {} if listers is None else dict(listers)

    @classmethod
    def null(cls) -> "ResourceListers":
        return cls()

    def of(self, kind: str) -> Mapping[ResourceKind, Resources]:
        return self._listers.get(kind, {})
