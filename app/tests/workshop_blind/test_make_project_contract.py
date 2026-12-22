"""`POST /api/chats/{id}/project`, written from its docstring and `decisions/channels.md`: the chat's own bench becomes
a listed project as it stands, or a chat with none gets a new one."""

from ashley.api.chats_models import ChatSummary
from ashley.api.workshop_models import BenchList
from ashley.workshop import rules
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from filing_support import (add, box as box, chat_of, detail, do, drawn, dropped, everything, her, make, new_chat,
                            picture, settled, turn_in)
from respond_support import ALANA, Fakes, wired as wired
from test_chat_own_pieces import Box


def listed(client: TestClient) -> list[tuple[int, str]]:
    return [(b.id, b.title) for b in BenchList.model_validate(client.get("/api/benches").json()).benches]


def test_the_chats_own_bench_is_listed_under_the_title_with_everything_on_it(
        box: Box, db_url: str, wired: Fakes) -> None:
    client = box(ALANA)
    chat = new_chat(client, title="Plans")
    her(client, wired, chat, "c-hers")
    link, upload = dropped(client, chat)
    bench = link.bench_id
    keep = add(client, bench, "c-keep", turn_in(db_url, chat))
    gone = add(client, bench, "c-shelved")
    do(client, bench, type="link", from_id=keep, kind="part_of", to_id=upload.piece_id)
    do(client, bench, type="save", piece_id=keep)
    do(client, bench, type="archive", piece_id=gone)
    before, held, draws = detail(client, bench), picture(client, bench), drawn(client, chat, bench)
    benches = len(everything(db_url)["benches"])
    assert listed(client) == []

    response = make(client, chat, "  Shed roof  ")

    assert response.status_code == 200, response.text
    got = ChatSummary.model_validate(response.json())
    assert (got.id, got.title, got.bench_id) == (chat, "Plans", bench)
    after = detail(client, bench)
    assert (after.bench.title, after.bench.bench_listed, after.bench.closed_at) == ("Shed roof", True, None)
    assert settled(after.pieces) == settled(before.pieces)
    assert (after.shelf, after.links, after.saved) == (before.shelf, before.links, before.saved)
    assert picture(client, bench) == held and drawn(client, chat, bench) == draws
    assert listed(client) == [(bench, "Shed roof")] and len(everything(db_url)["benches"]) == benches


def test_a_chat_with_nothing_made_gets_a_new_listed_bench_and_works_on_it(box: Box, wired: Fakes) -> None:
    client = box(ALANA)
    chat = new_chat(client)

    response = make(client, chat, "Garden")

    assert response.status_code == 200, response.text
    bench = ChatSummary.model_validate(response.json()).bench_id
    assert bench is not None and listed(client) == [(bench, "Garden")]
    assert detail(client, bench).pieces == [] and chat_of(client, chat).bench_id == bench
    her(client, wired, chat, "c-first")
    assert list(picture(client, bench)["layout"]) == ["c-first"]


def test_a_long_title_is_cut_to_the_workshops_length_on_either_path(box: Box) -> None:
    client = box(ALANA)
    cap = rules.load().title_max_chars
    with_bench = new_chat(client)
    bench = dropped(client, with_bench)[0].bench_id

    for chat in (with_bench, new_chat(client)):
        response = make(client, chat, "  " + "x" * (cap + 30) + "  ")
        assert response.status_code == 200, response.text

    assert [title for _, title in listed(client)] == ["x" * cap] * 2
    assert chat_of(client, with_bench).bench_id == bench
