"""What Postgres raises, as the Workshop's errors."""

from collections.abc import Generator
from contextlib import contextmanager

import psycopg
from psycopg import errors

from ..db.database import DatabaseUnavailable
from .errors import UnknownOwner, WorkshopUnavailable

READ_ONLY_TRANSACTION = "25006"


@contextmanager
def translated() -> Generator[None]:
    try:
        yield
    except DatabaseUnavailable as e:
        raise WorkshopUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise WorkshopUnavailable("database unreachable") from e
    except errors.ForeignKeyViolation as e:
        if e.diag.constraint_name == "benches_owner_id_household_id_fkey":
            raise UnknownOwner("not a person of that household") from e
        raise
    except psycopg.Error as e:
        if e.sqlstate == READ_ONLY_TRANSACTION:
            raise WorkshopUnavailable("database is not writable") from e
        raise
