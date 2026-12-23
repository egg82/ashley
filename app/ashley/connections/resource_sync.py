"""Reading what a connection reaches from its service and storing it (`ConnectionResources.listed`): when a connection is
stored, when the room is opened, and for a connection stored before its kind listed resources. Each kind of resource is
read and stored by itself, so a service that cannot name its calendars now leaves the mailbox, and the calendars stored,
as they were."""

import logging
from collections.abc import Mapping

from .. import logs, services
from .kinds import ConnectionKinds, Resources, ResourcesUnavailable
from .listers import ResourceListers
from .model import Opened, ResourceKind
from .resources import ConnectionResources

log = logging.getLogger("ashley.connections")


def listers(kind: str) -> Mapping[ResourceKind, Resources]:
    """The lister of each kind of resource a connection of `kind` reaches: its kind's own `resources`, and those
    registered beside it (`ResourceListers`); empty for a kind that lists none."""
    declared = services.get(ConnectionKinds).get(kind)
    if declared is None:
        return {}
    own: Mapping[ResourceKind, Resources] = {} if declared.resources is None else {"mailbox": declared.resources}
    return {**own, **services.get(ResourceListers).of(kind)}


async def sync(opened: Opened) -> None:
    """Store what the connection reaches now, as its service names it. A kind of resource the service could not name
    keeps what is stored. Raises ConnectionsUnavailable."""
    connection = opened.connection
    for resource, lister in listers(connection.kind).items():
        try:
            found = await lister(opened)
        except ResourcesUnavailable as e:
            logs.warning(log, "connections.resources_unavailable", connection=connection.id, kind=connection.kind,
                         resource=resource, why=str(e))
            continue
        stored = await services.get(ConnectionResources).listed(connection.id, connection.household_id, found, resource)
        logs.info(log, "connections.resources_listed", connection=connection.id, kind=connection.kind,
                  resource=resource, count=len(stored))
