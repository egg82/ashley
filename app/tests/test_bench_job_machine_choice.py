"""Which machine a Claude Code bench job runs on (`bench_hand_off`): a job that names what it `needs` goes to a machine
whose live report has it, a free one before a busy one and a different one for each job of a call where several fit; a
job may name its `machine`; a machine whose bridge cannot report is unknown, never a machine that has nothing; and an
`agent` job, the in-cluster run, takes neither field."""

import json
from dataclasses import dataclass, field, replace

import pytest
from ashley import services
from ashley.connections.connections import Connections
from ashley.connections.model import Connection, Opened
from ashley.errands.bench_jobs import BenchJobs
from ashley.herdr.bridge import Bridge
from ashley.herdr.model import Access, BridgeFailed, Gpu, MachineReport, SessionList, UsbDevice, Whoami
from ashley.inference.model import ToolCall, ToolResult
from ashley.tools.bench_jobs import BenchJobTools
from bench_jobs_support import FakeBridge, Jobs, db_url as db_url, jobs_world, migrated_template as migrated_template
from contract.conversations_support import run
from money_support import EPOCH, HeldConnections

unbuilt = pytest.mark.xfail(strict=True, reason="#389: bench jobs do not pick a machine by its report yet")

PIN = "#sha256=" + "0" * 64
WORKSTATION = MachineReport("ws", "Test Linux", "6.1", "Test CPU", 16, 64000, 50000, (Gpu("Test GPU", 24576),), False,
                            ("pio", "sigrok-cli", "python3"), (UsbDevice("1a86:7523", "USB Serial"),))
VM = MachineReport("vm", "Test Linux", "6.1", "Test CPU", 4, 8000, 6000, (), False, ("python3",), ())


@dataclass
class Reporting(FakeBridge):
    """A bridge per machine: `reports` by origin, a report, `old` (a bridge older than the report) or `down`."""

    reports: dict[str, MachineReport | str] = field(default_factory=dict[str, MachineReport | str])

    async def machine(self, access: Access) -> MachineReport:
        got = self.reports[access.origin]
        if got == "old":
            raise BridgeFailed("not_found")
        if got == "down":
            raise BridgeFailed("herdr_unavailable")
        assert isinstance(got, MachineReport)
        return got

    async def whoami(self, access: Access) -> Whoami:
        if self.reports.get(access.origin) == "down":
            raise BridgeFailed("herdr_unavailable")
        return await super().whoami(access)

    async def sessions(self, access: Access) -> SessionList:
        if self.reports.get(access.origin) == "down":
            raise BridgeFailed("herdr_unavailable")
        return await super().sessions(access)


def machines(w: Jobs, reports: dict[str, MachineReport | str]) -> dict[str, int]:
    """The person's machines in the order made, each by label with its report; their connection ids by label."""
    connections = services.get(Connections)
    assert isinstance(connections, HeldConnections)
    for key in [k for k, o in connections.held.items() if o.connection.kind == "herdr"]:
        del connections.held[key]
    ids: dict[str, int] = {}
    for number, label in enumerate(reports, start=100):
        connections.held[(w.s.household, f"herdr:{w.s.person}:{label}")] = Opened(Connection(
            number, w.s.household, "herdr", f"https://{label}.test:7843{PIN}", w.s.person, EPOCH, EPOCH, w.s.person,
            label), "tok")
        ids[label] = number
    services.register(Bridge, Reporting(reports={f"https://{k}.test:7843": v for k, v in reports.items()}))
    return ids


def job(needs: dict[str, object] | None = None, machine: str | None = None, worker: str = "claude_code",
        title: str = "Flash it") -> dict[str, object]:
    made: dict[str, object] = {"worker": worker, "title": title, "brief": "Build and flash the firmware", "pieces": []}
    if needs is not None:
        made["needs"] = needs
    if machine is not None:
        made["machine"] = machine
    return made


async def hand_off(w: Jobs, *jobs: dict[str, object]) -> ToolResult:
    tools = BenchJobTools(w.s.household, w.s.person, w.s.bench, (w.s.conversation, w.s.turn), True)
    return await tools.call(ToolCall("h", "bench_hand_off", {"jobs": list(jobs)}))


