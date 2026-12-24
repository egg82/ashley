"""Every place the database refers to a person, with what erasing that person does to it, as data (`decisions.md`,
"Every reference to a person says what erasing them does to it"). The `people` row itself is never erased, so an id that
is kept still names someone. `app/tests/test_person_references.py` holds it to the migrated schema."""

from dataclasses import dataclass
from typing import Literal

Held = Literal["key", "bigint", "thread", "json"]
"""How the column holds the id: `key` a foreign key to `people`; `bigint` a bare person id; `thread` inside a thread
name (`person:<id>:web`, `push:<id>`, `device:speaker:<id>:<entity>`); `json` inside a JSON document, in a `jsonb` or a
`text` column."""

Outcome = Literal["delete", "clear", "keep", "by_audience"]
"""`delete`: the row is erased. `clear`: the row stays and the reference is emptied. `keep`: the row stays because the
household shares it, and still names the person's row. `by_audience`: it depends on who could see the row, by `rule`."""

Rule = Literal["turn_heard", "fact_owner", "fact_about", "bench_owner", "wake_maker", "action_seen"]
"""What decides a `by_audience` reference:

- `turn_heard`: a turn heard `private` is deleted; one anyone else could hear stays.
- `fact_owner`: a `private` fact they own is deleted, and a `discreet` one about nobody else; any other stays and still
  names them, unless the person it is about is erased already.
- `fact_about`: a fact about them stays when another person who is not erased owns it, and is deleted otherwise.
- `bench_owner`: what is on a bench they own is deleted with it; on the household's bench, which has no owner, it
  stays.
- `wake_maker`: a wake for them goes unless another person set it, who still sees it listed.
- `action_seen`: a `private` record of what she did for them is deleted; a `shared` one is on the household's board, so it
  stays."""


@dataclass(frozen=True)
class Reference:
    """`table`.`column` refers to a person. `rule` is set exactly when `outcome` is `by_audience`."""

    table: str
    column: str
    held: Held
    outcome: Outcome
    rule: Rule | None = None


REFERENCES: tuple[Reference, ...] = (
    Reference("accounts", "person_id", "key", "delete"),
    Reference("link_pending", "person_id", "key", "delete"),
    Reference("connect_pending", "person_id", "key", "delete"),
    Reference("person_requests", "person_id", "key", "delete"),
    Reference("push_subscriptions", "person_id", "key", "delete"),
    Reference("live_screens", "person_id", "key", "delete"),
    Reference("voiceprints", "person_id", "key", "delete"),
    Reference("voice_enrolments", "person_id", "key", "delete"),
    Reference("voice_focus", "person_id", "key", "delete"),
    Reference("connections", "person_id", "key", "delete"),
    Reference("trust_settings", "person_id", "key", "delete"),
    Reference("trust_revisions", "person_id", "key", "delete"),
    Reference("trust_settings_log", "person_id", "key", "delete"),
    Reference("chats", "owner_id", "key", "delete"),
    Reference("conversation_participants", "person_id", "key", "delete"),
    Reference("benches", "owner_id", "key", "delete"),
    Reference("bench_jobs", "person_id", "key", "delete"),
    Reference("errands", "asker_id", "key", "delete"),
    Reference("watches", "person_id", "key", "delete"),
    Reference("wakes", "person_id", "key", "by_audience", "wake_maker"),
    Reference("remarks", "person_id", "key", "delete"),
    Reference("wakes", "made_by", "key", "keep"),
    Reference("skill_versions", "person_id", "key", "keep"),
    Reference("connections", "added_by", "key", "keep"),
    Reference("household_routes", "person_id", "key", "keep"),
    Reference("household_voices", "person_id", "key", "keep"),
    Reference("provider_budgets", "person_id", "key", "keep"),
    Reference("model_catalogue_overrides", "person_id", "key", "keep"),
    Reference("model_catalogue_provider_overrides", "person_id", "key", "keep"),
    Reference("people", "removed_by", "key", "keep"),
    Reference("turns", "speaker_id", "key", "by_audience", "turn_heard"),
    Reference("turns", "owner_id", "key", "by_audience", "turn_heard"),
    Reference("facts", "owner_id", "key", "by_audience", "fact_owner"),
    Reference("facts", "about_id", "key", "by_audience", "fact_about"),
    Reference("bench_commands", "person_id", "key", "by_audience", "bench_owner"),
    Reference("automation_shadows", "person_id", "bigint", "by_audience", "bench_owner"),
    Reference("proposals", "made_by", "bigint", "delete"),
    Reference("outside_actions", "person_id", "bigint", "by_audience", "action_seen"),
    Reference("kept_quiet", "person_id", "bigint", "delete"),
    Reference("outside_actions", "undone_by", "bigint", "keep"),
    Reference("connection_settings", "updated_by", "bigint", "keep"),
    Reference("connection_settings_log", "changed_by", "bigint", "keep"),
    Reference("household_lexicon", "updated_by", "bigint", "keep"),
    Reference("trust_settings_log", "changed_by", "bigint", "keep"),
    Reference("conversation_threads", "thread", "thread", "delete"),
    Reference("outbox", "thread", "thread", "delete"),
    Reference("conversations", "thread", "thread", "keep"),  # facts cite the conversation, so its row is never erased
    Reference("turn_work", "checkpoint", "json", "delete"),
    Reference("proposals", "payload", "json", "keep"),  # their own go by `made_by`; one naming them is its maker's
    Reference("turns", "shown", "json", "by_audience", "turn_heard"),
)

NOT_PEOPLE: dict[tuple[str, str], str] = {
    ("facts", "superseded_by"): "the id of the fact that replaced this one",
}
"""The `bigint` columns named like a person's that hold something else, each with what it holds."""
