"""`GET` and `PUT /api/household/voice`: the session's household's choice stored by name and cleared, only a voice the
provider lists now taken, and a list that cannot be read said so with the choice kept."""

from collections.abc import Generator

import httpx2
import psycopg
import pytest
from ashley import logs, services
from ashley.api.household_voice_models import HouseholdVoiceRefused, HouseholdVoiceResponse
from ashley.api.models import ErrorResponse
from ashley.api.person import SESSION_COOKIE
from ashley.inference import kinds
from ashley.inference.elevenlabs_tts import ElevenLabsSpeaker
from ashley.inference.keyed import Built, KeyedProvider
from ashley.inference.keyed_providers import KeyedProviders
from ashley.inference.model import Route
from ashley.inference.provider_keys import KeyInForce, KeysUnavailable, ProviderKeys
from ashley.inference.routed_voices import RoutedVoices
from ashley.inference.routes import Routes
from ashley.inference.speech import Voice
from ashley.inference.voice_choice_write import NullVoiceChoiceWriter, VoiceChoiceWriter
from ashley.inference.voices import HouseholdVoices, NullHouseholdVoices, VoiceOffer, VoiceOffers, VoicesUnlisted
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, events, migrated_template as migrated_template
from fastapi.testclient import TestClient
from speech_support import routes_for, run
from spend_support import signed_in

PUBLIC = "https://ashley.test"
WRITE = {"Origin": PUBLIC}
PATH = "/api/household/voice"
WILLOW, RIVER, SHIPPED = Voice("w-id", "Willow"), Voice("r-id", "River"), Voice("s-id", "Alder")


class Offers(VoiceOffers):
    def __init__(self) -> None:
        self.offer: VoiceOffer | None = VoiceOffer("elevenlabs", (RIVER, WILLOW), SHIPPED)
        self.down = False

    async def now(self) -> VoiceOffer | None:
        if self.down:
            raise VoicesUnlisted("elevenlabs")
        return self.offer


type Wired = tuple[TestClient, str, int, Offers]


@pytest.fixture
def client(db_url: str) -> Generator[Wired]:
    token, household = signed_in(db_url)
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC))
    offers = Offers()
    services.register(VoiceOffers, offers)
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        c.cookies.set(SESSION_COOKIE, token, domain="ashley.test")
        yield c, db_url, household, offers


def stored(url: str) -> list[tuple[int, str, str, str]]:
    with psycopg.connect(url) as conn:
        return [(int(h), str(p), str(v), str(n)) for h, p, v, n in conn.execute(
            "SELECT household_id, provider, voice_id, name FROM household_voices ORDER BY household_id").fetchall()]


def read(c: TestClient) -> HouseholdVoiceResponse:
    got = c.get(PATH)
    assert got.status_code == 200, got.text
    return HouseholdVoiceResponse.model_validate(got.json())


def put(c: TestClient, voice_id: str | None) -> HouseholdVoiceResponse:
    got = c.put(PATH, json={"voice_id": voice_id}, headers=WRITE)
    assert got.status_code == 200, got.text
    return HouseholdVoiceResponse.model_validate(got.json())


def test_a_new_household_has_no_choice_and_is_offered_the_providers_voices(client: Wired) -> None:
    c, url, _, _ = client
    got = read(c)
    assert got.chosen_voice is None and got.listing == "listed" and stored(url) == []
    assert [v.name for v in got.voices] == ["River", "Willow"] and got.shipped_voice and got.shipped_voice.name == "Alder"


def test_a_choice_is_stored_by_its_listed_name_changed_and_cleared(client: Wired, capsys: pytest.CaptureFixture[str]) -> None:
    c, url, household, _ = client
    first = put(c, "w-id").chosen_voice
    assert first is not None and first.name == "Willow"
    assert stored(url) == [(household, "elevenlabs", "w-id", "Willow")]
    second = put(c, "r-id").chosen_voice
    assert second is not None and second.name == "River" and len(stored(url)) == 1
    assert put(c, None).chosen_voice is None and stored(url) == []
    lines = events(capsys.readouterr().out, "inference.voice_set")
    assert [line["outcome"] for line in lines] == ["set", "set", "cleared"] and "Willow" not in str(lines)


def test_another_households_choice_is_neither_answered_nor_touched(client: Wired) -> None:
    c, url, household, _ = client
    with psycopg.connect(url, autocommit=True) as conn:
        other = admin.add_household(conn, "next door", "UTC")
        conn.execute("INSERT INTO household_voices (household_id, provider, voice_id, name) "
                     "VALUES (%s, 'elevenlabs', 'r-id', 'River')", (other,))
    assert read(c).chosen_voice is None
    put(c, "w-id")
    put(c, None)
    assert stored(url) == [(other, "elevenlabs", "r-id", "River")] and other != household


