"""The tools one turn offers: its household's everyday tools (`tools.everyday.HouseholdTools`), the catalogue every
turn of the household shares, plus the sources this turn's `Inbound` fields call for, each built for this turn alone
and gone when it ends. A turn that calls for none gets the household's everyday tools alone. Chosen from fields the adapter set, never from what was said."""

from collections.abc import Callable, Mapping
from functools import partial

from .. import services
from ..connections.connections import Connections
from ..conversations.model import Hearer
from ..runs.sandbox import Sandbox
from ..codehost import config as codehost_config
from ..senses.held_bench import OnBench
from ..tools.arrival import Arrival
from ..tools.at_bench import AtBench
from ..tools.bench_automations import BenchAutomationTools
from ..tools.bench_files import BenchFileTools
from ..tools.bench_focus import BenchFocusTools
from ..tools.bench_image import BenchImageTools
from ..tools.bench_jobs import BenchJobTools
from ..tools.bench_printables import BenchPrintablesTools
from ..tools.bench_look import BenchLookTools
from ..tools.bench_media import BenchMediaTools
from ..tools.claude_code import ClaudeCodeTools
from ..tools.claude_code_config import load as claude_code_config
from ..tools.code_host import CodeHostTools
from ..tools.bench_run import BenchRunTools
from ..tools.bench_skills import BenchSkillTools
from ..tools.bench_stage import BenchStageTools
from ..tools.bench_tidy import BenchTidyTools
from ..tools.bench_watch import BenchWatchTools
from ..tools.browser_session import BrowserSessionTools, drives
from ..tools.bench_tools import BenchTools
from ..tools.composite import CompositeTools
from ..tools.discord_home_tools import HomeTools
from ..tools.discord_read import DiscordReadTools
from ..tools.errand_house import ErrandHouseTools
from ..tools.errand_step import ErrandStepTools
from ..tools.everyday import HouseholdTools
from ..tools.excluding import is_excluded
from ..tools.look_into import LookIntoTools
from ..tools.house_change import CHANGE, HouseChangeTools
from ..tools.mail import MailTools
from ..tools.money import MoneyTools
from ..tools.money_config import load as money_config
from ..tools.calendar_config import load as calendar_config
from ..tools.calendar_tools import CalendarTools
from ..tools.printing import PrintingTools
from ..tools.printing_config import load as printing_config
from ..tools.printing_queue import PrintQueueTools
from ..tools.printing_slice import PrintSliceTools
from ..tools.printing_upload import PrintUploadTools
from ..tools.show_card import ShowCardTools
from ..tools.stock_tools import StockTools
from ..tools.todo_tools import TodoTools
from ..tools.camera_tools import CameraTools
from ..tools.move_page import MovePageTools
from ..tools.only import Only
from ..tools.reading import Reading
from ..tools.readers import ReaderTools
from ..tools.open_bench import OpenBenchTools
from ..tools.reminders import ReminderTools
from ..tools.results import Results
from ..tools.run_code import RunCodeTools
from ..tools.standing_method import StandingMethodTools
from ..tools.tools import Tools
from ..tools.watches import WatchTools
from ..workshop.model import Owner
from . import said_links, standing
from .chat_bench import ChatBenchTools
from .audience import calendar_use_of, owner_alone, use_of
from .limits import load as load_limits, smallest_result_chars
from .devices_tool import DeviceTools
from .find_tool import FindTools
from .screen_feed_tools import ScreenFeedTools
from .screen_tools import ScreenTools
from .model import Inbound
from .wake import reminder_device

EVERYDAY = "everyday"
"""The key the household's everyday tools go under when a turn adds sources; first, so its tools and instructions lead."""
READERS = "readers"
"""The key `send_readers` goes under, last: its readers read with the turn's other tools as narrowed, never with it."""
_MONEY = money_config()
_PRINTING = printing_config()
_CALENDAR = calendar_config()
_CODE_HOST = codehost_config.load()
_CLAUDE_CODE = claude_code_config()
READABLE_CHARS = smallest_result_chars(load_limits())
AT_BENCH = frozenset({"bench", "tidy", "automations", "skills", "files", "printables", "bench_watch", "look", "image",
                      "media", "jobs", "bench_run", "print_upload", "stage"})
