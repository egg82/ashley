"""The connection a household's `one` port goes through, for `Tools.connection`: the same one the port's service opens
(`ashley.connections.ports.opened`), so the approvals that decide a call are those of the connection that carries it."""

from .. import services
from ..connections import ports
from ..connections.connections import Connections, ConnectionsUnavailable
from ..connections.model import Port
from .tools import ToolsUnavailable


async def of_port(port: Port, household_id: int) -> int | None:
    """The id of the household's connection serving `port`; None when it has none. Raises ToolsUnavailable when its
    connections cannot be read."""
    try:
        opened = await ports.opened(services.get(Connections), port, household_id)
    except ConnectionsUnavailable as e:
        raise ToolsUnavailable("connections unavailable") from e
    return None if opened is None else opened.connection.id
