"""What a bench and its pieces are, as values. Bench ids are Postgres identities; a piece's id and a command's `seq` are
numbers within their bench (`commands`). Every time is timezone-aware UTC."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Size = Literal["small", "medium", "large", "full"]
"""How much of the bench a piece takes, as a class the client maps to its own grid: `small` a quarter of the width,
`medium` a half, `large` three quarters, `full` the whole row."""

SIZES: tuple[Size, ...] = ("small", "medium", "large", "full")

Author = Literal["person", "ashley"]
"""Who made a change: `person` or `ashley`."""


@dataclass(frozen=True)
class Pin:
    """Where a person fixed a piece on the bench's map: its top-left corner, in bench units, the goal centred at 0, 0."""

    x: int
    y: int


@dataclass(frozen=True)
class Box:
    """The size a person gave a piece on the bench's map, in bench units, within the rules' `rules.Layout`."""

    w: int
    h: int


@dataclass(frozen=True)
class Place:
    """Where a piece sits on its bench: `order`, its position among the bench's pieces (0 first; a bench's pieces hold
    exactly the orders 0 to n-1); `pin` and `box`, None until a person drags or resizes the piece on the map; and
    `size`, the size class of a piece on a device's screen, None on a bench; `held`, true when a person holds a screen
    piece's order and size, so her moves and removals leave it (`pins`). A value of its own so layout can move to
    Surfaces whole."""

    order: int
    size: Size | None = None
    pin: Pin | None = None
    box: Box | None = None
    held: bool = False

    def __post_init__(self) -> None:
        if self.order < 0:
            raise ValueError("a place's order is 0 or more")


@dataclass(frozen=True)
class By:
    """Who made a change: a person (`person_id` set) or her (`person_id` None). `outside` is set on a change of hers made
    in a turn that had read outside words: the piece it adds or edits is then marked `outside` for good. It is not stored
    with the command. `runner` is set on the bench jobs' runner alone, whose command is logged with it. `turn` is the
    person's turn a change was made in, logged with the command: for hers, so the turn's changes can be undone together
    (`Workshop.undo_turn`); for a person's own, the turn of theirs it was sent with from a chat, so it is drawn under
    that turn (`Workshop.own_turn_pieces`). None for a change made outside a turn."""

    person_id: int | None
    outside: bool = False
    runner: bool = False
    turn: int | None = None

    @property
    def author(self) -> Author:
        return "ashley" if self.person_id is None else "person"


HER = By(None)
RUNNER = By(None, runner=True)
"""The bench jobs' runner, the only author of a `by_code` kind's pieces (`rules.Kind.by_code`)."""


@dataclass(frozen=True)
class Text:
    """A piece's words: its `title`, and its `body` (the content of a `stored` kind, the source reference of a `live`
    one)."""

    title: str
    body: str


@dataclass(frozen=True)
class Piece:
    """One piece on a bench. `id` is the `seq` of the command that added it, unique within the bench and never reused.
    `version` starts at 1 and rises by one with every change to `text`, an undone edit included, never otherwise, so
    an edit based on a version another change has passed is refused. `changed_by` is the `seq` of the last command that
    added, edited, moved, archived or restored this piece (its own place; another piece's move that shifts its order
    does not count). A piece on the shelf keeps the place it left, and its `changed_by` is the archive's. `outside` is true
    once a turn that had read outside words wrote its text: it never clears, and what reads the piece is tainted by it."""

    id: int
    kind: str
    text: Text
    version: int
    place: Place
    changed_by: int
    outside: bool = False


@dataclass(frozen=True)
class Change:
    """The command a piece last changed by: when it was decided and who made it."""

    at: datetime
    by: By


@dataclass(frozen=True)
class Owner:
    """The person whose benches are being asked about, and their household. Every Workshop call names one, and a bench
    of anyone else is as good as absent."""

    household_id: int
    person_id: int


@dataclass(frozen=True)
class Match:
    """A bench or a piece a search found: the bench (`bench_id`, `bench_title`), the piece on it (`piece_id` and `kind`,
    both None when the match is the bench's own title), the `title` of what matched, when it was opened or last changed
    (`at`), a `snippet` of its text around the match and its `rank` (higher is better)."""

    bench_id: int
    bench_title: str
    piece_id: int | None
    kind: str | None
    title: str
    at: datetime
    snippet: str
    rank: float


@dataclass(frozen=True)
class Bench:
    """A bench, without its pieces. `closed_at` is None while it is open; a closed bench is kept, listed among the
    closed ones, and can be reopened. `piece_count` is how many pieces its layout holds now (not its shelf); `last_changed_at` is when its last accepted command was decided,
    not counting a Cue or a Point, which change nothing; None while it has none. `work` is its kinds of work in the order they load
    (kinds of the household's `Skills`), empty until she or the person sets one. `listed` is false for a chat's own bench,
    left out of the bench lists; `chat_count` is how many of the owner's chats, deleted ones left out, work on it now."""

    id: int
    household_id: int
    owner_id: int
    title: str
    opened_at: datetime
    closed_at: datetime | None
    piece_count: int = 0
    last_changed_at: datetime | None = None
    work: tuple[str, ...] = ()
    listed: bool = True
    chat_count: int = 0

    @property
    def thread(self) -> str:
        return thread_of(self.id)


def thread_of(bench_id: int) -> str:
    """The thread a bench's talk is carried on (`Conversations.for_thread`): `bench:<id>`."""
    return f"bench:{bench_id}"
