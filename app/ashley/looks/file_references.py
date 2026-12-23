"""Which object-store keys her looks still name: the picture of every look kept with a person turn (`bench_looks`) or a
bench job (`bench_job_looks`). This is what the files sweep (`ashley.files.sweep`) is told not to delete under
`keys.PREFIX`."""

from .. import services
from ..db.database import Database
from .keys import key_of

_SQL = """
    SELECT household_id, sha256 FROM bench_looks
    UNION
    SELECT household_id, sha256 FROM bench_job_looks
"""


async def named_keys() -> frozenset[str]:
    async with services.get(Database).connection() as conn:
        rows = await (await conn.execute(_SQL)).fetchall()
    return frozenset(key_of(household, sha) for household, sha in rows)