"""The keys of the sources that work one bench: every tool that takes one of its pieces' ids is under one of these."""
ERRAND = "errand"
"""The key `check_again` goes under on a check of an errand, beside the turn's tools as narrowed, never narrowed itself."""
METHOD = "method"
"""The key a standing errand's method goes under, beside the turn's tools as narrowed, never narrowed itself."""


def for_turn(inbound: Inbound, said: tuple[int, int] | None = None, arrival: Arrival | None = None,
             results: Results | None = None) -> Tools:
    """What `inbound`'s turn offers: with `bench_id` and a known speaker, that bench's tools (`bench`), worked as her
    on the speaker's bench, its Home Assistant automation tools (`automations`, an empty catalogue while the
    household has no house) and its kind of work with the household's skill for it (`skills`); with `opens_benches` and a known speaker, opening a bench for them (`open_bench`); with
    `on_page` and a known speaker, moving their page (`page`); on a channel that names no one, where a voice match named
    the speaker (`heard_as`), working at their bench by voice (`focus`) and, at the bench their focus holds (`moved_to`),
    its tools worked as them (`_by_voice`); with a known speaker or a device's own thread (`device_id`),
    arranging the household's screens (`screen`; the thread's own screen alone on a device's thread); where the reply reaches the speaker alone
    (`audience.owner_alone`) and connections can be opened, their household's finances (`money`), the print queue (`print_queue`, slicing a library file for it (`print_slice`), and on a bench `print_upload`), the speaker's own code host (`code_host`) Claude Code sessions (`claude_code`) and watches on what they connected (`watches`), each an
    empty catalogue until they connect one; with a known speaker,
    searching what the household keeps for the turn's hearer (`find`), reading the mailboxes the resource gate allows the turn (`mail`, `ConnectionResources.usable`: any turn, speaker or not), setting reminders (`reminders`), reading the household's devices (`devices`), and listing and cancelling theirs only where the reply reaches them alone; with
    `said` (the conversation id and the person turn's id), a browser she drives (`browser`, offered only where one is wired), and with a `Sandbox` that runs some language, running code
    (`code`), recorded against that turn, whoever spoke, but on a bench with a known speaker running its code pieces
    instead (`bench_run`), recorded against the bench and the turn: code on a bench is a piece, never a loose run, and past
    `max_runs_per_turn` of them handed to a worker (`jobs`, `tools.bench_jobs`) where `hands_off`.
    On a chat's thread (`chat_id`) with no bench, the bench tools of the chat's bench, made when she first adds a piece
    (`chat_bench`). With `moved_to`, the bench's tools are that bench's, not the thread's, and
    with `arrival` fresh (the bench was opened in this turn) or `lead` (the message opened it) its instructions tell her
    to lead (`bench_lead`).
    `arrival` is told by `open_bench` and `move_page`. With `tools_only`, all of that narrowed to the tools it
    names; with `reads_only`, to those that change nothing, where the reply reaches the speaker alone and else to none.
    From a server channel (`discord_channel`) with a known speaker, reading that channel's recent messages (`discord_read`). With a known speaker, `send_readers` (`readers`) too, whose readers read with the turn's other tools, so narrowed. `results` is the turn's numbered search results (`tools.results`), which her bench tools name a site or video
    by; the conversation she is in (`said`) is what they check a URL the person gave against. With `errand` and a known
    speaker, `check_again` (`errand`) beside all of that, not narrowed, and `house_change`, which there only proposes a
    config (`tools.errand_house`), when the check's tools do not name it and it may ask the person; with `method` and a known speaker, the
    standing errand's method (`method`) likewise. A turn nobody spoke that begins with her look at a recording (`Inbound.seen`) is offered the camera tools. On a turn tending her home channel (`Inbound.tends_home`), the tools
    that change that channel (`home`), and on no other turn."""
    everyday = HouseholdTools(inbound.household_id)

    def usable() -> Tools:
        """What the speaker has in this turn except the reminder tools: what a reminder may name."""
        rest = {k: v for k, v in added.items() if k not in ("reminders", "watches")}
        return CompositeTools({EVERYDAY: everyday, **rest, READERS: readers})

    added = {**sources(inbound, arrival, said and said[0], results, said, usable), **_mail(inbound),
             **_code(inbound, said), **_browser(inbound, said), **_home(inbound)}
    own = narrowed(inbound, CompositeTools({EVERYDAY: everyday, **added}) if added else everyday)
    readers = ReaderTools(lambda names: Reading(Only(own, names)))
    if inbound.speaker_id is None:
        return own
    turn = narrowed(inbound, CompositeTools({EVERYDAY: everyday, **added, READERS: readers}))
    beside: dict[str, Tools] = {}
    if inbound.errand is not None:
        beside[ERRAND] = ErrandStepTools(inbound.household_id, inbound.errand)
        if not _names_change(inbound) and not inbound.tells_next and owner_alone(inbound):
            beside["house_change"] = added["house_change"]
    if inbound.method is not None:
        beside[METHOD] = StandingMethodTools(inbound.household_id, inbound.method)
    return CompositeTools({"turn": turn, **beside}) if beside else turn


