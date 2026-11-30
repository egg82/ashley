"""The choices her web reply offered read back on her turn (`ChatConversationTurn.choices`), in order, and none on the
person's; the page decides from that field, and from her turn being the latest, whether to draw them."""

from typing import Any

import pytest
from ashley.api.models import ChatConversation
from ashley.inference.reply import Reply
from fastapi.testclient import TestClient
from respond_support import Fakes, wired as wired
from test_chat_routes import client as client, outbox as outbox

ASKS = "Tue 4:30 or Thu 9:00?"


@pytest.mark.xfail(strict=True, reason="ChatConversationTurn.choices is not built yet (#403)")
def test_her_turn_reads_back_with_the_choices_she_offered_and_the_persons_with_none(client: TestClient,
                                                                                     wired: Fakes) -> None:
    wired.inference.script = [Reply.model_validate({"spoken": ASKS, "text": ASKS, "choices": ["Tue 4:30", "Thu 9:00"]})]
    assert client.post("/api/chat/messages", json={"text": "book the dentist"}).status_code == 200
    read = client.get("/api/chat/conversation")
    assert read.status_code == 200
    asked, hers = ChatConversation.model_validate(read.json()).turns
    wire: list[dict[str, Any]] = read.json()["turns"]
    assert (asked.author, hers.author) == ("person", "ashley")
    assert [t["choices"] for t in wire] == [[], ["Tue 4:30", "Thu 9:00"]]
