"""A person putting a camera into a chat (`POST /api/chats/{id}/cameras`): one they may be shown becomes a camera piece
under its own turn, holding the reference and titled as the camera; one off the household's list adds nothing."""

import json

from ashley import services
from ashley.api.chats_models import ChatDropped
from ashley.api.workshop_models import BenchDetail
from ashley.cameras.cameras import Cameras
from ashley.cameras.routed import RoutedCameras
from ashley.connections.connections import Connections
from ashley.connections.settings_read import SettingsReader
from ashley.home_assistant.cameras import NAME, HaCameras
from ashley.home_assistant.homes import Homes
from contract.conversations_support import scalar
from homes_support import AnyHousehold
from house_double_support import MemoryHouse, state
from money_support import HeldConnections
from respond_support import ALANA
from test_camera_port import BACK, PORCH, Settings as ListedCameras
from test_chat_own_pieces import TURNS, Box, box as box, db_url as db_url, loose, migrated_template as migrated_template


def test_a_camera_goes_into_a_chat_only_while_it_may_be_shown(box: Box, db_url: str) -> None:
    alana = box(ALANA)
    house = MemoryHouse()
    house.things = [state(PORCH, "Porch", "idle"), state(BACK, "Back garden", "idle")]
    held = HeldConnections()
    held.connect(ALANA.household_id, "http://ha.test", "k", NAME)
    connection = next(iter(held.held.values())).connection.id
    for interface, made in ((Connections, held), (Homes, AnyHousehold(house)),
                            (Cameras, RoutedCameras({NAME: HaCameras()}, 3)), (SettingsReader, ListedCameras())):
        services.register(interface, made)
    try:
        chat = loose(alana)
        hidden = alana.post(f"/api/chats/{chat}/cameras", json={"connection": connection, "camera": BACK})
        assert hidden.status_code == 404 and scalar(db_url, TURNS, (chat,)) == 0
        added = alana.post(f"/api/chats/{chat}/cameras", json={"connection": connection, "camera": PORCH})
        assert added.status_code == 200, added.text
        bench = ChatDropped.model_validate(added.json()).bench_id
        (piece,) = BenchDetail.model_validate(alana.get(f"/api/benches/{bench}").json()).pieces
        assert (piece.kind, piece.title, json.loads(piece.body)) == (
            "camera", "Porch", {"connection": connection, "camera": PORCH})
    finally:
        for interface in (Connections, Homes, Cameras, SettingsReader):
            services.unregister(interface)
