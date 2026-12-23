"""What a person and another of their household said, on every kind of thread, and what she remembers of it: rows for the
erasure's tests, each marked with what erasing the person does to it."""

import json
from dataclasses import dataclass

from people_erase_rows_support import Row, Seeds

THEN = "2026-01-01T00:00Z"


@dataclass(frozen=True)
class Said:
    """A turn of theirs that goes with them, one that stays, and their bench."""

    private: Row
    shared: Row
    bench: int


def talk(seeds: Seeds, household: int, person: int, other: int, device: int) -> Said:
    """Their chat of two conversations, the threads of theirs and of the household's, a conversation shared with `other`,
    and the facts."""
    whose = {"household_id": household, "owner_id": person}
    bench = seeds.put("benches", **whose, title="t")["id"]
    chat = seeds.put("chats", person, **whose, title="t", bench_id=bench)["id"]
    first, second = (seeds.put_emptied("conversations", person, ("chat_id",), household_id=household, kind="chat",
                                       thread=thread, chat_id=chat)["id"] for thread in (f"person:{person}:web", f"chat:{chat}"))
    for conversation in (first, second):
        seeds.put("conversation_participants", person, household_id=household, conversation_id=conversation, person_id=person)
        seeds.put("memory_writes", household_id=household, conversation_id=conversation)
    _turn(seeds, second, person, household, author="person", speaker_id=person, owner_id=person)
    said = _alone(seeds, household, person, first, bench, device)
    _threads(seeds, household, person, first, chat, bench, device)
    together = _together(seeds, household, person, other)
    _facts(seeds, household, person, other, said.private, together)
    return said


def _turn(seeds: Seeds, conversation: int, erased_with: int | None, household: int, **values: object) -> Row:
    return seeds.put("turns", erased_with, **{
        "household_id": household, "conversation_id": conversation, "text": "x", "visibility": "private", **values})


def _alone(seeds: Seeds, household: int, person: int, talk: int, bench: int, device: int) -> Said:
    """The turns of a conversation nobody else took part in, and what hangs on them."""
    within = {"household_id": household, "conversation_id": talk}
    said = _turn(seeds, talk, person, household, author="person", speaker_id=person, owner_id=person)
    shared = _turn(seeds, talk, None, household, author="person", speaker_id=person, visibility="shared")
    _turn(seeds, talk, person, household, author="ashley", owner_id=person, answers=said["id"],
          shown=json.dumps([{"person": person}]))
    seeds.put_emptied("turns", person, ("answers",), **within, author="ashley", text="x", visibility="shared",
                      answers=said["id"], shown=json.dumps([{"person": person}]))
    seeds.put_emptied("turns", person, ("carried_from",), **within, author="person", speaker_id=person, text="x",
                      visibility="shared", carried_from=said["id"])
    _turn(seeds, talk, person, household, author="person")
    _turn(seeds, talk, person, household, author="household", owner_id=person)
    for turn in (said, shared):
        seeds.put("turn_work", person, **within, said_id=turn["id"], holder="h", claimed_until=THEN,
                  checkpoint=json.dumps({"person": person}))
    house = seeds.put("benches", household_id=household, device_id=device, title="house")["id"]
    for on in (bench, house):
        seeds.put("bench_commands", household_id=household, bench_id=on, seq=1, person_id=person, command="{}",
                  outcome="accepted", effect="{}")
    seeds.put("automation_shadows", household_id=household, bench_id=bench, install_seq=1, piece_id=1, version=1,
              person_id=person, started_at=THEN, ends_at="2026-01-02T00:00Z")
    _made(seeds, household, person, said, shared, bench, house)
    return Said(said, shared, bench)


def _made(seeds: Seeds, household: int, person: int, said: Row, shared: Row, bench: int, house: int) -> None:
    """Code runs and looks asked for in a turn that goes and in one that stays. One run is on the household's bench."""
    def on(turn: Row) -> dict[str, object]:
        return {"household_id": household, "conversation_id": turn["conversation_id"], "turn_id": turn["id"]}
    ran = {"language": "python", "script": "s", "stdin": "", "files": "{}"}
    placed = {"bench_seq": 1, "piece_id": 1, "piece_version": 1}
    for turn, goes in ((said, person), (shared, None)):
        seeds.put("code_runs", goes, **on(turn), **ran, call_id="c")
        seeds.put("bench_looks", goes, **on(turn), call_id="c", sha256="a" * 64, media_type="image/png", size=1)
    seeds.put("code_runs", person, **on(said), **ran, **placed, call_id="own", bench_id=bench)
    seeds.put_emptied("code_runs", person, ("conversation_id", "turn_id", "call_id"), **on(said), **ran, **placed,
                      call_id="house", bench_id=house)


