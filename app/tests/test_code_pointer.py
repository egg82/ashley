"""Pointing at lines of a code piece: a Point at lines is accepted only on a code piece whose source is shown, kept by
the codec and on the bench as its line pointer while the piece stays at that version; her bench_point names the words."""

from ashley import services
from ashley.db.pool import PoolDatabase
from ashley.inference.model import ToolCall
from ashley.live.live import Live
from ashley.tools.bench_tools import BenchTools
from ashley.workshop import code_lines
from ashley.workshop import rules as workshop_rules
from ashley.workshop.code_lines import Lines
from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import Add, Edit, Point, Pointed
from ashley.workshop.decide import Accepted, Refused, replay
from ashley.workshop.model import HER, By, Owner, Text
from ashley.workshop.postgres import PostgresWorkshop
from ashley.workshop.reader import Passage
from ashley.workshop.rules import CIRCUIT_LANGUAGE, MODEL_LANGUAGE, Kind, Rules
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run
from live_support import FakeLive

RULES = Rules({"code": Kind("code", "stored", "Code", 500, "code", "text"),
               "model": Kind("model", "stored", "Model", 500, "code", MODEL_LANGUAGE),
               "circuit": Kind("circuit", "stored", "Circuit", 500, "code", CIRCUIT_LANGUAGE),
               "note": Kind("note", "stored", "Note", 100)},
              max_pieces=5, title_max_chars=20, recent_commands=10, undo_window=100)
BODY = "def a():\n    return 1\n\ndef b():\n    return 1\n"


def _point(kind: str, lines: Lines | None, body: str = BODY) -> Accepted | Refused:
    *_, got = replay((Add(By(7), kind, Text("t", body)), Point(HER, 1, 1, None, None, lines)), RULES)
    return got


def _reason(kind: str, lines: Lines | None, body: str = BODY) -> str:
    got = _point(kind, lines, body)
    return got.reason if isinstance(got, Refused) else "accepted"


def test_a_quote_names_every_line_it_has_characters_of_and_only_where_it_occurs_once() -> None:
    assert code_lines.locate(BODY, "def a") == Lines(1, 1)
    assert code_lines.locate(BODY, "def b():\n    return 1\n") == Lines(4, 5)
    assert code_lines.locate(BODY, "\ndef b") == Lines(4, 4)
    assert code_lines.locate(BODY, "1\n\ndef b") == Lines(2, 4)
    for quote in ("return 1", "nowhere", "", "\n", "\n\n"):
        assert code_lines.locate(BODY, quote) is None, repr(quote)


def test_lines_are_pointed_at_only_on_shown_source_and_only_inside_it() -> None:
    got = _point("code", Lines(2, 5))
    assert isinstance(got, Accepted) and got.effect == Pointed(1, 1, None, None, Lines(2, 5))
    assert _reason("code", None) == "accepted"
    for bad in (Lines(0, 1), Lines(3, 2), Lines(5, 6)):
        assert _reason("code", bad) == "bad_passage", bad
    assert _reason("code", Lines(1, 1), "") == "bad_passage"
    for kind in ("model", "circuit", "note"):
        assert _reason(kind, Lines(1, 1)) == "not_reader", kind
    assert _reason("circuit", None) == "not_reader"
    *_, passage = replay((Add(By(7), "code", Text("t", BODY)), Point(HER, 1, 1, Passage(0, 0, 1))), RULES)
    assert isinstance(passage, Refused) and passage.reason == "not_reader"


def test_the_codec_keeps_lines_and_reads_a_point_logged_before_them_as_none() -> None:
    point, pointed = Point(HER, 3, 2, None, None, Lines(12, 18)), Pointed(3, 2, None, None, Lines(12, 18))
    assert decode_command(encode_command(point), HER) == point and decode_effect(encode_effect(pointed)) == pointed
    old_point = {k: v for k, v in encode_command(Point(HER, 3, 2, None, "p")).items() if k != "lines"}
    old_pointed = {k: v for k, v in encode_effect(Pointed(3, 2, None, "p")).items() if k != "lines"}
    assert decode_command(old_point, HER) == Point(HER, 3, 2, None, "p")
    assert decode_effect(old_pointed) == Pointed(3, 2, None, "p")


def test_her_point_marks_lines_of_a_code_piece_until_it_changes(db_url: str) -> None:
    home = household(db_url)
    alana = Owner(home, person(db_url, home))

    async def scenario() -> None:
        database = PoolDatabase(db_url)
        await database.open()
        services.register(Live, FakeLive())
        services.register(Workshop, PostgresWorkshop(database, workshop_rules.load()))
        try:
            shop = services.get(Workshop)
            bench = await shop.open(alana, "code")
            hers = BenchTools(alana.household_id, alana.person_id, bench.id)
            for kind in ("code", "model", "circuit", "note"):
                added = Add(HER, kind, Text(kind, BODY))
                assert (await shop.apply(alana, bench.id, added)).outcome == "accepted", kind

            def point(piece: int, quote: str) -> ToolCall:
                return ToolCall("p", "bench_point", {"piece_id": piece, "quote": quote})

            assert not (await hers.call(point(1, "def b():\n    return 1"))).is_error
            pointer = (await shop.read(alana, bench.id)).pointers[1]
            assert (pointer.version, pointer.lines, pointer.passage, pointer.part) == (1, Lines(4, 5), None, None)
            for bad in ("return 1", "nowhere"):
                got = await hers.call(point(1, bad))
                assert got.is_error and got.content.startswith("bad_arguments: quote must occur exactly once"), bad
            for folded in (2, 3):
                got = await hers.call(point(folded, "def a"))
                assert got.is_error and got.content.startswith("bad_arguments: this piece's source is folded away"), folded
            note = await hers.call(point(4, "def a"))
            assert note.is_error and note.content.startswith("not_reader:")
            assert (await shop.read(alana, bench.id)).pointers[1].seq == pointer.seq

            assert not (await hers.call(point(1, ""))).is_error
            assert 1 not in (await shop.read(alana, bench.id)).pointers
            assert not (await hers.call(point(1, "def a"))).is_error
            edited = Edit(HER, 1, 1, Text("code", "x = 1"))
            assert (await shop.apply(alana, bench.id, edited)).outcome == "accepted"
            view = await shop.read(alana, bench.id)
            assert view.pointers[1].version != next(p.version for p in view.pieces if p.id == 1)
        finally:
            await database.close()

    run(scenario())
