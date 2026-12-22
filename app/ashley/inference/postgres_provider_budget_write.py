"""A household's provider budgets written in Postgres, table `provider_budgets`: one upsert or delete per write.
Contract: `provider_budget_write`."""

import logging
from decimal import Decimal

from .. import logs
from ..db.database import Database
from .postgres_provider_budgets import translated
from .provider_budget_write import ProviderBudgetWriter

log = logging.getLogger("ashley.inference")
_PUT = (
    "INSERT INTO provider_budgets (household_id, provider, monthly_usd, person_id) VALUES (%s, %s, %s, %s) "
    "ON CONFLICT (household_id, provider) DO UPDATE SET monthly_usd = excluded.monthly_usd, "
    "person_id = excluded.person_id, set_at = now()")


class PostgresProviderBudgetWriter(ProviderBudgetWriter):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def put(self, household_id: int, person_id: int, provider: str, monthly_usd: Decimal | None) -> None:
        with translated():
            async with self._database.connection() as conn:
                if monthly_usd is None:
                    await conn.execute("DELETE FROM provider_budgets WHERE household_id = %s AND provider = %s",
                                       (household_id, provider))
                else:
                    await conn.execute(_PUT, (household_id, provider, monthly_usd, person_id))
        logs.info(log, "spend.budget_set", household=household_id, person=person_id, provider=provider,
                  outcome="cleared" if monthly_usd is None else "set")
