"""A mail connection's mailbox (`ashley.mail.resources`) is asked of its own kind's adapter, through the router that is wired."""

import asyncio
from datetime import UTC, datetime

from ashley import services
from ashley.connections.model import Connection, Listed, Opened
from ashley.mail.mailbox import Mailbox, NullMailbox
from ashley.mail.model import Account
from ashley.mail.resources import mailboxes
from ashley.mail.routed import RoutedMailbox

NOW = datetime(2026, 1, 1, tzinfo=UTC)


class Answers(NullMailbox):
    async def address(self, account: Account) -> str:
        return f"willow-{account.connection_id}@example.org"


def test_a_google_connections_mailbox_is_read_through_the_router() -> None:
    services.register(Mailbox, RoutedMailbox({"google": Answers()}))
    opened = Opened(Connection(7, 1, "google", "https://www.googleapis.com", 3, NOW, NOW, person_id=3), "token")
    assert asyncio.run(mailboxes(opened)) == (Listed("willow-7@example.org", "mailbox", "willow-7@example.org"),)
