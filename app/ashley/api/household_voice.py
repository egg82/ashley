"""The voice a household hears her in: a signed-in person reads what their household chose and may choose, and sets or
clears it (`ashley.inference.voices`). The household is always the session's, so no route names or reaches another's.
Only this route and the wiring reach `VoiceChoiceWriter`, so nothing she does on her own changes her voice
(`tests/test_settings_boundary.py`).

`GET /api/household/voice` answers the choice and the provider's voices. A list that cannot be read is still 200, with
`listing` saying so and the choice kept. `PUT /api/household/voice` stores or clears the choice and answers the same. A
voice the provider does not offer now is 422 `HouseholdVoiceRefused`, and one that cannot be checked because the list
cannot be read is 503; neither stores anything. Clearing needs no list. Speech reads the choice on each reply.

One log line per write (the writer's `inference.voice_set`) and one per refusal (`inference.voice_refused`: household,
person, reason)."""

import logging
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import logs, services
from ..inference.speech import Voice
from ..inference.voice_choice_write import VoiceChoiceWriter
from ..inference.voices import HouseholdVoices, VoiceChoice, VoiceOffer, VoiceOffers, VoicesUnavailable, VoicesUnlisted
from .household_voice_models import HouseholdVoiceRefused, HouseholdVoiceRequest, HouseholdVoiceResponse, VoiceModel
from .models import ErrorResponse
from .person import Person

router = APIRouter()
log = logging.getLogger("ashley.api")
_READ: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the choice could not be read or written, or a new one "
          "could not be checked against the provider's list"}}
_WRITE: dict[int | str, dict[str, Any]] = {
    **_READ, 403: {"model": ErrorResponse, "description": "`forbidden`: the request came from another site"},
    422: {"model": HouseholdVoiceRefused, "description": "a voice the provider does not offer now; nothing was stored. A "
          "body outside the request's schema gets FastAPI's own validation error, which is not this schema"}}


def _unavailable(detail: str = "her voice is unavailable right now; try again shortly") -> JSONResponse:
    return JSONResponse(status_code=503, content=ErrorResponse(code="unavailable", detail=detail).model_dump())


def _voice(v: Voice | None) -> VoiceModel | None:
    return None if v is None else VoiceModel(voice_id=v.id, name=v.name)


async def _read(household_id: int) -> HouseholdVoiceResponse | JSONResponse:
    try:
        chosen = await services.get(HouseholdVoices).of_household(household_id)
    except VoicesUnavailable:
        return _unavailable()
    offer: VoiceOffer | None = None
    unreadable = False
    try:
        offer = await services.get(VoiceOffers).now()
    except VoicesUnlisted:
        unreadable = True
    return HouseholdVoiceResponse(
        chosen_voice=_voice(chosen and chosen.voice), shipped_voice=_voice(offer and offer.shipped),
        voices=[] if offer is None else [VoiceModel(voice_id=v.id, name=v.name) for v in offer.voices],
        listing="unreadable" if unreadable else "unwired" if offer is None else "listed")


@router.get("/api/household/voice", response_model=HouseholdVoiceResponse, responses=_READ)
async def read_household_voice(signed_in: Person) -> HouseholdVoiceResponse | JSONResponse:
    """200 `HouseholdVoiceResponse`; 401 `unauthorized`; 503 `unavailable`."""
    return await _read(signed_in.person.household_id)


@router.put("/api/household/voice", response_model=HouseholdVoiceResponse, responses=_WRITE)
async def write_household_voice(signed_in: Person, body: HouseholdVoiceRequest) -> HouseholdVoiceResponse | JSONResponse:
    """200 `HouseholdVoiceResponse` as stored; 401 `unauthorized`; 403 `forbidden`; 422 `HouseholdVoiceRefused`; 503
    `unavailable`."""
    person = signed_in.person
    choice: VoiceChoice | None = None
    if body.voice_id is not None:
        try:
            offer = await services.get(VoiceOffers).now()
        except VoicesUnlisted:
            return _unavailable("the provider's voices could not be read, so nothing was changed")
        choice = None if offer is None else next(
            (VoiceChoice(offer.provider, v) for v in offer.voices if v.id == body.voice_id), None)
        if choice is None:
            logs.info(log, "inference.voice_refused", household=person.household_id, person=person.id,
                      reason="not_offered")
            return JSONResponse(status_code=422, content=HouseholdVoiceRefused(
                reason="not_offered", detail="that voice is not one she can use now").model_dump())
    try:
        await services.get(VoiceChoiceWriter).put(person.household_id, person.id, choice)
    except VoicesUnavailable:
        return _unavailable()
    return await _read(person.household_id)
