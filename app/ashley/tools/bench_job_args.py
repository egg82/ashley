"""The arguments of `bench_hand_off`, checked: one to `max_group` jobs, each a worker, a title, a brief and the pieces it
is given, and for a Claude Code job the machine it names or what it needs of one (`bench_job_needs`), with optionally her line on
why it goes there and her estimate of its minutes. Bounds are the parser's, not the schema's."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ..errands.bench_jobs import WORKERS, Named, PlacedBy, Worker
from ..errands.jobs_config import JobsConfig
from ..herdr.fit import Needs
from ..workshop.json_shape import list_of, object_of
from . import bench_job_needs
from .bench_args import BadArguments

_KEYS = {"worker", "title", "brief", "pieces", "machine", "needs", "why", "estimate_minutes"}
_PIECE_KEYS = {"id", "run_files"}
MAX_WHY = 200
MAX_ESTIMATE_MIN = 10_080


@dataclass(frozen=True)
class Draft:
    """A job asked for. `machine` and `needs` are what she asked of a Claude Code job's machine; `machine_id` (the herdr
    connection), `placed_by`, `busy` (as its report said, None when it could not say) and `waiting` (it did not answer) are
    set when it is placed (`bench_job_place`). `why` and `estimate_minutes` are hers, None when left out."""

    worker: Worker
    title: str
    brief: str
    pieces: tuple[Named, ...]
    machine: str | None = None
    needs: Needs = Needs()
    machine_id: int | None = None
    waiting: bool = False
    placed_by: PlacedBy | None = None
    busy: bool | None = None
    why: str | None = None
    estimate_minutes: int | None = None


def drafts(args: Mapping[str, object], config: JobsConfig, can_code: bool, title_max: int) -> tuple[Draft, ...]:
    """The jobs asked for. Raises BadArguments."""
    items = list_of(args.get("jobs"))
    if items is None:
        raise BadArguments("jobs is a list of jobs")
    if not 1 <= len(items) <= config.max_group:
        raise BadArguments(f"jobs is 1 to {config.max_group} jobs, not {len(items)}")
    return tuple(_draft(j, config, can_code, title_max) for j in items)


def _draft(raw: object, config: JobsConfig, can_code: bool, title_max: int) -> Draft:
    job = object_of(raw)
    if job is None:
        raise BadArguments("a job is an object of worker, title, brief and pieces")
    unknown = sorted(set(job) - _KEYS)
    if unknown:
        raise BadArguments(f"{unknown[0]} is not a field of a job")
    worker = _worker(job.get("worker"), can_code)
    title, brief = job.get("title"), job.get("brief")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= title_max:
        raise BadArguments(f"title is 1 to {title_max} characters")
    if not isinstance(brief, str) or not 1 <= len(brief.strip()) <= config.brief_chars:
        raise BadArguments(f"brief is 1 to {config.brief_chars} characters")
    if worker != "claude_code" and ("machine" in job or "needs" in job):
        raise BadArguments("machine and needs are for a claude_code job; an agent job runs in her own sandbox")
    return Draft(worker, title.strip(), brief.strip(), _pieces(job.get("pieces", [])),
                 bench_job_needs.machine(job.get("machine")), bench_job_needs.needs(job.get("needs")),
                 why=_why(job.get("why")), estimate_minutes=_estimate(job.get("estimate_minutes")))


def _why(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= MAX_WHY or len(value.strip().splitlines()) != 1:
        raise BadArguments(f"why is one line of 1 to {MAX_WHY} characters")
    return value.strip()


def _estimate(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not 1 <= value <= MAX_ESTIMATE_MIN:
        raise BadArguments(f"estimate_minutes is a whole number from 1 to {MAX_ESTIMATE_MIN}")
    return value


def _worker(value: object, can_code: bool) -> Worker:
    allowed: Sequence[Worker] = WORKERS if can_code else ("agent",)
    for w in allowed:
        if value == w:
            return w
    raise BadArguments("worker is one of " + ", ".join(allowed))


def _pieces(raw: object) -> tuple[Named, ...]:
    listed = list_of(raw)
    if listed is None:
        raise BadArguments("pieces is a list of {id, run_files}")
    named: list[Named] = []
    for p in listed:
        piece = object_of(p)
        if piece is None:
            raise BadArguments("a piece is {id, run_files}")
        if set(piece) - _PIECE_KEYS or type(piece.get("id")) is not int or type(piece.get("run_files", False)) is not bool:
            raise BadArguments("a piece is {id: a whole number, run_files: true or false}")
        named.append(Named(int(str(piece["id"])), bool(piece.get("run_files", False))))
    if len({n.piece_id for n in named}) != len(named):
        raise BadArguments("a piece is named once")
    return tuple(named)
