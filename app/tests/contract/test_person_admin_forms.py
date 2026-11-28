"""One smoke test per admin form of a person-id route: voice-forget and Discord mapping for another person of the
household. The permission matrix is the blind suite's. A is an admin of `home`, B a member, C is in `other`."""

from collections.abc import Generator

import psycopg
import pytest
from conversations_support import scalar
from memory_contract_support import WRITE, Cast, household_cast
from voice_support import satellite_row

SNOWFLAKE = "123456789012345678"


@pytest.fixture
def world(db_url: str) -> Generator[Cast]:
    with household_cast(db_url) as c:
        with psycopg.connect(db_url) as conn:
            conn.execute("UPDATE people SET admin = (id = %s)", (c.who["A"],))
        yield c


def test_an_admin_forgets_another_persons_prints(world: Cast) -> None:
    echo = satellite_row(world.url, world.hh["home"], name="kitchen echo").device.id
    for _ in range(2):
        scalar(world.url, "INSERT INTO voiceprints (household_id, person_id, model, vector, device_id) "
                          "VALUES (%s, %s, 'titanet', '[1,0]'::vector, %s) RETURNING id",
               (world.hh["home"], world.who["B"], echo))
    got = world.as_("A").client.delete(f"/api/memory/voice/{world.who['B']}", headers=WRITE)
    assert got.status_code == 200 and got.json() == {"deleted": 2}
    assert scalar(world.url, "SELECT count(*) FROM voiceprints WHERE person_id = %s", (world.who["B"],)) == 0


def test_an_admin_maps_a_discord_account_to_another_person(world: Cast) -> None:
    got = world.as_("A").client.post(f"/api/accounts/discord/{world.who['B']}", json={"discord_id": SNOWFLAKE},
                                     headers=WRITE)
    assert got.status_code == 204
    assert scalar(world.url, "SELECT person_id FROM accounts WHERE system = 'discord' AND external_id = %s",
                  (SNOWFLAKE,)) == world.who["B"]
