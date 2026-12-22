"""The part of the Workshop service (`workshop.Workshop`) that gives a chat a bench of its own, and a project."""

from .errors import WorkshopUnavailable
from .model import Bench, Owner


class ChatBenches:
    async def open_for_chat(self, owner: Owner, chat_id: int, title: str, listed: bool = True) -> Bench | None:
        """A new bench as `open` makes it, set as the bench of the owner's chat `chat_id` in the same transaction, under
        the chat's row. None, and nothing is made, when the chat has a bench, is deleted or is not theirs. Raises as `open`
        does. Logs `workshop.opened` with the bench, person and chat ids."""
        raise WorkshopUnavailable("this workshop opens no chat's bench")

    async def join_chat(self, owner: Owner, chat_id: int, bench_id: int) -> bool:
        """Set `bench_id`, one of the owner's benches, as the bench of their chat `chat_id`, in one statement. False, and
        nothing changed, when the chat has a bench already, is deleted or either is not theirs. Logs `workshop.joined` with
        the bench, chat and whether it was set."""
        raise WorkshopUnavailable("this workshop joins no chat to a bench")

    async def list_bench(self, owner: Owner, bench_id: int, title: str) -> Bench | None:
        """Make a project of a chat's own bench: title bench `bench_id` `title` and list it among the benches (`Bench.listed`), its pieces and log as they
        are; no Command, as for `open`. None, and nothing changed, when under its lock it is already listed or no chat is on
        it (`Workshop.file` took it). Raises ValueError as `open` does; BenchNotFound; WorkshopUnavailable. Logs
        `workshop.listed` with the bench id. Not abstract: one that lists nothing is unavailable."""
        raise WorkshopUnavailable("this workshop lists no bench")
