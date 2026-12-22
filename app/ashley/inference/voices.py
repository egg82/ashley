"""Which voice a household chose to hear her in, and which it may choose. A household with no choice hears the voice the
`speak` route names. A choice is one provider's voice: it is stored with that provider's name and is only ever sent to
a route of that provider (`ashley.inference.speech_router`). The write side is `voice_choice_write.VoiceChoiceWriter`,
kept apart so nothing that reads a choice can write one."""

from abc import abstractmethod
from dataclasses import dataclass

from ..services import Service
from .speech import Voice


class VoicesUnavailable(Exception):
    """The household's choice could not be read or written. Transient."""


class VoicesUnlisted(Exception):
    """The provider's list of voices could not be read."""


@dataclass(frozen=True)
class VoiceChoice:
    """`voice` as it was named when a person chose it, from the provider whose route name is `provider`."""

    provider: str
    voice: Voice


@dataclass(frozen=True)
class VoiceOffer:
    """What a household may choose now: `voices` of the route provider `provider`, by name, without the shipped one.
    `shipped` is the voice heard with no choice, None when the provider's list does not name it."""

    provider: str
    voices: tuple[Voice, ...]
    shipped: Voice | None


class HouseholdVoices(Service):
    @classmethod
    def null(cls) -> "HouseholdVoices":
        return NullHouseholdVoices()

    @abstractmethod
    async def of_household(self, household_id: int) -> VoiceChoice | None:
        """`household_id`'s choice as stored now, None when it has none. Raises VoicesUnavailable."""


class NullHouseholdVoices(HouseholdVoices):
    """What an unwired process sees: every read raises VoicesUnavailable."""

    async def of_household(self, household_id: int) -> VoiceChoice | None:
        raise VoicesUnavailable("HouseholdVoices is not wired")


class VoiceOffers(Service):
    @classmethod
    def null(cls) -> "VoiceOffers":
        return NullVoiceOffers()

    @abstractmethod
    async def now(self) -> VoiceOffer | None:
        """The voices of the first `speak` route whose provider is wired now and lists voices, read from the provider;
        None when no route has one. Nothing billed. Logs `inference.voices` (provider, outcome, count, duration_ms) per read.
        Raises VoicesUnlisted."""


class NullVoiceOffers(VoiceOffers):
    """Offers nothing."""

    async def now(self) -> VoiceOffer | None:
        return None
