"""Pointing at a region of an image piece: a Point at a region is accepted only on an image and only inside the picture,
and kept by the codec."""

from ashley.workshop.codec import decode_command, decode_effect, encode_command, encode_effect
from ashley.workshop.commands import Add, Point, Pointed
from ashley.workshop.decide import Accepted, Refused, replay
from ashley.workshop.model import HER, By, Text
from ashley.workshop.picture_region import Region
from ashley.workshop.rules import Kind, Rules
from ashley.workshop.stored_file import StoredFile, body_of

RULES = Rules({"image": Kind("image", "large", "Image", 500, "image", None),
               "file": Kind("file", "large", "File", 500, "file", None),
               "code": Kind("code", "stored", "Code", 500, "code", "text"),
               "note": Kind("note", "stored", "Note", 100)},
              max_pieces=5, title_max_chars=20, recent_commands=10, undo_window=100)
PICTURE = body_of(StoredFile("a" * 64, 1, "image/png", "p.png"))
PART = Region(0.5, 0.25, 0.5, 0.75)


def _point(kind: str, region: Region | None, body: str = PICTURE) -> Accepted | Refused:
    *_, got = replay((Add(By(7), kind, Text("t", body)), Point(HER, 1, 1, None, None, None, region)), RULES)
    return got


def _reason(kind: str, region: Region | None, body: str = PICTURE) -> str:
    got = _point(kind, region, body)
    return got.reason if isinstance(got, Refused) else "accepted"


def test_a_region_is_pointed_at_only_on_an_image_and_only_inside_it() -> None:
    got = _point("image", PART)
    assert isinstance(got, Accepted) and got.effect == Pointed(1, 1, None, None, None, PART)
    assert _reason("image", None) == "accepted"
    for bad in (Region(-0.1, 0, 0.5, 0.5), Region(0, -0.1, 0.5, 0.5), Region(0, 0, 0, 0.5), Region(0, 0, 0.5, 0),
                Region(0.6, 0, 0.5, 0.5), Region(0, 0.6, 0.5, 0.5)):
        assert _reason("image", bad) == "bad_passage", bad
    for kind in ("note", "code"):
        assert _reason(kind, PART, "words") == "not_reader", kind
    text_file = body_of(StoredFile("a" * 64, 1, "text/plain", "p.txt"))
    assert _reason("file", PART, text_file) == "not_reader"


def test_the_codec_keeps_a_region_and_reads_a_point_logged_before_regions_as_none() -> None:
    point, pointed = Point(HER, 3, 2, None, None, None, PART), Pointed(3, 2, None, None, None, PART)
    assert decode_command(encode_command(point), HER) == point and decode_effect(encode_effect(pointed)) == pointed
    old_point = {k: v for k, v in encode_command(Point(HER, 3, 2, None, "p")).items() if k != "region"}
    old_pointed = {k: v for k, v in encode_effect(Pointed(3, 2, None, "p")).items() if k != "region"}
    assert decode_command(old_point, HER) == Point(HER, 3, 2, None, "p")
    assert decode_effect(old_pointed) == Pointed(3, 2, None, "p")
