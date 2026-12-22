"""The VoiceChoiceWriter service (`ashley.services`): a person sets or clears the voice their household hears her in.
Kept apart from `voices.HouseholdVoices`, which speech reads, so nothing she does on her own can change it: only the
household voice route and the wiring import this module (`tests/test_settings_boundary.py`). The Postgres
implementation lives beside it.

That the voice is one the provider offers is checked by the route before it is written, not here."""

from abc import abstractmethod

from ..services import Service
from .voices import VoiceChoice, VoicesUnavailable


class VoiceChoiceWriter(Service):
    @classmethod
    def null(cls) -> "VoiceChoiceWriter":
        return NullVoiceChoiceWriter()

    @abstractmethod
    async def put(self, household_id: int, person_id: int, choice: VoiceChoice | None) -> None:
        """Store `choice` as `household_id`'s, replacing any; None clears it. `person_id` is who set it, recorded with
        it. Logs `inference.voice_set` (household, person, `set` or `cleared`, provider and voice id). Raises
        VoicesUnavailable."""


class NullVoiceChoiceWriter(VoiceChoiceWriter):
    """What an unwired process sees: every write raises VoicesUnavailable."""

    async def put(self, household_id: int, person_id: int, choice: VoiceChoice | None) -> None:
        raise VoicesUnavailable("VoiceChoiceWriter is not wired")