def _threads(seeds: Seeds, household: int, person: int, talk: int, chat: int, bench: int, device: int) -> None:
    """Every kind of thread, with a message waiting on each: theirs go, and one another person could read stays."""
    def thread(name: str, conversation: int, erased_with: int | None) -> None:
        within = {"household_id": household, "conversation_id": conversation, "thread": name}
        seeds.put("conversation_threads", erased_with, **within)
        seeds.put("outbox", erased_with, **within, medium="text", body="b")

    for name in (f"person:{person}:web", f"push:{person}", f"device:speaker:{person}:media.den", f"chat:{chat}",
                 f"bench:{bench}"):
        thread(name, talk, person)
    for name in (f"device:{device}", f"person:{person}9:web", f"device:speaker:{person}9:media.den"):
        thread(name, talk, None)
    for name, visibility, owner, goes in ((f"discord:dm{person}", "private", person, person),
                                          (f"discord:room{person}", "shared", None, None)):
        held = seeds.put("conversations", household_id=household, kind="chat", thread=name)["id"]
        seeds.put("conversation_participants", person, household_id=household, conversation_id=held, person_id=person)
        said = _turn(seeds, held, goes, household, author="person", speaker_id=person, owner_id=owner, visibility=visibility)
        thread(name, held, goes)
        seeds.put("outbox", goes, household_id=household, conversation_id=held, thread=f"device:{device}", medium="text",
                  body="b", answers=said["id"])


def _together(seeds: Seeds, household: int, person: int, other: int) -> Row:
    """Private and shared turns of both in one conversation; the person's shared turn. One private to nobody is on both
    their pages, so it stays, as does one of theirs that is private to `other`."""
    talk = seeds.put("conversations", household_id=household, kind="chat")["id"]
    for who in (person, other):
        seeds.put("conversation_participants", who, household_id=household, conversation_id=talk, person_id=who)
        asked = _turn(seeds, talk, who, household, author="person", speaker_id=who, owner_id=who)
        _turn(seeds, talk, who, household, author="ashley", owner_id=who, answers=asked["id"])
    _turn(seeds, talk, None, household, author="person")
    _turn(seeds, talk, None, household, author="person", speaker_id=person)
    _turn(seeds, talk, other, household, author="person", speaker_id=person, owner_id=other)
    _turn(seeds, talk, None, household, author="person", speaker_id=other, visibility="shared")
    nobodys = seeds.put("conversations", household_id=household, kind="chat")["id"]
    _turn(seeds, nobodys, None, household, author="person")
    return _turn(seeds, talk, None, household, author="person", speaker_id=person, visibility="shared")


def _facts(seeds: Seeds, household: int, person: int, other: int, private: Row, shared: Row) -> None:
    """`fact`'s first argument is whose erasure deletes it, or with `empties` makes those columns null."""
    def fact(goes: int | None, empties: tuple[str, ...] = (), source: Row = shared, **values: object) -> int:
        row = {"household_id": household, "visibility_stated": False, "kind": "other", "standing": False, "text": "x",
               "source_conversation_id": source["conversation_id"], "source_turn_id": source["id"], "valid_from": THEN,
               **values}
        if empties:
            assert goes is not None
            return int(seeds.put_emptied("facts", goes, empties, **row)["id"])
        made = seeds.put("facts", goes, **row)
        return int(made["id"])

    for visibility in ("private", "discreet"):
        fact(person, owner_id=person, visibility=visibility)
        fact(person, owner_id=person, about_id=other, visibility=visibility)
        fact(other, owner_id=other, about_id=person, visibility=visibility)
    fact(person, about_id=person, visibility="shared")
    fact(person, about_id=person, owner_id=person, visibility="shared", source=private)
    fact(other, ("owner_id",), owner_id=other, about_id=person, visibility="shared")
    fact(None, visibility="shared")
    for visibility in ("shared", "members"):
        fact(person, ("owner_id",), owner_id=person, about_id=other, visibility=visibility)
    fact(person, ("owner_id", "source_turn_id"), owner_id=person, visibility="shared", source=private)
    fact(person, ("source_turn_id",), visibility="shared", source=private)
    newest = fact(None, visibility="shared")
    between = fact(person, owner_id=person, visibility="private", valid_to=THEN, superseded_by=newest)
    fact(person, ("superseded_by",), visibility="shared", valid_to=THEN, superseded_by=between)
    fact(person, owner_id=person, visibility="private", valid_to=THEN, superseded_by=newest)
