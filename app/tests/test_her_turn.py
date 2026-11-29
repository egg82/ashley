"""A change of hers to a bench made inside a turn carries that turn (`By.turn`) whichever tool makes it (a file, a
picture, a page she put up), so the turn's changes are shown beside her reply and undone together: `tainted.her()` inside
`tainted.bound`, tainted or not, and none outside a turn."""

import pytest
from ashley.tools import tainted
from ashley.workshop.model import By


@pytest.mark.xfail(strict=True, reason="a change of hers carries the turn she makes it in")
def test_her_carries_the_turn_she_works_in_tainted_or_not_and_none_outside_one() -> None:
    with tainted.bound(None, (1, 10)):
        assert tainted.her() == By(None, turn=10)
    with tainted.bound("web_search", (1, 11)):
        assert tainted.her() == By(None, outside=True, turn=11)
    with tainted.bound(None):
        assert tainted.her() == By(None)
    assert tainted.her() == By(None)
