"""`Lexicon.respell_spans`: `respell` is its first element, and untouched characters map back to themselves."""

import re

from hypothesis import given
from hypothesis import strategies as st

from ashley.channels.lexicon import Lexicon, original_offset

WORDS = {"Ashley": "Ash lee", "Qi": "Chee", "O'Neil": "Oh Neel", "x": "ecks", "Zoë": "Z", "kiosk": "kee osk"}
LEXICON = Lexicon(WORDS)
PIECES = st.sampled_from([*WORDS, "a", "Ash", "Qix", "Q", " ", ", ", ".", "-", "\n", "ë", "O'N"])
TEXT = st.lists(PIECES, max_size=20).map("".join)
LEXICONS = st.dictionaries(st.from_regex(r"[A-Za-z]{1,6}", fullmatch=True), st.text("abc -", min_size=1, max_size=8).filter(str.strip), max_size=4)


@given(TEXT)
def test_respell_is_the_first_element(text: str) -> None:
    assert LEXICON.respell_spans(text)[0] == LEXICON.respell(text)


@given(LEXICONS, TEXT)
def test_untouched_characters_land_on_themselves(words: dict[str, str], text: str) -> None:
    out, spans = Lexicon(words).respell_spans(text)
    replaced = {i for s in spans for i in range(s.start, s.end)}
    for i, ch in enumerate(out):
        if i not in replaced:
            assert text[original_offset(spans, i)] == ch
    assert original_offset(spans, len(out)) == len(text)
    for s in spans:
        assert (original_offset(spans, s.start), original_offset(spans, s.end)) == (s.original_start, s.original_end)


def test_a_replaced_word_maps_to_the_real_one() -> None:
    out, spans = LEXICON.respell_spans("Hi Ashley, ok")
    assert out == "Hi Ash lee, ok"
    assert [out[s.start : s.end] for s in spans] == ["Ash lee"]
    assert original_offset(spans, out.index(",")) == "Hi Ashley, ok".index(",")


def test_every_real_entry_in_a_sentence() -> None:
    text = " ".join(WORDS) + "!"
    out, spans = LEXICON.respell_spans(text)
    assert len(spans) == len(WORDS) and re.fullmatch(r".*!", out)
    assert text[original_offset(spans, len(out) - 1)] == "!"
