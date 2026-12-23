"""The bridge's JSON bodies (`bridge/herdr/README.md`, "The API"). Fields the bridge adds later are ignored; a body of
any other shape is `unexpected`."""

import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from .model import (BridgeCamera, BridgeFailed, Gpu, MachineReport, OutFile, Screen, Session, SessionList, Status, UsbDevice,
                    Whoami)


class WhoamiBody(BaseModel):
    bridge_version: str
    herdr_version: str | None
    person: str | None
    capabilities: list[str] = []


class CpuBody(BaseModel):
    model: str | None = None
    cores: int | None = None


class MemoryBody(BaseModel):
    total_mb: int | None = None
    available_mb: int | None = None


class GpuBody(BaseModel):
    model: str | None = None
    memory_mb: int | None = None


class UsbBody(BaseModel):
    id: str
    product: str | None = None


class MachineBody(BaseModel):
    hostname: str | None = None
    os: str | None = None
    kernel: str | None = None
    cpu: CpuBody = CpuBody()
    memory: MemoryBody = MemoryBody()
    gpus: list[GpuBody] | None = None
    busy: bool | None = None
    tools: list[str] = []
    usb: list[UsbBody] | None = None
    images: list[str] | None = None
    images_omitted: int | None = None


class SessionBody(BaseModel):
    id: str
    label: str
    dir: str
    status: Status
    seq: int
    last_typed_at: str | None


class SessionsBody(BaseModel):
    sessions: list[SessionBody]
    last_typed_at: str | None
    roots: list[str] | None = None


class ScreenBody(BaseModel):
    text: str
    truncated: bool
    revision: int


class SubmittedBody(BaseModel):
    submitted: bool


class ClosedBody(BaseModel):
    closed: bool


class UploadedBody(BaseModel):
    bytes: int


class CameraBody(BaseModel):
    id: str
    name: str


class CamerasBody(BaseModel):
    cameras: list[CameraBody]


class OutFileBody(BaseModel):
    name: str
    bytes: int


class OutputsBody(BaseModel):
    files: list[OutFileBody]


B = TypeVar("B", bound=BaseModel)


def body_as(kind: type[B], raw: bytes) -> B:
    """`raw` as a `kind`. Raises BridgeFailed (`unexpected`)."""
    try:
        return kind.model_validate(json.loads(raw))
    except (ValueError, ValidationError) as e:
        raise BridgeFailed("unexpected") from e


def session(b: SessionBody) -> Session:
    return Session(id=b.id, label=b.label, dir=b.dir, status=b.status, seq=b.seq, last_typed_at=b.last_typed_at)


def whoami(raw: bytes) -> Whoami:
    b = body_as(WhoamiBody, raw)
    return Whoami(b.bridge_version, b.herdr_version, b.person, tuple(b.capabilities))


def machine(raw: bytes) -> MachineReport:
    b = body_as(MachineBody, raw)
    return MachineReport(
        b.hostname, b.os, b.kernel, b.cpu.model, b.cpu.cores, b.memory.total_mb, b.memory.available_mb,
        None if b.gpus is None else tuple(Gpu(g.model, g.memory_mb) for g in b.gpus), b.busy, tuple(b.tools),
        None if b.usb is None else tuple(UsbDevice(u.id, u.product) for u in b.usb),
        None if b.images is None else tuple(b.images), b.images_omitted)


def sessions(raw: bytes) -> SessionList:
    b = body_as(SessionsBody, raw)
    return SessionList(tuple(session(s) for s in b.sessions), b.last_typed_at,
                       None if b.roots is None else tuple(b.roots))


def screen(raw: bytes) -> Screen:
    b = body_as(ScreenBody, raw)
    return Screen(b.text, b.truncated, b.revision)


def cameras(raw: bytes) -> tuple[BridgeCamera, ...]:
    return tuple(BridgeCamera(c.id, c.name) for c in body_as(CamerasBody, raw).cameras)


def outputs(raw: bytes) -> tuple[OutFile, ...]:
    return tuple(OutFile(f.name, f.bytes) for f in body_as(OutputsBody, raw).files)
