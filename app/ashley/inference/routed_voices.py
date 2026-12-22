"""The VoiceOffers implementation: the `speak` routes over the keyed providers wired now. Contract: `voices`."""

import logging
import time

from .. import logs
from .keyed_providers import KeyedProviders
from .model import Route
from .provider import ProviderFailed
from .routes import Routes
from .speech_provider import VoicedSpeaker
from .voices import VoiceOffer, VoiceOffers, VoicesUnlisted

log = logging.getLogger("ashley.inference")


class RoutedVoices(VoiceOffers):
    def __init__(self, routes: Routes, keyed: KeyedProviders) -> None:
        self._routes = routes
        self._keyed = keyed

    async def now(self) -> VoiceOffer | None:
        await self._keyed.refresh()
        wired = self._keyed.current()
        for route in self._routes.for_task("speak"):
            provider = wired.get(route.provider)
            if isinstance(provider, VoicedSpeaker):
                return await _offer(route, provider)
        return None


async def _offer(route: Route, provider: VoicedSpeaker) -> VoiceOffer:
    started = time.monotonic()
    try:
        voices = await provider.voices(route.timeout_s)
    except ProviderFailed as e:
        _log(route, e.failure, None, started, str(e))
        raise VoicesUnlisted(route.provider) from e
    _log(route, "ok", len(voices), started)
    shipped = provider.voice_of(route.params)
    return VoiceOffer(route.provider, tuple(v for v in voices if v.id != shipped),
                      next((v for v in voices if v.id == shipped), None))


def _log(route: Route, outcome: str, count: int | None, started: float, reason: str | None = None) -> None:
    logs.info(log, "inference.voices", provider=route.provider, outcome=outcome, count=count,
              **({} if reason is None else {"reason": reason}),
              duration_ms=round((time.monotonic() - started) * 1000))
