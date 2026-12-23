"""A job's `bench_look`, over the job's real tools (`bench_agent.scope_of`): offered; held to the pieces the job was named
or made; capped at `max_looks` per job and never against a person turn; the cap survives a retake; the refusal says
which pieces the job has; and the picture reaches the model."""

from collections.abc import Callable, Coroutine
from typing import Any

from bjb_support import World, call, calls_of, cfg, finished, first_user_message, named, reason, results_seen, scenario
from ashley import services
from ashley.inference.model import ToolResult
from ashley.looks.looks import JobLook, Looks
from ashley.looks.postgres import PostgresLooks
from ashley.tools import bench_agent
from contract.conversations_support import scalar
from look_pictures_support import noise

LOOK = "bench_look"
PICTURE = noise((64, 48))


def looking(url: str, body: Callable[[World], Coroutine[Any, Any, None]]) -> None:
    async def with_looks(w: World) -> None:
        services.register(Looks, PostgresLooks(w.db))
        try:
            await body(w)
        finally:
            services.unregister(Looks)

    scenario(url, with_looks)


async def picture(w: World, name: str = "pic.png") -> int:
    return await w.file_piece(PICTURE, name)


async def job_of(w: World, *pieces: int) -> Any:
    await w.started(pieces=[named(p) for p in pieces])
    return await w.claimed()


async def look(job: Any, piece: int) -> ToolResult:
    tools = bench_agent.scope_of(job)
    await tools.catalogue()
    return await tools.call(call(LOOK, piece_id=piece))


def kept(url: str, job: int) -> int:
    return int(scalar(url, "SELECT count(*) FROM bench_job_looks WHERE job_id = %s", (job,)))


def test_a_job_is_offered_bench_look_by_piece_and_region(db_url: str) -> None:
    async def body(w: World) -> None:
        job = await job_of(w)
        specs = {s.name: s for s in (await bench_agent.scope_of(job).catalogue()).specs}
        assert LOOK in specs
        assert specs[LOOK].parameters["required"] == ["piece_id"]
        assert "'region'" in str(specs[LOOK].parameters) and "'view'" not in str(specs[LOOK].parameters)

    looking(db_url, body)


def test_a_look_is_held_to_the_named_and_made_pieces(db_url: str) -> None:
    async def body(w: World) -> None:
        mine, other, made = await picture(w), await picture(w, "other.png"), await picture(w, "made.png")
        job = await job_of(w, mine)
        await w.jobs.made(job.id, job.attempts, made)
        job = await w.jobs.get(w.owner.household_id, w.owner.person_id, job.id)
        assert job is not None
        for held in (mine, made):
            got = await look(job, held)
            assert not got.is_error and [i.media_type for i in got.images] == ["image/jpeg"], got.content
        refused = await look(job, other)
        assert reason(refused) == "no_such_piece" and not refused.images
        assert kept(w.url, job.id) == 2

    looking(db_url, body)


def test_a_piece_that_is_not_an_image_is_refused_and_counts_nothing(db_url: str) -> None:
    async def body(w: World) -> None:
        note = await w.piece("note", "Named", "n")
        job = await job_of(w, note)
        assert reason(await look(job, note)) == "not_an_image"
        assert kept(w.url, job.id) == 0

    looking(db_url, body)


def test_the_cap_is_the_jobs_and_no_turns(db_url: str) -> None:
    async def body(w: World) -> None:
        assert cfg().max_looks >= cfg().max_pieces_in
        mine = await picture(w)
        job, other = await job_of(w, mine), await job_of(w, mine)
        for _ in range(cfg().max_looks):
            assert not (await look(job, mine)).is_error
        past = await look(job, mine)
        assert reason(past) == "limit" and not past.images
        assert kept(w.url, job.id) == cfg().max_looks
        assert not (await look(other, mine)).is_error
        looks = services.get(Looks)
        assert await looks.taken(w.owner.household_id, job.turn_id, "none") == 0
        assert await looks.in_conversation(w.owner.household_id, job.conversation_id) == []

    looking(db_url, body)


def test_the_cap_survives_the_job_being_retaken(db_url: str) -> None:
    """The first attempt's looks are written as another pod would leave them: rows, and nothing in this process."""
    async def body(w: World) -> None:
        mine = await picture(w)
        first = await job_of(w, mine)
        for n in range(cfg().max_looks):
            await services.get(Looks).keep_for_job(JobLook(w.owner.household_id, first.id, f"c{n}", mine, "a" * 64,
                                                           "image/jpeg", 1))
        w.commit_sql("UPDATE bench_jobs SET state = 'due', claimed_at = NULL WHERE id = %s", (first.id,))
        again = await w.claimed()
        assert (again.id, again.attempts) == (first.id, first.attempts + 1)
        assert reason(await look(again, mine)) == "limit"

    looking(db_url, body)


def test_the_refusal_names_the_pieces_the_job_has(db_url: str) -> None:
    async def body(w: World) -> None:
        a, b, other = await picture(w), await picture(w, "b.png"), await picture(w, "other.png")
        job = await job_of(w, b, a)
        for name in (LOOK, "bench_read_piece"):
            got = await bench_agent.scope_of(job).call(call(name, piece_id=other))
            assert got.content == (f"no_such_piece: that piece is not one you were given or made; "
                                   f"yours are pieces {a}, {b}"), got.content

    looking(db_url, body)


def test_the_refusal_says_a_job_was_given_none(db_url: str) -> None:
    async def body(w: World) -> None:
        other = await picture(w)
        job = await job_of(w)
        got = await bench_agent.scope_of(job).call(call(LOOK, piece_id=other))
        assert got.content == ("no_such_piece: that piece is not one you were given or made; "
                               "you were given no pieces and have made none"), got.content

    looking(db_url, body)


def test_the_worker_is_told_it_can_look_and_the_picture_reaches_it(db_url: str) -> None:
    async def body(w: World) -> None:
        mine = await picture(w)
        job = await job_of(w, mine)
        w.model.script = [calls_of((LOOK, {"piece_id": mine})), finished()]
        out = await bench_agent.run(job)
        assert out.state == "done"
        assert f"call bench_look with piece_id {mine}" in first_user_message(w.model.asked[0][1])
        [seen] = results_seen(w.model)
        assert not seen.is_error and len(seen.images) == 1

    looking(db_url, body)
