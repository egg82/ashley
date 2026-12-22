"""`SpendView`: the SpendReport over the ledger, the household's time zone and budgets, the provider balances, the
catalog and which providers are usable now."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Collection
from datetime import UTC, datetime
from decimal import Decimal
from itertools import groupby
from zoneinfo import ZoneInfo

import psycopg

from .. import logs
from ..db.database import Database, DatabaseUnavailable
from ..inference.balance import ProviderBalances, Reading
from ..inference.provider_budgets import BudgetsUnavailable, ProviderBudgets
from ..inference.spend_catalog import Catalog, ProviderInfo
from ..inference.spend_tally import Tally, tally
from ..inference.spend_windows import windows
from ..people.people import People, PeopleUnavailable
from .spend_report import Balance, Estimate, ProviderUsage, Report, SpendReport, SpendUnavailable, TaskUsage, Totals
from .spend_totals import spans_of

log = logging.getLogger("ashley.channels")
_NOT_SET_UP = "its key is not set here"
_UNLISTED = "no way to read a balance is known for this provider"


def _balance(info: ProviderInfo | None, reading: Reading | None) -> Balance:
    source = None if info is None else info.source
    if info is not None and info.kind == "local":
        return Balance("free", None, None, None, None)
    if reading is None:
        why = _UNLISTED if info is None else info.why_unknown or _NOT_SET_UP
        return Balance("unknown", None, None, why, source)
    return Balance("read" if reading.quota is not None else "failed", reading.quota, reading.read_at, None, source)


def _estimate(budget: Decimal | None, month: Totals) -> Estimate | None:
    if budget is None:
        return None
    spent = month.cost_usd or Decimal(0)
    return Estimate(budget, spent, budget - spent, month.metered - month.priced)


class SpendView(SpendReport):
    def __init__(self, database: Database, people: Callable[[], People], balances: Callable[[], ProviderBalances],
                 catalog: Catalog, budgets: Callable[[], ProviderBudgets],
                 usable: Callable[[], Awaitable[Collection[str]]],
                 now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._database = database
        self._people = people
        self._balances = balances
        self._catalog = catalog
        self._budgets = budgets
        self._usable = usable
        self._now = now

    async def report(self, household_id: int) -> Report:
        try:
            household = await self._people().household(household_id)
            zone = ZoneInfo("UTC" if household is None else household.timezone)
            as_of = self._now()
            spans = windows(as_of, zone)
            tallies = await tally(self._database, spans)
            budgets = await self._budgets().of_household(household_id)
        except (DatabaseUnavailable, psycopg.OperationalError, PeopleUnavailable, BudgetsUnavailable) as e:
            raise SpendUnavailable(type(e).__name__) from e
        by_provider = {name: list(rows) for name, rows in groupby(tallies, key=lambda t: t.provider)}
        paid = [name for name, info in self._catalog.providers.items() if info.kind == "paid"]
        names = paid + sorted(set(by_provider) - set(paid))
        readings = await asyncio.gather(*(self._reading(name) for name in names))
        usable = await self._usable()
        shown = tuple(self._usage(name, by_provider.get(name, []), reading, budgets.get(name), name in usable)
                      for name, reading in zip(names, readings))
        logs.info(log, "spend.report", household=household_id, providers=len(shown), rows=len(tallies))
        return Report(zone.key, as_of, spans, shown)

    async def _reading(self, provider: str) -> Reading | None:
        info = self._catalog.providers.get(provider)
        return None if info is not None and info.kind == "local" else await self._balances().reading(provider)

    def _usage(self, provider: str, rows: list[Tally], reading: Reading | None, budget: Decimal | None,
               usable: bool) -> ProviderUsage:
        info = self._catalog.providers.get(provider)
        spans = spans_of(rows)
        tasks = tuple(TaskUsage(task, spans_of(task_rows)) for task, task_rows in
                      groupby(sorted(rows, key=lambda t: t.task), key=lambda t: t.task))
        return ProviderUsage(provider, provider if info is None else info.label, "unlisted" if info is None else info.kind,
                             spans, tasks, _balance(info, reading),
                             _estimate(budget, spans.month), usable)
