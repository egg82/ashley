"""A household's provider budgets read from Postgres, table `provider_budgets`. Contract: `provider_budgets`."""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from decimal import Decimal

import psycopg

from ..db.database import Database, DatabaseUnavailable
from .provider_budgets import BudgetsUnavailable, ProviderBudgets


@contextmanager
def translated() -> Generator[None]:
    """A database out of reach as BudgetsUnavailable."""
    try:
        yield
    except DatabaseUnavailable as e:
        raise BudgetsUnavailable("no database connection") from e
    except psycopg.OperationalError as e:
        raise BudgetsUnavailable("database unreachable") from e


class PostgresProviderBudgets(ProviderBudgets):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def of_household(self, household_id: int) -> Mapping[str, Decimal]:
        with translated():
            async with self._database.connection() as conn:
                rows = await (await conn.execute(
                    "SELECT provider, monthly_usd FROM provider_budgets WHERE household_id = %s", (household_id,))).fetchall()
        return {str(provider): Decimal(usd) for provider, usd in rows}
