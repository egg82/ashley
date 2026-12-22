"""The part of the Workshop service (`workshop.Workshop`) that gives a chat a bench of its own, and a project."""

from .errors import WorkshopUnavailable
from .model import Bench, Owner


class ChatBenches:
    async def list_bench(self, owner: Owner, bench_id: int, title: str) -> Bench | None:
        """Make a project of a chat's own bench: title bench `bench_id` `title` and list it among the benches (`Bench.listed`), its pieces and log as they
        are; no Command, as for `open`. None, and nothing changed, when under its lock it is already listed or no chat is on
        it (`Workshop.file` took it). Raises ValueError as `open` does; BenchNotFound; WorkshopUnavailable. Logs
        `workshop.listed` with the bench id. Not abstract: one that lists nothing is unavailable."""
        raise WorkshopUnavailable("this workshop lists no bench")
