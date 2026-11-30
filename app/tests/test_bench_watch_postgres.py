"""A bench watch over a real database: started by her tool, it is a row; a job on a second pod, with nothing from the
first but the database, checks it, stores one wake when a hand comes into the picture and none while it is still, and
ends it without a wake when the bench closes."""

import asyncio

from ashley.db.pool import PoolDatabase
from ashley.inference.model import ToolCall
from ashley.watches import job
from ashley.watches.postgres import PostgresWatches
from bench_watch_support import BENCH, CAM, QUARTER, FakeBenches, FakeCameras, picture, wired
from contract.conversations_support import db_url as db_url, household, migrated_template as migrated_template
from contract.conversations_support import person, scalar


def due_now(url: str) -> None:
    scalar(url, "UPDATE watches SET next_check_at = now() - interval '1 second' RETURNING 1")


def test_a_bench_watch_is_a_row_any_pod_checks_waking_her_on_a_change_and_ending_with_the_bench(db_url: str) -> None:
    from ashley.tools.bench_watch import BenchWatchTools

    home = household(db_url)
    who = person(db_url, home)
    cameras, benches = FakeCameras({CAM: picture()}, {CAM: "Bench cam"}), FakeBenches({BENCH})

    async def pod() -> PoolDatabase:
        db = PoolDatabase(db_url, connect_timeout_s=5.0)
        await db.open()
        return db

    async def go() -> None:
        first = await pod()
        with wired(cameras, benches, PostgresWatches(first)):
            got = await BenchWatchTools(home, who, BENCH).call(
                ToolCall("c1", "bench_watch", {"camera": CAM, "reason": "the strip", "every_s": 900}))
            assert not got.is_error
        await first.close()
        second = await pod()
        with wired(cameras, benches, PostgresWatches(second)):
            due_now(db_url)
            assert (await job.tick())["quiet"] == 1
            scalar(db_url, "UPDATE watches SET armed_at = now() - interval '10 minutes' RETURNING 1")
            cameras.stills[CAM] = picture(QUARTER)
            due_now(db_url)
            assert (await job.tick())["woke"] == 1
            scalar(db_url, "UPDATE wakes SET settled_at = now(), outcome = 'turn' WHERE kind = 'watch' RETURNING 1")
            benches.open_ids.clear()
            due_now(db_url)
            assert (await job.tick())["ended"] == 1
        await second.close()

    asyncio.run(asyncio.wait_for(go(), 20))
    assert scalar(db_url, "SELECT count(*) FROM wakes WHERE kind = 'watch'") == 1
    assert scalar(db_url, "SELECT state || ':' || reason FROM watches") == "ended:until"
