"""A handed-off job records where it runs and why: the rule code placed it by, her own line and her estimate of its
minutes, kept on the row and shown on its card; and its hand-off says when it will be slow, or that it does not know."""

import json
from dataclasses import replace
from typing import Any

import pytest

from ashley import logs, services
from ashley.errands.bench_jobs import BenchJobs, Job
from ashley.errands.jobs_config import CONFIG
from ashley.workshop import job_body
from ashley.workshop.workshop import Workshop
from bench_jobs_support import Jobs, db_url as db_url, jobs_world, migrated_template as migrated_template
from contract.conversations_support import run
from test_bench_job_machine_choice import VM, WORKSTATION, hand_off, job, machines

WHY = "Zzqwhy the flasher is plugged in there"


def told(content: str) -> list[dict[str, Any]]:
    return json.loads(content)["jobs"]


async def stored(w: Jobs, content: str) -> tuple[Job, ...]:
    return await services.get(BenchJobs).group(w.s.household, w.s.person, json.loads(content)["group"])


async def cancel(w: Jobs, content: str) -> None:
    for j in await stored(w, content):
        await services.get(BenchJobs).cancel(w.s.household, w.s.person, j.id)


def test_each_job_records_the_rule_that_placed_it(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            busy = replace(WORKSTATION, busy=True, tools=("kicad",))
            silent = replace(WORKSTATION, busy=None, tools=("ngspice",))
            machines(w, {"vm": VM, "workstation": WORKSTATION, "busy": busy, "silent": silent})
            asked = [(job(), "first_made", "vm"), (job(machine="workstation"), "named", "workstation"),
                     (job({"tools": ["pio"]}), "free_fit", "workstation"), (job({"tools": ["kicad"]}), "busy_fit", "busy"),
                     (job({"tools": ["ngspice"]}), "fit_busy_unknown", "silent"), (job(worker="agent"), "sandbox", None)]
            for one, rule, machine in asked:
                got = await hand_off(w, one)
                assert not got.is_error, got.content
                (made,) = await stored(w, got.content)
                assert (made.placed_by, made.machine_label) == (rule, machine)
                assert told(got.content)[0]["placed_by"] == rule
                await cancel(w, got.content)
    run(go())


def test_an_agent_job_beside_a_claude_code_one_is_placed_in_the_sandbox(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"vm": VM})
            got = await hand_off(w, job(worker="agent", title="One"), job(title="Two"))
            assert [j.placed_by for j in await stored(w, got.content)] == ["sandbox", "first_made"]
    run(go())


def test_her_reason_and_estimate_are_kept_shown_on_the_card_and_never_logged(
        db_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()

    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"workstation": WORKSTATION})
            got = await hand_off(w, job() | {"why": WHY, "estimate_minutes": 4})
            (made,) = await stored(w, got.content)
            assert (made.handoff_why, made.estimate_minutes) == (WHY, 4)
            view = await services.get(Workshop).read(w.owner, w.s.bench)
            card = json.loads(next(p for p in view.pieces if p.id == made.piece_id).text.body)
            assert {k: card[k] for k in ("machine", "placed_by", "why", "estimate_minutes")} == {
                "machine": "workstation", "placed_by": "first_made", "why": WHY, "estimate_minutes": 4}
    run(go())
    logged = capsys.readouterr().out
    assert "placed_by=first_made" in logged and "estimate_minutes=4" in logged
    assert "Zzqwhy" not in logged


def test_a_hand_off_says_it_will_be_slow_from_the_estimate_the_machine_or_not_at_all(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"free": WORKSTATION, "busy": replace(WORKSTATION, busy=True),
                         "silent": replace(WORKSTATION, busy=None), "down": "down"})
            long, short = CONFIG.slow_min, CONFIG.slow_min - 1
            asked: list[tuple[str, int | None, object, list[str] | None]] = [
                ("free", long, True, ["estimate"]), ("free", short, False, None), ("free", None, "unknown", None),
                ("busy", None, True, ["machine_busy"]), ("busy", long, True, ["estimate", "machine_busy"]),
                ("down", short, True, ["machine_not_answering"]), ("silent", short, "unknown", None)]
            for machine, estimate, slow, because in asked:
                extra: dict[str, object] = {} if estimate is None else {"estimate_minutes": estimate}
                got = await hand_off(w, job(machine=machine) | extra)
                assert not got.is_error, got.content
                one = told(got.content)[0]
                assert (one["slow"], one.get("slow_because")) == (slow, because), (machine, estimate)
                assert one["estimate_minutes"] == ("unknown" if estimate is None else estimate)
                await cancel(w, got.content)
    run(go())


def test_an_agent_job_is_slow_on_its_estimate_alone(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            for estimate, slow in ((CONFIG.slow_min - 1, False), (CONFIG.slow_min, True)):
                got = await hand_off(w, job(worker="agent") | {"estimate_minutes": estimate})
                assert told(got.content)[0]["slow"] is slow
                await cancel(w, got.content)
    run(go())


def test_a_reason_of_two_lines_or_an_estimate_that_is_no_count_is_refused(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"vm": VM})
            bad: list[dict[str, object]] = [{"why": "one\ntwo"}, {"why": " "}, {"why": "x" * 201},
                                            {"estimate_minutes": 0}, {"estimate_minutes": True},
                                            {"estimate_minutes": "10"}]
            for extra in bad:
                got = await hand_off(w, job() | extra)
                assert got.is_error and got.content.startswith("bad_arguments"), extra
            assert await services.get(BenchJobs).unfinished() == ()
    run(go())


def test_a_job_body_written_before_the_hand_off_was_kept_is_still_one() -> None:
    new = json.loads(job_body.body_of(job_body.JobBody(1, "agent", "Shelf", "done", None, None, None, (), 0, None)))
    old = {k: v for k, v in new.items() if k not in ("machine", "placed_by", "why", "estimate_minutes")}
    assert job_body.well_formed(json.dumps(new)) and job_body.well_formed(json.dumps(old))
    assert not job_body.well_formed(json.dumps({**old, "why": None}))
