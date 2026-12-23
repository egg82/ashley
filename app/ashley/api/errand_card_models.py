"""The wire models of `GET /api/work/errands/{kind}/{id}`, the errand card."""

from typing import Literal

from pydantic import AwareDatetime, BaseModel

from ..conversations.model import Channel as ConversationChannel
from .receipt_models import BroughtUp
from .work_models import ActionUndone


class ErrandStep(BaseModel):
    """One change a check made, from `outside_actions` (what `GET /api/outside-actions` lists as `id`): `summary` is
    code's own line for it, `at` when. `can_undo` is whether Undo is offered (`POST /api/work/actions/{id}/undo`): it has an
    inverse and it was not taken. `undone` is that it was taken and how it stands."""

    id: int
    summary: str
    at: AwareDatetime
    can_undo: bool
    undone: ActionUndone | None = None


class ErrandCheck(BaseModel):
    """One check of an open-ended errand: `id` its wake, `at` when it was due. `notes` is what she noted for the next
    check at the end of this one (stored on the next check's row), null on the latest check and when she noted none.
    `finding` is what it found, in her words, on the last check of an errand held for her next reply, null on any other.
    `judged_quiet` is that she judged it not worth saying; `told` that its words reached the person. `errand_steps` are the
    changes it made, oldest first, and `brought_up` what her answer to it cited (drawn as cards, as beside any of her lines)."""

    id: int
    at: AwareDatetime
    notes: str | None = None
    judged_quiet: bool = False
    finding: str | None = None
    told: bool = False
    errand_steps: list[ErrandStep]
    brought_up: list[BroughtUp]


class ErrandForYou(BaseModel):
    """A proposal made in one of the errand's check turns that waits for the person's yes: `id` is the one
    `POST /api/chat/agree` takes, `summary` code's line for what agreeing would do, `conversation_id` where to answer it
    when `can_tap` is false. `yes_label` and `no_label` are her names for the two taps, null for the usual words and
    wherever `can_tap` is false."""

    id: int
    summary: str
    conversation_id: int
    can_tap: bool
    yes_label: str | None = None
    no_label: str | None = None


class ErrandAssumed(BaseModel):
    """A vague part of the ask she read one way when she set the errand: `said`, the person's words for it, and `taken_as`,
    how she took them. Shown as written; nothing decides anything from either."""

    said: str
    taken_as: str


class ErrandQuestion(BaseModel):
    """A question her answer to one of the errand's checks asked the person, offering answers: `text` her line as she
    wrote it, `answer_choices` the answers it offered, in her order. A tap sends one as the person's own message on their web
    thread, since nobody types on the thread a check runs on."""

    text: str
    answer_choices: list[str]


class ErrandToldIn(BaseModel):
    """The conversation a result was told in. `channel` is what it started on and `place` where, when the channel is a
    shared device; each null when not recorded. `chat_id` is the asker's chat it is in, the page that opens it, null
    when there is none they may open."""

    channel: ConversationChannel | None
    place: str | None
    chat_id: int | None


class ErrandCard(BaseModel):
    """One errand as its person sees it. `kind` is `errand` (asked once, `id` the errand's own id) or `open_errand` (carried
    out over checks, `id` its `WorkItem.errand_id`). `asked_words` is the person's own words that asked for it, null when that turn
    was not kept for it or they may not hear it. `understood` is her own wording of the ask as its newest check holds
    it, null for a one-shot errand; `until_local` is when an open-ended one ends as the household's wall clock (`YYYY-MM-DDTHH:MM`), null for any
    other. `errand_checks` are oldest first and empty for a one-shot errand; `earlier_pruned` is that its first check has been
    pruned, so the checks listed are not all it made. `for_you` are its pending proposals, newest first. `told_at` is
    when a one-shot errand's result was told, null while it has not been and for an open-ended one (see `errand_checks[].told`).
    `told_in` is where, null whenever `told_at` is and when the place was not kept.
    `state` is where a one-shot errand stands (`due`, `running`, `done` or `given_up`), null for an open-ended one.
    `errand_steps` are the changes a one-shot errand's run made, oldest first, empty for an open-ended one, whose steps
    are on its checks. `assumed` is what she took each vague part of an open-ended errand's ask to mean as its newest
    check holds it (a change replaces it), in the order she gave them, empty for a one-shot errand and one that assumed
    nothing; it is unconfirmed until `assumed_confirmed_at`, when the person confirmed it (`POST /api/work/errands/open_errand/{id}/confirm`), null until
    then. `question` is what a check's answer asked the person with choices, while that answer is still the newest
    turn of any conversation of theirs; null once anything is said after it, and for a one-shot errand."""

    kind: Literal["errand", "open_errand"]
    id: int
    asked_words: str | None = None
    understood: str | None = None
    until_local: str | None = None
    state: Literal["due", "running", "done", "given_up"] | None = None
    errand_checks: list[ErrandCheck]
    earlier_pruned: bool
    for_you: list[ErrandForYou]
    told_at: AwareDatetime | None = None
    told_in: ErrandToldIn | None = None
    errand_steps: list[ErrandStep] = []
    assumed: list[ErrandAssumed] = []
    assumed_confirmed_at: AwareDatetime | None = None
    question: ErrandQuestion | None = None
