"""`check_again` says it changed something only where it set the next check: an errand that has ended sets none."""

import asyncio
from collections.abc import Iterator
from datetime import datetime

import pytest
from ashley import services
from ashley.inference.model import ToolCall, ToolResult
from ashley.senses.wakes import NullWakes, Wakes
from ashley.tools.errand_step import ErrandStepTools


class Following(NullWakes):
    def __init__(self, ended: bool) -> None:
        self._ended = ended

    async def follow_up(self, household_id: int, wake_id: int, due_at: datetime, plan: str) -> int | None:
        return None if self._ended else wake_id + 1


@pytest.fixture
def ended() -> Iterator[None]:
    yield
    services.unregister(Wakes)


def check(wakes: Wakes) -> ToolResult:
    services.register(Wakes, wakes)
    return asyncio.run(ErrandStepTools(1, 7).call(ToolCall("c", "check_again", {"minutes": 10, "plan": "look at six"})))


@pytest.mark.xfail(strict=True, reason="what a tool changed is shown beside her reply")
@pytest.mark.changes("check_again")
@pytest.mark.usefixtures("ended")
def test_a_next_check_set_says_it_changed_something_and_an_errand_that_has_ended_does_not() -> None:
    assert check(Following(ended=False)).changed is True
    over = check(Following(ended=True))
    assert over.is_error and over.changed is False
