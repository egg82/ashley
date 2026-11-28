"""What the bot sees of its servers (`channels.discord.guilds_http.HttpGuilds` against a fake Discord REST API): the servers
it is in, a server's text channels only and in their order on the server, and each way a read can fail told apart so a
caller never mistakes "could not ask" for "none"."""

import asyncio
import json
import re
from collections.abc import Callable, Coroutine
from typing import Any

import httpx2
import pytest
from ashley.channels.discord.guilds import GuildsFailed, Named
from ashley.channels.discord.guilds_http import HttpGuilds

TOKEN = "zqx-guild-token-77"
GUILD = 1_234_567_890_123_456_789      # a real snowflake does not fit a browser's number
OTHER = 1_234_567_890_123_456_790
CHANNELS = [
    {"id": "40", "type": 4, "name": "Info", "position": 0},
    {"id": "52", "type": 0, "name": "random", "position": 2},
    {"id": "51", "type": 0, "name": "ashley", "position": 1},
    {"id": "60", "type": 2, "name": "voice", "position": 3},
    {"id": "53", "type": 5, "name": "news", "position": 4}]


def fake(status: int | None = None) -> Callable[[httpx2.Request], httpx2.Response]:
    def rest(request: httpx2.Request) -> httpx2.Response:
        if request.headers.get("authorization") != f"Bot {TOKEN}":
            return httpx2.Response(401)
        if status is not None:
            return httpx2.Response(status, json={"message": "no"})
        path = request.url.path.removeprefix("/api/v10")
        if path == "/users/@me/guilds":
            return httpx2.Response(200, json=[{"id": str(GUILD), "name": "Home", "owner": True},
                                              {"id": str(OTHER), "name": "Friends", "owner": False}])
        found = re.fullmatch(r"/guilds/(\d+)/channels", path)
        if found is not None and int(found.group(1)) == GUILD:
            return httpx2.Response(200, json=CHANNELS)
        return httpx2.Response(404, json={"message": "Unknown Guild", "code": 10004})
    return rest


def guilds(rest: Callable[[httpx2.Request], httpx2.Response], token: str = TOKEN) -> HttpGuilds:
    async def given() -> str:
        return token
    return HttpGuilds(given, httpx2.AsyncClient(transport=httpx2.MockTransport(rest)))


def failure(call: Callable[[], Coroutine[Any, Any, object]]) -> str:
    with pytest.raises(GuildsFailed) as e:
        asyncio.run(call())
    return e.value.reason


def test_the_servers_are_read_with_their_full_snowflake_ids() -> None:
    assert asyncio.run(guilds(fake()).servers()) == [Named(GUILD, "Home"), Named(OTHER, "Friends")]


def test_the_channels_are_only_the_text_ones_in_server_order() -> None:
    assert asyncio.run(guilds(fake()).channels(GUILD)) == [Named(51, "ashley"), Named(52, "random")]


def test_a_server_the_bot_is_not_in_is_not_found() -> None:
    assert failure(lambda: guilds(fake()).channels(OTHER)) == "not_found"


@pytest.mark.parametrize("status,reason", [(401, "refused"), (403, "refused"), (429, "unreachable"),
                                           (503, "unreachable"), (400, "unexpected")])
def test_each_way_a_read_fails_has_its_reason(status: int, reason: str) -> None:
    assert failure(lambda: guilds(fake(status)).servers()) == reason


def test_no_token_is_no_token_and_nothing_is_asked() -> None:
    asked: list[httpx2.Request] = []

    def rest(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return httpx2.Response(200, json=[])
    assert failure(lambda: guilds(rest, token="").servers()) == "no_token" and asked == []


def test_an_answer_that_is_not_a_list_of_named_ids_is_unexpected() -> None:
    assert failure(lambda: guilds(lambda r: httpx2.Response(200, content=json.dumps({"id": "1"}).encode())).servers()) == "unexpected"
    assert failure(lambda: guilds(lambda r: httpx2.Response(200, json=[{"name": "no id"}])).servers()) == "unexpected"


def test_no_answer_at_all_is_unreachable() -> None:
    def dead(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down")
    assert failure(lambda: guilds(dead).servers()) == "unreachable"
