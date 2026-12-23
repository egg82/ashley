"""`bench_look` for a bench job's worker (`ashley.tools.bench_agent`): an image piece from its own bytes, and nothing that
would need the bench's page drawn, which shows other pieces. Each look is recorded against the job, and the job takes
at most `max_looks` of them (`errands/jobs.json`) over all its attempts, counted from the record so a retake on another
pod counts the same; a person turn's looks are not touched. Holding a call to the job's pieces is `JobScope`'s."""

import logging

from .. import logs, services
from ..errands.bench_jobs import Job
from ..errands.jobs_config import CONFIG as JOBS
from ..inference.model import Image, ToolSpec
from ..looks.looks import Looks
from ..looks.pictures import Region
from . import bench_picture
from .bench_look import LOOK, PIECE_PARAM, REGION_PARAM, BenchLookTools, Cannot

log = logging.getLogger("ashley.tools")
JOB_SPEC = ToolSpec(LOOK, "Look at an image piece: the picture comes back to you in this result, from its own pixels. "
                    "region zooms into part of it, as fractions of its width and height from the top left, taken from "
                    "the original pixels. A job takes a limited number of looks.",
                    {"type": "object", "properties": {"piece_id": PIECE_PARAM, "region": REGION_PARAM},
                     "required": ["piece_id"]}, reads=True, outside=True)


class BenchJobLookTools(BenchLookTools):
    spec = JOB_SPEC

    def __init__(self, job: Job) -> None:
        super().__init__(job.household_id, job.person_id, job.bench_id, job.conversation_id, job.turn_id)
        self._job = job

    async def _over(self, call_id: str) -> str | None:
        taken = await services.get(Looks).taken_by_job(self._job.household_id, self._job.id)
        if taken < JOBS.max_looks:
            return None
        return f"this job has taken {taken} looks, the most it allows; work from what you saw"

    async def _keep(self, call_id: str, piece_id: int | None, picture: Image) -> None:
        assert piece_id is not None
        await bench_picture.keep_for_job(self._job.household_id, self._job.id, call_id, piece_id, picture)
        logs.info(log, "bench_jobs.looked", job=self._job.id, attempt=self._job.attempts, piece=piece_id)

    async def _drawn(self, piece_id: int | None, view: str | None, region: Region | None) -> tuple[Image, int]:
        raise Cannot("not_an_image", "only an image piece can be looked at; read the rest with bench_read_piece")