async def placed(w: Jobs, got: ToolResult) -> list[int | None]:
    assert not got.is_error, got.content
    body = json.loads(got.content)
    made = await services.get(BenchJobs).group(w.s.household, w.s.person, body["group"])
    return [j.machine_id for j in made]


async def nothing_stored() -> bool:
    return await services.get(BenchJobs).unfinished() == ()


@unbuilt
def test_a_job_that_needs_a_tool_goes_to_the_machine_that_has_it(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"vm": VM, "workstation": WORKSTATION})
            got = await hand_off(w, job({"tools": ["pio"]}))
            assert await placed(w, got) == [ids["workstation"]]
            assert json.loads(got.content)["jobs"][0]["machine"] == "workstation"
    run(go())


@unbuilt
def test_usb_ids_a_gpu_and_memory_are_matched_against_the_report(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"vm": VM, "workstation": WORKSTATION})
            for needs in ({"usb": ["1a86:7523"]}, {"gpu": True}, {"memory_mb": 32000}):
                got = await hand_off(w, job(needs))
                assert await placed(w, got) == [ids["workstation"]], needs
                await services.get(BenchJobs).cancel(w.s.household, w.s.person, json.loads(got.content)["jobs"][0]["job"])
    run(go())


@unbuilt
def test_a_need_no_machine_has_is_refused_and_nothing_is_recorded(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"vm": VM, "workstation": WORKSTATION})
            got = await hand_off(w, job({"usb": ["0483:374b"]}))
            assert got.is_error and got.content.startswith("no_machine_fits")
            assert await nothing_stored()
    run(go())


@unbuilt
def test_a_bridge_too_old_to_report_is_unknown_never_a_machine_with_nothing(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"old": "old", "vm": VM})
            got = await hand_off(w, job({"tools": ["pio"]}))
            assert got.is_error and got.content.startswith("machine_unknown")
            assert await nothing_stored()
    run(go())


@unbuilt
def test_a_named_machine_is_used_and_an_unknown_report_does_not_refuse_it(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"workstation": WORKSTATION, "old": "old"})
            assert await placed(w, await hand_off(w, job({"tools": ["pio"]}, machine="old"))) == [ids["old"]]
    run(go())


@unbuilt
def test_a_named_machine_that_lacks_the_need_or_does_not_exist_is_refused(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"workstation": WORKSTATION, "vm": VM})
            lacks = await hand_off(w, job({"tools": ["pio"]}, machine="vm"))
            assert lacks.is_error and lacks.content.startswith("machine_lacks")
            missing = await hand_off(w, job(machine="garage"))
            assert missing.is_error and missing.content.startswith("unknown_machine")
            assert await nothing_stored()
    run(go())


@unbuilt
def test_a_free_machine_is_taken_before_a_busy_one_and_jobs_of_a_call_spread_out(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"busy": replace(WORKSTATION, busy=True), "free": WORKSTATION})
            assert await placed(w, await hand_off(w, job({"tools": ["pio"]}))) == [ids["free"]]
            await services.get(BenchJobs).cancel(w.s.household, w.s.person,
                                                 (await services.get(BenchJobs).unfinished())[0].id)
            two = await hand_off(w, job({"tools": ["pio"]}, title="One"), job({"tools": ["pio"]}, title="Two"))
            assert sorted(m or 0 for m in await placed(w, two)) == sorted(ids.values())
    run(go())


@unbuilt
def test_a_job_with_no_needs_runs_on_the_first_machine_made(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"vm": VM, "workstation": WORKSTATION})
            assert await placed(w, await hand_off(w, job())) == [ids["vm"]]
    run(go())


@unbuilt
def test_a_named_machine_that_does_not_answer_waits_for_it(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            ids = machines(w, {"vm": VM, "workstation": "down"})
            got = await hand_off(w, job(machine="workstation"))
            assert await placed(w, got) == [ids["workstation"]]
            assert json.loads(got.content)["waiting"] is True
    run(go())


def test_an_agent_job_takes_no_machine_and_no_needs(db_url: str) -> None:
    async def go() -> None:
        async with jobs_world(db_url) as w:
            machines(w, {"workstation": WORKSTATION})
            for extra in ({"needs": {"tools": ["pio"]}}, {"machine": "workstation"}):
                got = await hand_off(w, {**job(worker="agent"), **extra})
                assert got.is_error and got.content.startswith("bad_arguments")
            assert await nothing_stored()
    run(go())