def narrowed(inbound: Inbound, offered: Tools) -> Tools:
    """`offered` as `inbound` narrows it: to its reads with `reads_only` (to none unless the reply reaches the speaker
    alone), then to the tools `tools_only` names."""
    if inbound.reads_only:
        offered = Reading(offered) if owner_alone(inbound) else Only(offered, ())
    return offered if inbound.tools_only is None else Only(offered, inbound.tools_only)


def _names_change(inbound: Inbound) -> bool:
    """Whether the turn's own tools include `house_change`."""
    return inbound.tools_only is not None and is_excluded(CHANGE, inbound.tools_only)


def _house_change(inbound: Inbound, person: int, turn: tuple[int, int] | None) -> Tools:
    """Changing the house's configuration; on a check of an errand, only as a check may (`tools.errand_house`)."""
    source = HouseChangeTools(inbound.household_id, person, private=owner_alone(inbound), turn=turn,
                              unasked=standing.nobody_asked(inbound))
    if inbound.errand is None:
        return source
    return ErrandHouseTools(source, inbound.household_id, person, inbound.errand, named=_names_change(inbound))


def hands_off(inbound: Inbound) -> bool:
    """Whether this turn may hand a bench job to a worker: a bench's talk, the reply reaching the speaker alone, and
    nobody having woken it, so a woken turn cannot chain jobs."""
    return owner_alone(inbound) and not inbound.unprompted


def _home(inbound: Inbound) -> Mapping[str, Tools]:
    home = inbound.tends_home
    return {} if home is None else {"home": HomeTools(home)}


def _mail(inbound: Inbound) -> Mapping[str, Tools]:
    """Her mail tools for every turn, whoever speaks: which mailboxes a turn may use is the resource gate's to say."""
    return {"mail": MailTools(use_of(inbound), READABLE_CHARS)} if services.get(Connections).can_open() else {}


def _code(inbound: Inbound, said: tuple[int, int] | None) -> Mapping[str, Tools]:
    if said is None or not services.get(Sandbox).languages():
        return {}
    bench, person = _bench_of(inbound), _worker(inbound)
    if bench is not None and person is not None:
        return {"bench_run": _at(inbound, bench, BenchRunTools(inbound.household_id, person, bench, *said,
                                                               hand_off=hands_off(inbound)))}
    return {"code": RunCodeTools(inbound.household_id, *said)}


