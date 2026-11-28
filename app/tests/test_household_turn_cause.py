"""The turn nobody's message started is stored with the record that started it (`Inbound.cause`); a person's is not."""

import asyncio
from dataclasses import replace

from ashley.cause import Cause
from ashley.channels import person_turn
from respond_support import ALANA, Fakes, inbound, wired as wired


def test_a_household_turn_is_stored_with_its_cause_and_a_persons_message_without_one(wired: Fakes) -> None:
    woke = replace(inbound("3 changes on the bench", thread="bench:3"), author="household", unprompted=True,
                   cause=Cause("bench", 3))
    asked = replace(inbound("hello", thread="bench:3"), cause=Cause("bench", 3))
    for said in (woke, asked):
        asyncio.run(person_turn.stored(said, ALANA))
    assert [(t.author, t.cause) for t in wired.conversations.added] == [("household", Cause("bench", 3)), ("person", None)]
