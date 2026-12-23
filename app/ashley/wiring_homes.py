"""Each household's Home Assistant and the tools built over it: the composition root's homes, presence, calendar,
look-up and action-judge registrations (`ashley.wiring.wire` calls `wire_homes`)."""

from collections.abc import Callable, Coroutine
from functools import partial
from typing import Any

import httpx2

from . import services
from .connections.address_in_force import AddressInForce
from .connections.connections import Connections
from .home_assistant import adapters as home_assistant_adapters
from .home_assistant import house_values, irreversible, zone
from .home_assistant.connected_homes import ConnectedHomes
from .home_assistant.ha_held import SocketStates
from .home_assistant.held_states import HeldStates
from .home_assistant.homes import Home, Homes
from .looks import config as looks_config
from .people.people import People
from .printables.config import PrintablesConfig
from .senses.calendar import Calendar
from .senses.homes_calendar import HomesCalendar
from .senses.homes_presence import HomesPresence
from .senses.presence import Presence
from .settings import Settings
from .tools import home_assistant_config, home_location, house_look_config, house_state_config, look_up_config, page_reader, printables_fetch, search_config, site_probe
from .tools.action_judge import ActionJudge
from .tools.action_judge_model import ModelActionJudge
from .tools.composite import CompositeTools
from .tools.everyday import Everyday, HomesEveryday
from .tools.house_act import Rules
from .tools.house_tools import HouseTools
from .tools.look_up import LookUpTools
from .tools.look_up_config import LookUpConfig
from .tools.pages import Pages
from .tools.places import PlacesTools
from .tools.search_connection import KIND as SEARXNG, ConnectedWebSearch
from .tools.tools import Tools
from .tools.web_search import WebSearch
from .tools.printables_search import PrintablesSearchTools
from .wiring_cameras import register as register_cameras


def wire_homes(settings: Settings, closers: list[Callable[[], Coroutine[Any, Any, None]]]) -> None:
    """Each household's Home Assistant from its connection; presence and the everyday tools over each household's own,
    and the action judge that a turn which has read outside words asks about a consequential change."""
    homes = ConnectedHomes(services.get(Connections))
    closers.append(homes.close)
    services.register(Homes, homes)
    closers.append(home_assistant_adapters.register())
    register_cameras(looks_config.load().max_recordings)
    services.register(HeldStates, SocketStates())
    services.register(Presence, HomesPresence(services.get(People)))
    services.register(Calendar, HomesCalendar())
    shared, over_house, without_house = tools(closers, settings.searxng_url)
    services.register(Tools, shared)
    services.register(ActionJudge, ModelActionJudge())
    services.register(Everyday, HomesEveryday(over_house, without_house))


def tools(closers: list[Callable[[], Coroutine[Any, Any, None]]],
          searxng_url: str) -> tuple[Tools, Callable[[Home], Tools], Callable[[int], Tools]]:
    """The look-up over the web, for a household with no house, and what builds a household's tools over its house:
    the house's tools and the look-up with places near it. All share one search client. The web is searched only
    while there is an address, the SearXNG connection's or `searxng_url` where there is none, read on each use."""
    config = search_config.load()
    looking = look_up_config.load()
    house = home_assistant_config.load()
    state = house_state_config.load()
    look = house_look_config.load()
    rules = Rules(house.excluded, (), irreversible.load())
    search_http = httpx2.AsyncClient(headers={"User-Agent": "ashley (household assistant)"})
    closers.append(search_http.aclose)
    web = ConnectedWebSearch(search_http, config, AddressInForce(lambda: services.get(Connections), SEARXNG.name, searxng_url))
    models = printables_fetch.register(search_http)
    page_reader.register(search_http)
    site_probe.register()

    def look_up(places: Tools | None) -> Tools:
        return LookUpTools(partial(look_up_sources, web, places, models, search_http, looking), looking)

    def over(home: Home) -> Tools:
        places = PlacesTools(search_http, config, partial(zone.home, home.home_assistant),
                              partial(home_location.own, home.household_id))
        return CompositeTools({"house": HouseTools(home.house, rules, look, state, house.guidance, home.household_id,
                                                   values=partial(house_values.read, home.household_id)),
                               "search": look_up(places)})

    def without_house(household_id: int) -> Tools:
        places = PlacesTools(search_http, config, home_location.no_house, partial(home_location.own, household_id))
        return CompositeTools({"search": look_up(places)})

    return CompositeTools({"search": look_up(None)}), over, without_house


def look_up_sources(web: WebSearch | None, places: Tools | None, models: PrintablesConfig,
                     http: httpx2.AsyncClient, config: LookUpConfig) -> Tools:
    """One look-up's sources: the web and its pages when wired, numbered for this look-up alone, Printables' models,
    numbered on from them, and places when wired."""
    search: dict[str, Tools] = {} if web is None else {"web": Pages(web, http, config)}
    search["printables"] = PrintablesSearchTools.over(models)
    if places is not None:
        search["places"] = places
    return CompositeTools(search)
