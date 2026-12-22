"""A model script filed with its chat still finds the parts it was written for: through the real filing and the real
run's inputs, each number a script may say names in `inputs.json` the file it was written for, or why none can be told."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from bench_run_support import OK, RULES, Box, code, world
from ashley import services
from ashley.chats.postgres import PostgresChats
from ashley.db.pool import PoolDatabase
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.runs.model import Job
from ashley.workshop.bench_file import add_file
from ashley.workshop.commands import Add, Archive, Command, Edit, Remove, Run
from ashley.workshop.model import By, Owner, Text
from ashley.workshop.run_piece import run_piece
from ashley.workshop.workshop import Workshop
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import household, person, run
from test_model_inputs import STL, real

SCRIPT = "show(existing(1))"


@dataclass(frozen=True)
class Shop:
    """One owner's benches, and the sandbox their runs reach."""

    who: Owner
    box: Box
    chats: PostgresChats
    database: PoolDatabase

    async def do(self, bench: int, command: Command) -> int:
        applied = await services.get(Workshop).apply(self.who, bench, command)
        assert applied.outcome == "accepted"
        return applied.piece_id or 0

    async def part(self, bench: int, name: str) -> int:
        _, applied = await add_file(self.who, bench, By(self.who.person_id), real(STL), name, "", RULES)
        assert applied.outcome == "accepted" and applied.piece_id is not None
        return applied.piece_id

    async def script(self, bench: int) -> int:
        return await self.do(bench, code(self.who, SCRIPT))

    async def chat(self) -> int:
        """A loose chat's own bench."""
        chat = await self.chats.create(self.who.household_id, self.who.person_id, "clip")
        bench = await services.get(Workshop).open_for_chat(self.who, chat.id, "clip", listed=False)
        assert bench is not None
        return bench.id

    async def project(self, *parts: str) -> int:
        bench = (await services.get(Workshop).open(self.who, "shed")).id
        for name in parts:
            await self.part(bench, name)
        return bench

    async def file(self, bench: int, into: int) -> dict[str, int]:
        """File it; the project's pieces, shelved ones too, by title."""
        assert (await services.get(Workshop).file(self.who, bench, into)).outcome == "filed"
        view = await services.get(Workshop).read(self.who, into)
        return {p.text.title: p.id for p in (*view.pieces, *view.shelf)}

    async def edit(self, bench: int, piece: int, version: int = 1) -> None:
        await self.do(bench, Edit(By(self.who.person_id), piece, version, Text("sum", SCRIPT + "  # thicker")))

    async def ran(self, bench: int, piece: int, version: int = 1, inputs: list[int] | None = None) -> Job:
        got = await run_piece(self.who, bench, Run(By(self.who.person_id), piece, version, "build123d"), inputs=inputs)
        assert got.finished is not None
        return self.box.jobs[-1]


@asynccontextmanager
async def shop(url: str) -> AsyncGenerator[Shop]:
    home = household(url)
    box = Box(outputs=[OK], offered=("python", "build123d"))
    async with world(url, box) as made:
        services.register(ObjectStore, MemoryStore())
        try:
            yield Shop(Owner(home, person(url, home)), box, PostgresChats(made.database), made.database)
        finally:
            services.unregister(ObjectStore)


def index_of(job: Job) -> dict[str, Any]:
    return json.loads(job.files["inputs.json"]) if "inputs.json" in job.files else {"items": [], "left_out": []}


def found(job: Job, number: int) -> str | None:
    """The name of the file `existing(number)` opens, as `ashley_cad` looks it up; None when it fails."""
    item = next((i for i in index_of(job)["items"] if i["piece"] == number), None)
    assert item is None or item["file"].removeprefix("inputs/") in job.inputs
    return None if item is None else item["name"]


def why(job: Job, number: int) -> str:
    """What the failed `existing(number)` says of it."""
    (entry,) = [i for i in index_of(job)["left_out"] if i["piece"] == number]
    return f'{entry["name"]} ({entry["why"]})'


