"""What is one person's alone among the threads and the work in flight, as SQL the removal and the erasure share. Each takes
the parameter `person`.

A thread names a channel, not a person, so theirs are told by each form a thread of one person's has: their web chat, their
phone, a speaker heard as them, a chat or bench they own, and a Discord DM, whose thread names only its channel and is known
by its turns being theirs alone (`turns.owner_id`, which a shared channel's never have). So a statement over threads runs
while their chats, benches and turns are still there."""

from typing import LiteralString

_THREAD: LiteralString = """
    r.household_id = (SELECT household_id FROM people WHERE id = %(person)s) AND (
    r.thread IN ('person:' || %(person)s::bigint || ':web', 'push:' || %(person)s::bigint)
    OR starts_with(r.thread, 'device:speaker:' || %(person)s::bigint || ':')
    OR EXISTS (SELECT 1 FROM chats c WHERE c.owner_id = %(person)s AND r.thread = 'chat:' || c.id)
    OR EXISTS (SELECT 1 FROM benches b WHERE b.owner_id = %(person)s AND r.thread = 'bench:' || b.id)
    OR (starts_with(r.thread, 'discord:') AND EXISTS (
        SELECT 1 FROM turns t WHERE t.conversation_id = r.conversation_id AND t.owner_id = %(person)s)))"""
"""Whether the thread of row `r` is theirs alone."""

MESSAGES: LiteralString = f"DELETE FROM outbox r WHERE {_THREAD}"
THREADS: LiteralString = f"DELETE FROM conversation_threads r WHERE {_THREAD}"
WORK: LiteralString = ("DELETE FROM turn_work WHERE said_id IN "
                       "(SELECT id FROM turns WHERE speaker_id = %(person)s OR owner_id = %(person)s)")
