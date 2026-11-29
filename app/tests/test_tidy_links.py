"""The idle-bench link sweep (`ashley.tidy.link_sweep`): a bench nobody has used for a while, with most of its text pieces
in no link, gets link proposals from a cheap model, stored as findings and offered by `bench_read`; nothing on the bench
changes until the bench is opened, when they are made for her as one undoable step."""

from dataclasses import dataclass, field
from typing import Any, TypeVar

import pytest
from ashley import services
from ashley.inference.inference import Inference, NullInference
from ashley.inference.model import Prompt, Task
from ashley.settings import Settings
from ashley.workshop.commands import Link
from ashley.workshop.model import By, Text
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from pydantic import BaseModel
from test_postgres_lease_wiring import URL, clean as clean, started
from tidy_support import Bench, add, scenario

T = TypeVar("T", bound=BaseModel)
BODY = "Rafter cuts and the ridge height for the birdhouse roof, worked out from the plan."
NOT_BUILT = "the idle-bench link sweep is not built yet"


@dataclass
class ScriptedLinks(NullInference):
    """Answers every call with `reply` (a dict the call's output model reads); keeps the tasks asked."""

    reply: dict[str, Any] = field(default_factory=lambda: {"links": []})
    asked: list[Task] = field(default_factory=list[Task])

    async def generate(self, task: Task, prompt: Prompt, output: type[T], *, conversation_id: int | None = None) -> T:
        self.asked.append(task)
        return output.model_validate(self.reply)


async def notes(bench: Bench, count: int) -> list[int]:
    return [await add(bench, "note", Text(f"note {i}", f"{BODY} Part {i}.")) for i in range(count)]


def sweep(idle_s: int) -> Any:
    """The sweep module, and the tunables with its idle time set to `idle_s`."""
    from ashley.tidy import config, link_sweep
    return link_sweep, config.load().model_copy(update={"link_idle_s": idle_s})


async def whole(bench: Bench) -> tuple[Any, ...]:
    view = await services.get(Workshop).read(bench.owner, bench.id)
    return view.pieces, view.links, view.recent, view.bench.last_changed_at


@pytest.mark.xfail(strict=True, reason=NOT_BUILT)
def test_an_idle_unlinked_bench_gets_proposals_that_wait_until_it_is_opened_and_then_go_in_as_one_undoable_step(
        db_url: str) -> None:
    async def body(bench: Bench) -> None:
        link_sweep, config = sweep(0)
        from ashley.tidy import link_apply
        from ashley.tidy.offer import to_check
        ids = await notes(bench, 6)
        scripted = ScriptedLinks(reply={"links": [
            {"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "the cuts belong to the plan"},
            {"piece_id": ids[3], "other_piece_id": ids[2], "kind": "depends_on", "why": "it works from that config"},
            {"piece_id": ids[4], "other_piece_id": ids[0], "kind": "no_such_kind", "why": "made up"}]})
        services.register(Inference, scripted)
        shop = services.get(Workshop)
        before = await whole(bench)
        await link_sweep.tick(config)
        assert scripted.asked == ["bench_links"]
        assert [(f.piece_id, f.kind, f.by_piece_id, f.link_kind) for f in await bench.tidy.findings(bench.id)] == [
            (ids[1], "link", ids[0], "part_of"), (ids[3], "link", ids[2], "depends_on")]
        assert await whole(bench) == before                             # nothing on the bench has changed
        view = await shop.read(bench.owner, bench.id)
        assert await to_check(bench.tidy, bench.id, view.pieces, config) == []
        await link_sweep.tick(config)
        assert scripted.asked == ["bench_links"]                        # read once since the bench was last used
        assert await link_apply.apply_held(bench.owner, bench.id) == 2
        assert await link_apply.apply_held(bench.owner, bench.id) == 0  # a second opening makes none
        view = await shop.read(bench.owner, bench.id)
        assert {(k.from_id, k.kind, k.to_id) for k in view.links} == {(ids[1], "part_of", ids[0]), (ids[3], "depends_on", ids[2])}
        turns = {r.by.turn for r in view.recent if r.by.turn is not None}
        assert len(turns) == 1 and all(r.by.person_id is None for r in view.recent[-2:])
        undone = await shop.undo_turn(bench.owner, bench.id, By(bench.owner.person_id), view.recent[-1].seq)
        assert len(undone.undone) == 2 and (await shop.read(bench.owner, bench.id)).links == ()

    scenario(db_url, body)


@pytest.mark.xfail(strict=True, reason=NOT_BUILT)
def test_a_link_the_person_took_back_is_not_proposed_again(db_url: str) -> None:
    async def body(bench: Bench) -> None:
        link_sweep, config = sweep(0)
        from ashley.tidy import link_apply
        ids = await notes(bench, 6)
        reply = {"links": [{"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "w"}]}
        scripted = ScriptedLinks(reply=reply)
        services.register(Inference, scripted)
        shop = services.get(Workshop)
        await link_sweep.tick(config)
        assert await link_apply.apply_held(bench.owner, bench.id) == 1
        view = await shop.read(bench.owner, bench.id)
        await shop.undo_turn(bench.owner, bench.id, By(bench.owner.person_id), view.recent[-1].seq)
        await link_sweep.tick(config)                                   # used since, idle again, still unlinked
        assert scripted.asked == ["bench_links", "bench_links"]
        assert await link_apply.apply_held(bench.owner, bench.id) == 0

    scenario(db_url, body)


@pytest.mark.xfail(strict=True, reason=NOT_BUILT)
def test_a_linked_or_recently_used_bench_gets_none(db_url: str) -> None:
    async def body(bench: Bench) -> None:
        link_sweep, config = sweep(0)
        ids = await notes(bench, 6)
        scripted = ScriptedLinks(reply={"links": [
            {"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "w"}]})
        services.register(Inference, scripted)
        await link_sweep.tick(sweep(3600)[1])                           # used a moment ago
        for a, b in ((0, 1), (2, 3), (4, 5)):
            await services.get(Workshop).apply(bench.owner, bench.id,
                                               Link(By(bench.owner.person_id), ids[a], "part_of", ids[b]))
        await link_sweep.tick(config)                                   # idle now, but every piece is linked
        assert scripted.asked == [] and await bench.tidy.findings(bench.id) == ()

    scenario(db_url, body)


@pytest.mark.xfail(strict=True, reason=NOT_BUILT)
def test_the_sweep_runs_only_under_its_lease() -> None:
    from ashley.tidy import link_sweep
    assert link_sweep.NAME == "bench_links"
    assert "bench_links" in started(Settings(database_url=URL, build_version="t"))