@pytest.mark.parametrize("wired", [True, False])
def test_a_voice_not_on_the_list_is_refused_and_nothing_is_stored(client: Wired, wired: bool) -> None:
    c, url, _, offers = client
    offers.offer = offers.offer if wired else None
    got = c.put(PATH, json={"voice_id": "typed-id"}, headers=WRITE)
    assert got.status_code == 422 and HouseholdVoiceRefused.model_validate(got.json()).reason == "not_offered"
    assert stored(url) == [] and read(c).listing == ("listed" if wired else "unwired")


def test_when_the_list_cannot_be_read_the_page_says_so_and_the_choice_stays(client: Wired) -> None:
    c, url, household, offers = client
    put(c, "w-id")
    offers.down = True
    got = read(c)
    assert got.listing == "unreadable" and got.voices == [] and got.chosen_voice and got.chosen_voice.name == "Willow"
    refused = c.put(PATH, json={"voice_id": "r-id"}, headers=WRITE)
    assert refused.status_code == 503 and stored(url) == [(household, "elevenlabs", "w-id", "Willow")]
    assert put(c, None).chosen_voice is None and stored(url) == [], "going back to the shipped voice needs no list"


@pytest.mark.parametrize("body", [{}, {"voice_id": ""}, {"voice_id": "x" * 129}, {"voice_id": 5},
                                  {"voice_id": "w-id", "provider": "x"}])
def test_a_body_outside_the_schema_is_fastapis_own_422(client: Wired, body: dict[str, object]) -> None:
    c, url, _, _ = client
    got = c.put(PATH, json=body, headers=WRITE)
    assert got.status_code == 422 and "reason" not in got.json() and stored(url) == []


def test_from_another_site_it_is_403_and_without_a_session_401(client: Wired) -> None:
    c, url, _, _ = client
    assert c.put(PATH, json={"voice_id": "w-id"}, headers={"Origin": "https://evil.test"}).status_code == 403
    c.cookies.clear()
    for got in (c.get(PATH), c.put(PATH, json={"voice_id": "w-id"}, headers=WRITE)):
        assert got.status_code == 401 and ErrorResponse.model_validate(got.json()).code == "unauthorized"
    assert stored(url) == []


def test_when_the_store_is_not_wired_it_is_503(client: Wired) -> None:
    c, _, _, _ = client
    services.register(VoiceChoiceWriter, NullVoiceChoiceWriter())
    assert c.put(PATH, json={"voice_id": "w-id"}, headers=WRITE).status_code == 503
    services.register(HouseholdVoices, NullHouseholdVoices())
    assert c.get(PATH).status_code == 503


class Keys(ProviderKeys):
    async def in_force(self) -> dict[str, KeyInForce]:
        return {"elevenlabs": KeyInForce("elevenlabs", "from-the-room", 1)}


class NoKeys(ProviderKeys):
    async def in_force(self) -> dict[str, KeyInForce]:
        raise KeysUnavailable("down")


def offered(keys: ProviderKeys, status: int = 200) -> VoiceOffer | None:
    voices = [{"voice_id": v.id, "name": v.name, "category": "premade"} for v in (WILLOW, SHIPPED, RIVER)]

    def build(key: str) -> Built:
        async def close() -> None:
            return None
        http = httpx2.AsyncClient(base_url="https://api.test", transport=httpx2.MockTransport(
            lambda r: httpx2.Response(status, json={"voices": voices, "has_more": False})))
        return Built((ElevenLabsSpeaker("elevenlabs", http),), {}, close)

    keyed = KeyedProviders([KeyedProvider(kinds.ELEVENLABS.kind, frozenset({"elevenlabs"}), build)], keys, {})
    route = Route("elevenlabs", "m", 5.0, params={"voice_id": SHIPPED.id})
    return run(RoutedVoices(Routes(routes_for("speak").by_task, 300.0, {"speak": (route,)}), keyed).now())


def test_the_offer_is_the_wired_speak_routes_with_the_shipped_voice_apart(capsys: pytest.CaptureFixture[str]) -> None:
    logs.setup()
    assert offered(Keys()) == VoiceOffer("elevenlabs", (RIVER, WILLOW), SHIPPED)
    assert offered(NoKeys()) is None
    with pytest.raises(VoicesUnlisted):
        offered(Keys(), 401)
    assert [line["outcome"] for line in events(capsys.readouterr().out, "inference.voices")] == ["ok", "unavailable"]
