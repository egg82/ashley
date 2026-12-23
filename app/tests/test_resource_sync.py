"""A connection's mailbox and its calendars are read and stored apart (`ashley.connections.resource_sync`): one the
service cannot name now is not written, so it keeps what is stored, and the other is stored all the same."""

import asyncio
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from ashley import services
from ashley.connections.kinds import ConnectionKinds, Resources, ResourcesUnavailable
from ashley.connections.listers import ResourceListers
from ashley.connections.model import Connection, Listed, Opened, Resource, ResourceKind
from ashley.connections.resource_sync import sync
from ashley.connections.resources import ConnectionResources, NullConnectionResources
from ashley.google.kind import GOOGLE

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LOGIN = Opened(Connection(7, 1, "google", "https://www.googleapis.com", 3, NOW, NOW, person_id=3), "t")


class Stored(NullConnectionResources):
    def __init__(self) -> None:
        self.wrote: list[tuple[ResourceKind, list[str]]] = []

    async def listed(self, connection_id: int, household_id: int, found: Sequence[Listed],
                     kind: ResourceKind = "mailbox") -> tuple[Resource, ...]:
        self.wrote.append((kind, [f.ref for f in found]))
        return ()


def naming(kind: ResourceKind, fails: bool) -> Resources:
    async def lister(opened: Opened) -> tuple[Listed, ...]:
        if fails:
            raise ResourcesUnavailable("unreachable")
        return (Listed("same@x.test", kind, "n"),)
    return lister


@pytest.mark.parametrize("failing", ["mailbox", "calendar", None])
def test_one_kind_that_cannot_be_named_leaves_the_other_stored(failing: ResourceKind | None) -> None:
    stored = Stored()
    services.register(ConnectionResources, stored)
    services.register(ConnectionKinds, ConnectionKinds((replace(GOOGLE, resources=naming("mailbox", failing == "mailbox")),)))
    services.register(ResourceListers, ResourceListers({"google": {"calendar": naming("calendar", failing == "calendar")}}))
    try:
        asyncio.run(sync(LOGIN))
    finally:
        services.unregister(ResourceListers)
    assert stored.wrote == [(k, ["same@x.test"]) for k in ("mailbox", "calendar") if k != failing]
