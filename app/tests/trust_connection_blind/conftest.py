from collections.abc import Generator

import pytest
from ashley import services
from ashley.connections.kinds import ConnectionKinds
from ashley.connections.renewal import Renewal
from ashley.home_assistant.homes import Homes
from ashley.mail.mailbox import Mailbox
from ashley.senses.outside_record import OutsideRecord
from ashley.senses.proposals import Proposals
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from trust_connection_blind_support import People, World, people_in, world_of

_WIRED = (Homes, OutsideRecord, Proposals, ConnectionKinds, Mailbox, Renewal)


@pytest.fixture(autouse=True)
def services_unwired() -> Generator[None]:
    """Every service this suite touches starts and ends each test as its Null Object."""
    for interface in _WIRED:
        services.unregister(interface)
    yield
    for interface in _WIRED:
        services.unregister(interface)


@pytest.fixture
def people(db_url: str) -> People:
    return people_in(db_url)


@pytest.fixture
def world(db_url: str, people: People) -> Generator[World]:
    with world_of(db_url, people) as w:
        yield w
