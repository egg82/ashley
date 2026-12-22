"""Chats over a real database, from the `Chats` contract: a chat is its owner's alone, and anyone else's, a deleted
one and a missing one are the same ChatNotFound; the list is newest activity first, that activity read from its
conversations, keyset-paged and filtered loose (in no project) or by bench; a rename is kept; a soft delete hides
the chat and keeps its conversations naming it; a conversation's chat and a chat's bench (`Workshop.join_chat`) are
each set once."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import pytest
from ashley import services
from ashley.chats.chats import (Chat, ChatNotFound, Chats, ChatsUnavailable, UnknownConversation,
                                UnknownOwner)
from ashley.chats.postgres import PostgresChats
from ashley.db.pool import PoolDatabase
from ashley.workshop import rules as workshop_rules
from ashley.workshop.model import Owner
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import ascalar, household, person, run


@asynccontextmanager
async def chats_on(url: str) -> AsyncGenerator[Chats]:
    database = PoolDatabase(url)
    await database.open()
    try:
        yield PostgresChats(database)
    finally:
        await database.close()


@asynccontextmanager
async def workshop_on(url: str) -> AsyncGenerator[Workshop]:
    database = PoolDatabase(url)
    await database.open()
    try:
        yield PostgresWorkshop(database, workshop_rules.load())
    finally:
        await database.close()


async def conversation(url: str, home: int, who: int, active_in_s: float = 0.0) -> int:
    """A conversation `who` takes part in, last active `active_in_s` seconds from now."""
    made = int(await ascalar(url, "INSERT INTO conversations (household_id, kind, last_activity_at) "
                                  "VALUES (%s, 'chat', now() + make_interval(secs => %s)) RETURNING id",
                             (home, active_in_s)))
    await ascalar(url, "INSERT INTO conversation_participants (conversation_id, household_id, person_id) "
                       "VALUES (%s, %s, %s) RETURNING person_id", (made, home, who))
    return made


async def bench(url: str, home: int, owner: int) -> int:
    return int(await ascalar(url, "INSERT INTO benches (household_id, owner_id, title) VALUES (%s, %s, 'desk') "
                                  "RETURNING id", (home, owner)))


def ids(chats: tuple[Chat, ...]) -> list[int]:
    return [c.id for c in chats]


def test_a_created_chat_reads_back_as_its_owners_and_a_bad_title_or_owner_is_refused(db_url: str) -> None:
    home, other = household(db_url), household(db_url, "next door")
    alana, stranger = person(db_url, home), person(db_url, other)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            made = await chats.create(home, alana, "Shed plans")
            assert (made.household_id, made.owner_id, made.title, made.bench_id) == (home, alana, "Shed plans", None)
            assert made.last_active_at == made.created_at
            assert await chats.get(home, alana, made.id) == made
            for bad in (" ", "", "a\x00b"):
                with pytest.raises(ValueError):
                    await chats.create(home, alana, bad)
            with pytest.raises(UnknownOwner):
                await chats.create(home, stranger, "Not mine")

    run(scenario())


def test_anyone_elses_chat_is_the_same_not_found_as_a_missing_one(db_url: str) -> None:
    home, other = household(db_url), household(db_url, "next door")
    alana, sam, stranger = person(db_url, home), person(db_url, home), person(db_url, other)

    async def scenario() -> None:
        async with chats_on(db_url) as chats, workshop_on(db_url) as workshop:
            mine = await chats.create(home, alana, "Mine")
            sams_talk = await conversation(db_url, home, sam)
            sams_bench = await bench(db_url, home, sam)
            for household_id, owner in ((home, sam), (other, stranger), (other, alana)):
                with pytest.raises(ChatNotFound):
                    await chats.get(household_id, owner, mine.id)
                with pytest.raises(ChatNotFound):
                    await chats.rename(household_id, owner, mine.id, "Taken")
                with pytest.raises(ChatNotFound):
                    await chats.delete(household_id, owner, mine.id)
                with pytest.raises(ChatNotFound):
                    await chats.attach(household_id, owner, mine.id, sams_talk)
                assert not await workshop.join_chat(Owner(household_id, owner), mine.id, sams_bench)
            with pytest.raises(ChatNotFound):
                await chats.get(home, alana, mine.id + 1000)
            assert await chats.get(home, alana, mine.id) == mine
            assert (await chats.of_owner(home, sam, 10)).items == ()

    run(scenario())


def test_the_list_is_newest_activity_first_read_from_the_chats_conversations(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            older = await chats.create(home, alana, "Older")
            quiet = await chats.create(home, alana, "Quiet")
            newer = await chats.create(home, alana, "Newer")
            assert ids((await chats.of_owner(home, alana, 10)).items) == [newer.id, quiet.id, older.id]
            talk = await conversation(db_url, home, alana, active_in_s=60)
            await chats.attach(home, alana, older.id, talk)
            listed = (await chats.of_owner(home, alana, 10)).items
            assert ids(listed) == [older.id, newer.id, quiet.id]
            assert listed[0].last_active_at > listed[0].created_at
            stale = await conversation(db_url, home, alana, active_in_s=-3600)
            await chats.attach(home, alana, quiet.id, stale)
            assert (await chats.get(home, alana, quiet.id)).last_active_at == quiet.created_at

    run(scenario())


def test_pages_follow_one_another_without_a_gap_or_a_repeat(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            made = [await chats.create(home, alana, f"Chat {n}") for n in range(5)]
            first = await chats.of_owner(home, alana, 2)
            assert first.next is not None
            second = await chats.of_owner(home, alana, 2, first.next)
            assert second.next is not None
            last = await chats.of_owner(home, alana, 2, second.next)
            assert last.next is None
            assert ids(first.items + second.items + last.items) == [c.id for c in reversed(made)]
            exact = await chats.of_owner(home, alana, 5)
            assert len(exact.items) == 5 and exact.next is None
            with pytest.raises(ValueError):
                await chats.of_owner(home, alana, 0)

    run(scenario())


def test_the_list_filters_loose_chats_or_one_benchs(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats, workshop_on(db_url) as workshop:
            loose = await chats.create(home, alana, "Loose")
            desk, lamp = await bench(db_url, home, alana), await bench(db_url, home, alana)
            on_desk = await chats.create(home, alana, "Desk")
            on_lamp = await chats.create(home, alana, "Lamp")
            assert await workshop.join_chat(Owner(home, alana), on_desk.id, desk)
            assert await workshop.join_chat(Owner(home, alana), on_lamp.id, lamp)
            assert ids((await chats.of_owner(home, alana, 10, bench="loose")).items) == [loose.id]
            assert ids((await chats.of_owner(home, alana, 10, bench=desk)).items) == [on_desk.id]
            assert ids((await chats.of_owner(home, alana, 10)).items) == [on_lamp.id, on_desk.id, loose.id]

    run(scenario())


def test_a_chat_on_an_unlisted_bench_is_loose_until_the_bench_is_listed(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats, workshop_on(db_url) as workshop:
            bare = await chats.create(home, alana, "No bench")
            own = await chats.create(home, alana, "Own bench")
            filed = await chats.create(home, alana, "Project")
            last = await chats.create(home, alana, "No bench either")
            hidden = await bench(db_url, home, alana)
            await ascalar(db_url, "UPDATE benches SET listed = false WHERE id = %s RETURNING id", (hidden,))
            assert await workshop.join_chat(Owner(home, alana), own.id, hidden)
            assert await workshop.join_chat(Owner(home, alana), filed.id, await bench(db_url, home, alana))
            seen: list[int] = []
            page = await chats.of_owner(home, alana, 1, bench="loose")
            seen += ids(page.items)
            while page.next is not None:
                page = await chats.of_owner(home, alana, 1, page.next, "loose")
                seen += ids(page.items)
            assert seen == [last.id, own.id, bare.id]
            assert ids((await chats.of_owner(home, alana, 10, bench=hidden)).items) == [own.id]
            await ascalar(db_url, "UPDATE benches SET listed = true WHERE id = %s RETURNING id", (hidden,))
            assert ids((await chats.of_owner(home, alana, 10, bench="loose")).items) == [last.id, bare.id]

    run(scenario())


def test_a_rename_is_kept_and_a_blank_one_refused(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            made = await chats.create(home, alana, "turn the porch light")
            renamed = await chats.rename(home, alana, made.id, "Porch")
            assert renamed.title == "Porch" and renamed.id == made.id
            assert (await chats.get(home, alana, made.id)).title == "Porch"
            with pytest.raises(ValueError):
                await chats.rename(home, alana, made.id, "  ")

    run(scenario())


def test_a_deleted_chat_is_gone_for_its_owner_and_its_conversations_still_name_it(db_url: str) -> None:
    home = household(db_url)
    alana = person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats, workshop_on(db_url) as workshop:
            kept = await chats.create(home, alana, "Kept")
            gone = await chats.create(home, alana, "Gone")
            talk = await conversation(db_url, home, alana)
            await chats.attach(home, alana, gone.id, talk)
            await chats.delete(home, alana, gone.id)
            with pytest.raises(ChatNotFound):
                await chats.get(home, alana, gone.id)
            with pytest.raises(ChatNotFound):
                await chats.delete(home, alana, gone.id)
            with pytest.raises(ChatNotFound):
                await chats.rename(home, alana, gone.id, "Back")
            with pytest.raises(ChatNotFound):
                await chats.attach(home, alana, gone.id, await conversation(db_url, home, alana))
            assert not await workshop.join_chat(Owner(home, alana), gone.id, await bench(db_url, home, alana))
            assert ids((await chats.of_owner(home, alana, 10)).items) == [kept.id]
            assert await ascalar(db_url, "SELECT chat_id FROM conversations WHERE id = %s", (talk,)) == gone.id

    run(scenario())


def test_a_conversations_chat_is_set_once(db_url: str) -> None:
    home = household(db_url)
    alana, sam = person(db_url, home), person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats:
            first = await chats.create(home, alana, "First")
            second = await chats.create(home, alana, "Second")
            talk = await conversation(db_url, home, alana)
            assert await chats.attach(home, alana, first.id, talk) == first.id
            assert await chats.attach(home, alana, first.id, talk) == first.id
            assert await chats.attach(home, alana, second.id, talk) == first.id
            assert await ascalar(db_url, "SELECT chat_id FROM conversations WHERE id = %s", (talk,)) == first.id
            with pytest.raises(UnknownConversation):
                await chats.attach(home, alana, second.id, await conversation(db_url, home, sam))
            with pytest.raises(UnknownConversation):
                await chats.attach(home, alana, second.id, talk + 1000)

    run(scenario())


def test_a_chats_bench_is_set_once_and_only_to_its_owners_bench(db_url: str) -> None:
    home = household(db_url)
    alana, sam = person(db_url, home), person(db_url, home)

    async def scenario() -> None:
        async with chats_on(db_url) as chats, workshop_on(db_url) as workshop:
            made = await chats.create(home, alana, "Plans")
            desk, lamp = await bench(db_url, home, alana), await bench(db_url, home, alana)
            assert not await workshop.join_chat(Owner(home, alana), made.id, await bench(db_url, home, sam))
            assert (await chats.get(home, alana, made.id)).bench_id is None
            assert await workshop.join_chat(Owner(home, alana), made.id, desk)
            assert not await workshop.join_chat(Owner(home, alana), made.id, lamp)
            assert (await chats.get(home, alana, made.id)).bench_id == desk

    run(scenario())


def test_unwired_chats_and_an_unreachable_database_are_unavailable(unwired: None) -> None:
    async def scenario() -> None:
        with pytest.raises(ChatsUnavailable):
            await services.get(Chats).of_owner(1, 1, 10)
        database = PoolDatabase("postgresql://nobody@127.0.0.1:1/none?connect_timeout=1", connect_timeout_s=0.1)
        await database.open()
        try:
            chats = PostgresChats(database)
            with pytest.raises(ChatsUnavailable):
                await chats.get(1, 1, 1)
            with pytest.raises(ChatsUnavailable):
                await chats.attach(1, 1, 1, 1)
        finally:
            await database.close()

    run(scenario())

