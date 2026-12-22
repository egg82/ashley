"""A chat filed while her turn may only ask before it changes things: a call that could name the closed bench's pieces is
refused, not held, once the turn has followed the chat, since an OK would run it on the project's piece with that number.
Written with the fix, not blind."""

import pytest
from ashley import services
from ashley.inference.inference import Inference
from ashley.inference.model import ToolCall, ToolCalls, ToolResults
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from contract.conversations_support import scalar
from httpx2 import Response
from respond_support import ALANA, wired as wired
from test_agree_bench import INSTALL, file_chat, house as house, loose_chat, project_of, say, seen
from test_chat_agree import PASTED, Rig, rig as rig
from test_filing_midturn import Interrupted

NOTE = ToolCall("n1", "bench_add", {"kind": "note", "title": "Parts", "body": "M3 screws"})
READ = ToolCall("r1", "bench_read", {})


@pytest.mark.parametrize("read", [False, True])
def test_a_change_with_an_old_id_is_held_only_once_she_has_read_the_project(rig: Rig, read: bool) -> None:
    project, chat = project_of(rig, "Garage"), loose_chat(rig)

    def filing() -> Response:
        return file_chat(rig, chat, project)

    model = Interrupted(filing, (ToolCalls((NOTE,)), *((ToolCalls((READ,)),) if read else ()), ToolCalls((INSTALL,))))
    services.register(Inference, model)
    response = rig.signed_in(ALANA).post(say(chat), json={"text": "see this", "attachment": PASTED})

    assert response.status_code == 200, response.text
    assert "Parts" in [p["title"] for p in seen(rig, project)["pieces"]]
    told = {r.call_id: r for m in model.prompts[-1].messages if isinstance(m, ToolResults) for r in m.results}
    assert not told["n1"].is_error
    assert told["c1"].is_error is not read and ("bench_read" in told["c1"].content) is not read
    assert scalar(rig.url, "SELECT count(*) FROM proposals") == int(read)
