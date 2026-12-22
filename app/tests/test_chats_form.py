"""`Chats.form` and `Chats.conversations` over a real database: forming makes one chat for a conversation and attaches
it in one transaction, returns the chat a conversation already has, and two forming at once leave one chat; a chat's
conversations are listed newest activity first, keyset-paged, only those with a turn."""

import asyncio

import pytest
from ashley.chats.chats import ChatNotFound, UnknownConversation
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import ascalar, household, person, run
from test_chats_postgres import chats_on, conversation


async def _turn(url: str, conversation_id: int, home: int) -> None:
    await ascalar(url, "INSERT INTO turns (household_id, conversation_id, author, text) "
                       "VALUES (%s, %s, 'person', 'hi') RETURNING id", (home, conversation_id))


def test_forming_attaches_a_new_chat_and_a_second_call_returns_the_one_it_has(db_url: str) -> None:
    home = household(db_url)
    alana, sam = person(db_url, home), person(db_url, home)

    async def scenario() -> None:
        talk = await conversation(db_url, home, alana)
        async with chats_on(db_url) as chats:
            first = await chats.form(home, alana, talk, "New chat")
            again = await chats.form(home, alana, talk, "Another title")
            assert again == first and first.title == "New chat"
            assert int(await ascalar(db_url, "SELECT chat_id FROM conversations WHERE id = %s", (talk,))) == first.id
            assert len((await chats.of_owner(home, alana, 10)).items) == 1
            with pytest.raises(UnknownConversation):
                await chats.form(home, sam, talk, "Not theirs")
            with pytest.raises(ValueError):
                await chats.form(home, alana, talk, " ")
            theirs = await chats.create(home, sam, "Sam's")
            both = await conversation(db_url, home, alana)
            await ascalar(db_url, "INSERT INTO conversation_participants (conversation_id, household_id, person_id) "
                                  "VALUES (%s, %s, %s) RETURNING person_id", (both, home, sam))
            await chats.attach(home, sam, theirs.id, both)
            with pytest.raises(ChatNotFound):
                await chats.form(home, alana, both, "Mine")

    run(scenario())


def test_two_forming_at_once_leave_one_chat(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        talk = await conversation(db_url, home, alana)
        async with chats_on(db_url) as chats:
            made = await asyncio.gather(*(chats.form(home, alana, talk, "New chat") for _ in range(4)))
            assert len({c.id for c in made}) == 1
            assert len((await chats.of_owner(home, alana, 10)).items) == 1

    run(scenario())


def test_a_chats_conversations_page_newest_first_and_leave_out_empty_ones(db_url: str) -> None:
    home = household(db_url)
    alana, sam = person(db_url, home), person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            chat = await chats.create(home, alana, "Shed")
            old = await conversation(db_url, home, alana, -20)
            new = await conversation(db_url, home, alana, -10)
            empty = await conversation(db_url, home, alana, -5)
            for c in (old, new):
                await _turn(db_url, c, home)
                await chats.attach(home, alana, chat.id, c)
            await chats.attach(home, alana, chat.id, empty)
            first = await chats.conversations(home, alana, chat.id, 1)
            assert first.ids == (new,) and first.next is not None
            rest = await chats.conversations(home, alana, chat.id, 1, first.next)
            assert rest.ids == (old,) and rest.next is None
            with pytest.raises(ChatNotFound):
                await chats.conversations(home, sam, chat.id, 5)
            with pytest.raises(ValueError):
                await chats.conversations(home, alana, chat.id, 0)

    run(scenario())
