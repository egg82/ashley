"""The wire models of the household's voice (`ashley.api.household_voice`, `api-contract-first`): the voice the signed-in
person's household hears her in, and the ones it may choose."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class VoiceModel(BaseModel):
    """One voice of the speech provider: `voice_id` is what a choice sends back, `name` what a person reads."""

    voice_id: str
    name: str


class HouseholdVoiceResponse(BaseModel):
    """`chosen_voice` is the household's choice, by the name it was chosen by; null means the shipped voice. `voices` is what
    the provider offers now, by name, without the shipped voice; `shipped_voice` is that one, null when the provider's list does
    not name it. `listing` says how `voices` was read: `listed`; `unreadable` when the provider's list could not be read,
    with `voices` empty and the choice still in force; `unwired` when no speech provider that offers voices has a key.
    A `chosen_voice` not in a `listed` `voices` is no longer offered; if it cannot be spoken the shipped voice is heard."""

    chosen_voice: VoiceModel | None
    shipped_voice: VoiceModel | None
    voices: list[VoiceModel]
    listing: Literal["listed", "unreadable", "unwired"]


class HouseholdVoiceRequest(BaseModel):
    """`voice_id` is one of the offered `voices`; null goes back to the shipped voice."""

    model_config = ConfigDict(extra="forbid")

    voice_id: Annotated[str, Field(min_length=1, max_length=128)] | None


class HouseholdVoiceRefused(BaseModel):
    """`not_offered`: the provider's list does not offer that voice now."""

    code: Literal["refused"] = "refused"
    reason: Literal["not_offered"]
    detail: str
