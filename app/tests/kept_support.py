"""What the kept-file suites share: a link key and an in-memory store registered as the pod's, and a Runs that records
the runs started in memory, so a `run_code` call goes from a handle to the sandbox with nothing else wired."""

from collections.abc import AsyncIterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest
from ashley import services
from ashley.connections.deployment_secrets import DeploymentSecrets
from ashley.files.memory import MemoryStore
from ashley.files.store import ObjectStore
from ashley.runs.config import RunsConfig
from ashley.runs.kube_api import KubeApi
from ashley.runs.kubernetes import KubernetesSandbox
from ashley.runs.model import Artifact, NewRun, Output, Run
from ashley.runs.runs import Runs
from ashley.runs.sandbox import Sandbox
from sandbox_support import Clock, FakeKube

KEY = "kept-key-" + "k" * 32
HOME = 7
EPOCH = datetime(2026, 12, 1, tzinfo=UTC)


def wired() -> MemoryStore:
    """A MemoryStore as the object store and `KEY` as the link key."""
    store = MemoryStore()
    services.register(ObjectStore, store)
    services.register(DeploymentSecrets, DeploymentSecrets(link_key=KEY))
    return store


@dataclass
class Book(Runs):
    """Records each run started; every run is id 41."""

    started: list[NewRun] = field(default_factory=list[NewRun])

    async def start(self, run: NewRun) -> int:
        self.started.append(run)
        return 41

    async def finish(self, run_id: int, output: Output, artifacts: Sequence[Artifact] = ()) -> Run:
        return Run(run_id, HOME, 20, 30, "c1", "python", "", "", {}, EPOCH, EPOCH, output)

    async def get(self, household_id: int, run_id: int) -> Run | None:
        raise NotImplementedError

    async def of_turns(self, household_id: int, turn_ids: tuple[int, ...], latest: int) -> list[Run]:
        raise NotImplementedError

    async def in_conversation(self, household_id: int, conversation_id: int) -> list[Run]:
        raise NotImplementedError

    async def last_on_bench(self, household_id: int, bench_id: int) -> Mapping[int, Run]:
        raise NotImplementedError

    async def files_left(self, household_id: int, bench_id: int, piece_id: int) -> Mapping[str, str]:
        raise NotImplementedError


class Attached(KubeApi):
    """A KubeApi whose attach is recorded instead of made: the bytes the init container would have read."""

    sent: bytes = b""

    async def attach_stdin(self, namespace: str, name: str, container: str, chunks: AsyncIterable[bytes],
                           timeout_s: float) -> None:
        self.sent = b"".join([c async for c in chunks])


def sandbox(tmp_path: Path, config: RunsConfig) -> tuple[FakeKube, Attached]:
    """A KubernetesSandbox over FakeKube with the attach recorded, registered as the pod's."""
    fake, clock = FakeKube(tmp_path / "token"), Clock()
    (tmp_path / "token").write_text("t")
    api = Attached(httpx2.AsyncClient(base_url="https://kube.test", transport=httpx2.MockTransport(fake.handle)),
                   str(tmp_path / "token"))
    services.register(Sandbox, KubernetesSandbox(api, config, "ashley-sandbox", "gvisor", sleep=clock.sleep, clock=clock))
    return fake, api


def logged(caplog: pytest.LogCaptureFixture) -> str:
    """Every captured log line, event and fields, as one text to search."""
    return "\n".join(f"{r.getMessage()} {getattr(r, 'fields', {})}" for r in caplog.records)
