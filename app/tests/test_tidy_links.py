"""The idle-bench link sweep (`ashley.channels.link_sweep`): a bench nobody has used for a while, with most of its text pieces
in no link, gets link proposals from a cheap model, stored as findings and offered by `bench_read`; nothing on the bench
changes until the bench is opened, when they are made for her as one undoable step."""

from dataclasses import dataclass, field
from typing import Any, TypeVar

import pytest
from ashley import services
from ashley.conversations.conversations import Conversations
from ashley.inference.inference import Inference, NullInference
from ashley.inference.model import Prompt, Task
from ashley.settings import Settings
from ashley.channels import link_apply, link_sweep
from ashley.tidy import config
from ashley.tidy.offer import to_check
from ashley.workshop.commands import Command, Link
from ashley.workshop.model import By, Owner, Text, thread_of
from ashley.workshop.workshop import Applied, Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from pydantic import BaseModel
from test_postgres_lease_wiring import URL, clean as clean, started
from tidy_support import Bench, add, scenario

T = TypeVar("T", bound=BaseModel)
BODY = "Rafter cuts and the ridge height for the birdhouse roof, worked out from the plan."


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


def idle(idle_s: int) -> config.TidyConfig:
    """The tunables with the idle time a bench needs set to `idle_s`."""
    return config.load().model_copy(update={"link_idle_s": idle_s})


async def whole(bench: Bench) -> tuple[Any, ...]:
    view = await services.get(Workshop).read(bench.owner, bench.id)
    return view.pieces, view.links, view.recent, view.bench.last_changed_at


def test_an_idle_unlinked_bench_gets_proposals_that_wait_until_it_is_opened_and_then_go_in_as_one_undoable_step(
        db_url: str) -> None:
    async def body(bench: Bench) -> None:
        tunables = idle(0)
        ids = await notes(bench, 6)
        scripted = ScriptedLinks(reply={"links": [
            {"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "the cuts belong to the plan"},
            {"piece_id": ids[3], "other_piece_id": ids[2], "kind": "depends_on", "why": "it works from that config"},
            {"piece_id": ids[4], "other_piece_id": ids[0], "kind": "no_such_kind", "why": "made up"}]})
        services.register(Inference, scripted)
        shop = services.get(Workshop)
        before = await whole(bench)
        await link_sweep.tick(tunables)
        assert scripted.asked == ["bench_links"]
        assert [(f.piece_id, f.kind, f.by_piece_id, f.link_kind) for f in await bench.tidy.findings(bench.id)] == [
            (ids[1], "link", ids[0], "part_of"), (ids[3], "link", ids[2], "depends_on")]
        assert await whole(bench) == before                             # nothing on the bench has changed
        view = await shop.read(bench.owner, bench.id)
        assert await to_check(bench.tidy, bench.id, view.pieces, tunables) == []
        await link_sweep.tick(tunables)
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


def test_a_link_the_person_took_back_is_not_proposed_again(db_url: str) -> None:
    async def body(bench: Bench) -> None:
        tunables = idle(0)
        ids = await notes(bench, 6)
        reply = {"links": [{"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "w"}]}
        scripted = ScriptedLinks(reply=reply)
        services.register(Inference, scripted)
        shop = services.get(Workshop)
        await link_sweep.tick(tunables)
        assert await link_apply.apply_held(bench.owner, bench.id) == 1
        view = await shop.read(bench.owner, bench.id)
        await shop.undo_turn(bench.owner, bench.id, By(bench.owner.person_id), view.recent[-1].seq)
        await link_sweep.tick(tunables)                                   # used since, idle again, still unlinked
        assert scripted.asked == ["bench_links", "bench_links"]
        assert await link_apply.apply_held(bench.owner, bench.id) == 0

    scenario(db_url, body)


def test_a_linked_or_recently_used_bench_gets_none(db_url: str) -> None:
    async def body(bench: Bench) -> None:
        tunables = idle(0)
        ids = await notes(bench, 6)
        scripted = ScriptedLinks(reply={"links": [
            {"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "w"}]})
        services.register(Inference, scripted)
        await link_sweep.tick(idle(3600))                           # used a moment ago
        for a, b in ((0, 1), (2, 3), (4, 5)):
            await services.get(Workshop).apply(bench.owner, bench.id,
                                               Link(By(bench.owner.person_id), ids[a], "part_of", ids[b]))
        await link_sweep.tick(tunables)                                   # idle now, but every piece is linked
        assert scripted.asked == [] and await bench.tidy.findings(bench.id) == ()

    scenario(db_url, body)


def test_the_sweep_runs_only_under_its_lease() -> None:
    assert link_sweep.NAME == "bench_links"
    assert "bench_links" in started(Settings(database_url=URL, build_version="t"))


def test_a_failure_while_making_them_never_fails_the_opening_and_the_next_opening_makes_only_the_missing_links(
        db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def body(bench: Bench) -> None:
        ids = await notes(bench, 6)
        reply = {"links": [{"piece_id": ids[1], "other_piece_id": ids[0], "kind": "part_of", "why": "the cuts belong"},
                           {"piece_id": ids[3], "other_piece_id": ids[2], "kind": "depends_on", "why": "it needs it"}]}
        services.register(Inference, ScriptedLinks(reply=reply))
        shop = services.get(Workshop)
        await link_sweep.tick(idle(0))
        real, calls = shop.apply, list[Command]()

        async def second_fails(owner: Owner, bench_id: int, command: Command) -> Applied:
            calls.append(command)
            if len(calls) == 2:
                raise RuntimeError("the database went away")
            return await real(owner, bench_id, command)

        monkeypatch.setattr(shop, "apply", second_fails)
        assert await link_apply.apply_held(bench.owner, bench.id) == 0   # raises nothing: the bench still opens
        assert len((await shop.read(bench.owner, bench.id)).links) == 1  # the first link was made
        assert [f.dismissed for f in await bench.tidy.findings(bench.id)] == [False, False]   # both put back
        monkeypatch.setattr(shop, "apply", real)
        assert await link_apply.apply_held(bench.owner, bench.id) == 1   # only the missing one
        assert {(k.from_id, k.to_id) for k in (await shop.read(bench.owner, bench.id)).links} == {
            (ids[1], ids[0]), (ids[3], ids[2])}
        assert [f.dismissed for f in await bench.tidy.findings(bench.id)] == [True, True]
        talk = await services.get(Conversations).on_thread(bench.owner.household_id, thread_of(bench.id))
        assert talk is not None
        said = [t.text for t in talk.turns if t.author == "household"]
        assert "note 1, part of note 0 (the cuts belong)" in said[0] and "piece " not in said[0] + said[1]
        assert "note 3, depends on note 2 (it needs it)" in said[1] and "note 1" not in said[1]

    scenario(db_url, body)
