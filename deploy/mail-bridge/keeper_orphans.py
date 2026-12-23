"""Signing out the accounts Bridge holds that the app's record no longer names, however their connection went. The
keeper asks the app about the ids Bridge holds, and only an id the app names in an answer is ever signed out: no answer,
a refusal (the record cannot be read) or a malformed one signs nothing out. A login stores its connection after Bridge
holds the account, so an id is signed out only once named in every answer for `GRACE_S` with no login step in between;
each pod counts that afresh."""

from collections.abc import Callable

from keeper_app import AppClient, AppUnreachable, Refused
from keeper_link import BridgeError, BridgeLink
from keeper_log import emit

CHECK_S = 60.0
GRACE_S = 600.0
"""Far longer than the app takes to store a login it has been answered."""


class Orphans:
    def __init__(self, epoch: int, app: AppClient, clock: Callable[[], float]) -> None:
        self._epoch = epoch
        self._app = app
        self._clock = clock
        self._due = 0.0
        self._since: dict[str, float] = {}

    def wait_again(self) -> None:
        """Count every account's `GRACE_S` from the next answer."""
        self._since.clear()

    def check(self, link: BridgeLink) -> None:
        """Ask, at most every `CHECK_S`, and sign out what has been unnamed long enough."""
        now = self._clock()
        if now < self._due:
            return
        self._due = now + CHECK_S
        try:
            held = [u.id for u in link.users()]
            unnamed = self._app.unnamed(held) if held else frozenset[str]()
        except (BridgeError, Refused, AppUnreachable) as e:
            self.wait_again()
            emit("proton_bridge.unnamed_unknown", epoch=self._epoch, error=type(e).__name__)
            return
        self._since = {user: self._since.get(user, now) for user in held if user in unnamed}
        asked = 0
        for user, since in self._since.items():
            if now - since < GRACE_S:
                continue
            try:
                link.remove(user)
                asked += 1
            except BridgeError:
                emit("proton_bridge.sign_out_failed", epoch=self._epoch)
        emit("proton_bridge.reconciled", epoch=self._epoch, held=len(held), unnamed=len(self._since),
             signing_out=asked, duration_ms=int((self._clock() - now) * 1000))