def _worker(inbound: Inbound) -> int | None:
    """Whose bench the turn works at: the speaker the channel names, else the person a voice match named (`heard_as`)."""
    return inbound.speaker_id if inbound.speaker_id is not None else inbound.heard_as


def _browser(inbound: Inbound, said: tuple[int, int] | None) -> Mapping[str, Tools]:
    if said is None or not drives():
        return {}
    return {"browser": BrowserSessionTools(inbound.household_id, said[0])}


def _bench_of(inbound: Inbound) -> int | None:
    return inbound.bench_id if inbound.moved_to is None else inbound.moved_to


def _seen(inbound: Inbound, turn: tuple[int, int] | None) -> Mapping[str, Tools]:
    """The camera tools for a turn nobody spoke that begins with her look at a recording (`Inbound.seen`), whose call is
    in its first step: the tool a prompt holding a call must offer."""
    return {"camera": CameraTools(inbound.household_id, *turn)} if inbound.seen is not None and turn is not None else {}


def _screen(inbound: Inbound) -> Mapping[str, Tools]:
    """Her screen tools for a known speaker, and for a turn on a device's own thread whoever speaks; which screens that
    reaches is the tools' to say."""
    if inbound.speaker_id is None and inbound.device_id is None:
        return {}
    ids = (inbound.household_id, inbound.speaker_id, inbound.device_id)
    return {"screen": CompositeTools({"arrange": ScreenTools(*ids), "feed": ScreenFeedTools(*ids)})}


def _bench(inbound: Inbound, person: int, bench: int, arrival: Arrival | None, conversation_id: int | None,
           results: Results | None, turn: tuple[int, int] | None) -> dict[str, Tools]:
    """Bench `bench`'s tools, worked as `person` on their bench."""
    household = inbound.household_id
    found: dict[str, Tools] = {}
    found["bench"] = BenchTools(household, person, bench, lead=inbound.lead or (arrival is not None and arrival.fresh),
                                results=results,
                                said=None if conversation_id is None else said_links.by_people(conversation_id),
                                turns=None if conversation_id is None else said_links.turns_by_people(conversation_id),
                                turn_id=None if turn is None else turn[1], conversation_id=conversation_id)
    found["tidy"] = BenchTidyTools(bench)
    found["automations"] = BenchAutomationTools(household, person, bench)
    found["skills"] = BenchSkillTools(household, person, bench)
    found["files"] = BenchFileTools(household, person, bench)
    found["printables"] = BenchPrintablesTools(household, person, bench, results)
    found["bench_watch"] = BenchWatchTools(household, person, bench)
    if inbound.chat_id is not None and inbound.moved_to is None:
        found["stage"] = BenchStageTools(household, person, bench, inbound.chat_id)
    if turn is not None:
        found["look"] = BenchLookTools(household, person, bench, *turn)
        found["image"] = BenchImageTools(household, person, bench, turn[0])
        found["media"] = BenchMediaTools(household, person, bench, *turn)
        if hands_off(inbound):
            found["jobs"] = BenchJobTools(household, person, bench, turn, services.get(Connections).can_open())
    return {key: _at(inbound, bench, tools) for key, tools in found.items()}


def _at(inbound: Inbound, bench: int, tools: Tools) -> Tools:
    """`tools` as `bench`'s, which is the turn's chat's unless the page moved to it."""
    return AtBench(tools, OnBench(bench, inbound.chat_id if inbound.moved_to is None else None))


