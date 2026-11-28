"""Wire models for searching a person's benches (`api.bench_search`)."""

from datetime import datetime

from pydantic import BaseModel


class BenchMatch(BaseModel):
    """A bench or a piece a search found: follow `bench_id` to `GET /api/benches/{id}`, and `piece_id` to the piece on
    it. `piece_id` and `kind` are null when the match is the bench's own title; `title` is that of what matched and
    `snippet` its text around the match. `at` is when the bench was opened, or the piece last changed."""

    bench_id: int
    bench_title: str
    piece_id: int | None
    kind: str | None
    title: str
    at: datetime
    snippet: str


class BenchMatches(BaseModel):
    """What a search found, best match first."""

    benches_found: list[BenchMatch]