def test_a_filed_script_finds_its_part_where_the_project_has_one_of_that_number(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            own = await s.chat()
            assert await s.part(own, "clip.stl") == 1
            await s.script(own)
            before = await s.ran(own, 2)
            assert found(before, 1) == "clip.stl"
            project = await s.project("base.stl")
            ids = await s.file(own, project)
            job = await s.ran(project, ids["sum"])
            assert job.script == SCRIPT
            assert found(job, 1) == "clip.stl"

    run(scenario())


async def filed_clip(s: Shop, *parts: str) -> tuple[int, dict[str, int]]:
    """A chat's part 1 and its script, filed into a project holding `parts`: the project, and its pieces by title."""
    own = await s.chat()
    assert await s.part(own, "clip.stl") == 1
    await s.script(own)
    project = await s.project(*parts)
    return project, await s.file(own, project)


def test_an_edited_script_is_refused_a_number_both_benches_gave_a_part_and_told_what_to_say(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl", "lid.stl")
            await s.edit(project, ids["sum"])
            for named in (None, [1], [ids["clip.stl"]]):
                job = await s.ran(project, ids["sum"], 2, named)
                assert found(job, 1) is None
                said = why(job, 1)
                assert said.startswith("clip.stl (") and "base.stl has been piece 1" in said
                assert f"existing({ids['clip.stl']})" in said and "new piece" in said
            job = await s.ran(project, ids["sum"], 2)
            assert (found(job, ids["clip.stl"]), found(job, 2)) == ("clip.stl", "lid.stl")
            again = await s.script(project)
            assert found(await s.ran(project, again), 1) == "base.stl"

    run(scenario())


def test_an_edited_script_keeps_a_number_no_part_of_the_project_has_had(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            own = await s.chat()
            await s.part(own, "clip.stl")
            await s.script(own)
            project = await s.project()
            await s.do(project, Add(By(s.who.person_id), "note", Text("n", "x")))
            ids = await s.file(own, project)
            await s.edit(project, ids["sum"])
            assert found(await s.ran(project, ids["sum"], 2), 1) == "clip.stl"

    run(scenario())


def test_an_edited_script_is_refused_the_number_of_a_project_part_that_has_gone(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl")
            await s.edit(project, ids["sum"])
            await s.do(project, Remove(By(s.who.person_id), 1))
            job = await s.ran(project, ids["sum"], 2)
            assert found(job, 1) is None and "base.stl has been piece 1" in why(job, 1)

    run(scenario())


def test_a_filed_part_gone_since_is_never_the_projects_part_of_that_number(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            for gone in (Archive, Remove):
                project, ids = await filed_clip(s, "base.stl")
                await s.do(project, gone(By(s.who.person_id), ids["clip.stl"]))
                job = await s.ran(project, ids["sum"])
                assert found(job, 1) is None
                assert f"piece {ids['clip.stl']}, which has been archived or removed since" in why(job, 1)

    run(scenario())


def test_a_part_removed_before_the_filing_is_never_the_projects_part_of_that_number(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            own = await s.chat()
            part = await s.part(own, "clip.stl")
            await s.script(own)
            await s.do(own, Remove(By(s.who.person_id), part))
            project = await s.project("base.stl")
            ids = await s.file(own, project)
            job = await s.ran(project, ids["sum"])
            assert found(job, 1) is None and "off the chat's bench when this script was filed" in why(job, 1)

    run(scenario())


def test_each_of_two_chats_filed_into_one_project_keeps_its_own_numbers(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project = await s.project("base.stl")
            scripts: dict[str, int] = {}
            for name in ("clip.stl", "hook.stl"):
                own = await s.chat()
                await s.part(own, name)
                before = {p.id for p in (await services.get(Workshop).read(s.who, project)).pieces}
                await s.script(own)
                await s.file(own, project)
                view = await services.get(Workshop).read(s.who, project)
                (scripts[name],) = [p.id for p in view.pieces if p.id not in before and p.kind == "code"]
            for name, piece in scripts.items():
                assert found(await s.ran(project, piece), 1) == name

    run(scenario())


def test_a_script_never_filed_is_given_the_projects_numbers_alone(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl")
            piece = await s.script(project)
            for version in (1, 2):
                index = index_of(await s.ran(project, piece, version))
                assert [(i["piece"], i["name"]) for i in index["items"]] == [(1, "base.stl"), (ids["clip.stl"], "clip.stl")]
                assert index["left_out"] == []
                if version == 1:
                    await s.edit(project, piece)

    run(scenario())


def test_inputs_named_are_the_projects_own_ids(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl")
            clip = ids["clip.stl"]
            job = await s.ran(project, ids["sum"], inputs=[clip])
            assert list(job.inputs) == [f"{clip}.stl"] and found(job, 1) == "clip.stl"
            job = await s.ran(project, ids["sum"], inputs=[1])
            assert list(job.inputs) == ["1.stl"] and found(job, 1) is None
            assert f"name {clip} in inputs" in why(job, 1)

    run(scenario())


def test_a_script_filed_before_filings_said_what_they_copied_has_the_projects_numbers(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl")
            async with s.database.connection() as conn:
                await conn.execute("UPDATE bench_commands SET command = command - 'filed' WHERE bench_id = %s", (project,))
            assert found(await s.ran(project, ids["sum"]), 1) == "base.stl"

    run(scenario())


def test_the_log_keeps_what_each_filed_piece_was(db_url: str) -> None:
    async def scenario() -> None:
        async with shop(db_url) as s:
            project, ids = await filed_clip(s, "base.stl")
            log = await services.get(Workshop).log(s.who, project)
            filed = {row.seq: row.command.filed for row in log if isinstance(row.command, Add)}
            assert filed[1] is None
            assert [f and f.piece_id for f in (filed[ids["clip.stl"]], filed[ids["sum"]])] == [1, 2]

    run(scenario())