def _by_voice(inbound: Inbound, arrival: Arrival | None, conversation_id: int | None, results: Results | None,
              turn: tuple[int, int] | None) -> dict[str, Tools]:
    """On a voice channel that names no one: working at a bench by voice (`focus`), offered whoever the voice match names
    so the prompt a wake warms is the one its turn sends, and reaching only the benches of the person a voice match named
    (`heard_as`); at the bench the turn is at (`moved_to`, their voice focus), its tools, worked as them, but for
    `skills`: a skill is the household's, and a voice match is not enough to change it."""
    person = inbound.heard_as
    bench = None if person is None else _bench_of(inbound)
    if inbound.channel != "voice":
        return {}
    found: dict[str, Tools] = {"focus": BenchFocusTools(inbound.household_id, person, arrival, bench)}
    if person is not None and bench is not None:
        found.update(_bench(inbound, person, bench, arrival, conversation_id, results, turn))
        del found["skills"]
    return found


def look_into_of(inbound: Inbound, person: int, turn: tuple[int, int] | None) -> dict[str, Tools]:
    """Looking into something past this turn (`look_into`), for the speaker `person`, who alone is told what it finds;
    not on a turn nobody is waiting on, so a look never starts another."""
    if turn is None or inbound.unprompted:
        return {}
    return {"look_into": LookIntoTools(inbound.household_id, person, turn)}


def sources(inbound: Inbound, arrival: Arrival | None = None, conversation_id: int | None = None,
            results: Results | None = None, turn: tuple[int, int] | None = None,
            usable: Callable[[], Tools] | None = None) -> Mapping[str, Tools]:
    if inbound.speaker_id is None:
        return {**_screen(inbound), **_seen(inbound, turn), **_by_voice(inbound, arrival, conversation_id, results, turn)}
    household, person = inbound.household_id, inbound.speaker_id
    bench = _bench_of(inbound)
    found: dict[str, Tools] = {} if bench is None else _bench(inbound, person, bench, arrival, conversation_id, results, turn)
    found.update(look_into_of(inbound, person, turn))
    if bench is None and inbound.chat_id is not None:
        found["bench"] = ChatBenchTools(Owner(household, person), inbound.chat_id,
                                        lambda b: _bench(inbound, person, b, arrival, conversation_id, results, turn),
                                        arrival or Arrival())
    if inbound.opens_benches:
        found["open_bench"] = OpenBenchTools(household, person, arrival)
    if inbound.on_page:
        found["page"] = MovePageTools(household, person, arrival)
    if services.get(Connections).can_open():
        found["printing"] = PrintingTools(household, _PRINTING)
        found["show"] = ShowCardTools(household, _PRINTING, person)
        found["stock"] = StockTools(household, _PRINTING)
        found["calendar"] = CalendarTools(calendar_use_of(inbound), _CALENDAR)
        found["todo"] = TodoTools(household)
        if turn is not None:
            found["camera"] = CameraTools(household, *turn)
    if owner_alone(inbound) and services.get(Connections).can_open():
        found["money"] = MoneyTools(household, _MONEY)
        found["print_queue"] = PrintQueueTools(household, _PRINTING)
        found["print_slice"] = PrintSliceTools(household, _PRINTING)
        if bench is not None:
            found["print_upload"] = _at(inbound, bench, PrintUploadTools(household, person, bench))
    if owner_alone(inbound) and services.get(Connections).can_open():
        found["code_host"] = CodeHostTools(household, person, bench, _CODE_HOST, READABLE_CHARS)
        found["claude_code"] = ClaudeCodeTools(household, person, _CLAUDE_CODE, READABLE_CHARS, bench)
        found["watches"] = WatchTools(household, person, bench_id=bench, turn=turn, usable=usable,
                                       unasked=standing.nobody_asked(inbound))
    if inbound.discord_channel is not None:
        found["discord_read"] = DiscordReadTools(inbound.discord_channel, READABLE_CHARS)
    found["reminders"] = ReminderTools(household, person, private=owner_alone(inbound), turn=turn, usable=usable,
                                       routable=partial(reminder_device.takes, household),
                                       unasked=standing.nobody_asked(inbound))
    found["devices"] = DeviceTools(household)
    found["find"] = FindTools(Hearer(household, person, owner_alone(inbound)))
    found.update(_screen(inbound))
    found["house_change"] = _house_change(inbound, person, turn)
    return found
