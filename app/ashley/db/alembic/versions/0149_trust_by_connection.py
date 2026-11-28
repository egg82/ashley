"""What she may just do is kept per connection: `trust_revisions`, `trust_settings` and `trust_settings_log` gain a
`connection_id`, and a row is a person's own (`person_id`, a call with no connection behind it) or a connection's, never
both. A person's `act` or `offer` on a kind that goes through a connection is copied to each connection of the kinds
below that they hold; a household-held connection takes the stricter side of the household's people (`offer` unless the
kind is `offer` unset and every person set `act`), and the person's row is deleted. A kind left with no connection to
hold it loses its row, which was only ever what differs from unset. Downgrading keeps person rows and drops the rest."""

from alembic import op

revision: str = "0149"
down_revision: str | None = "0148"

KEPT_ON = {"house_setup": ("home_assistant",), "lists": ("home_assistant",), "messages": ("google", "proton"),
           "printing": ("bambuddy",)}
UNSET_OFFER = ("messages",)


def _copy(kind: str, connection_kinds: tuple[str, ...]) -> None:
    held = ", ".join(f"'{k}'" for k in connection_kinds)
    op.execute(f"""
        INSERT INTO trust_settings (household_id, connection_id, kind, value)
        SELECT c.household_id, c.id, s.kind, s.value FROM trust_settings s
        JOIN connections c ON c.person_id = s.person_id AND c.household_id = s.household_id
        WHERE s.kind = '{kind}' AND c.kind IN ({held})""")
    people = "SELECT count(*) FROM people p WHERE p.household_id = c.household_id"
    said = (f"SELECT count(*) FROM trust_settings s WHERE s.household_id = c.household_id AND s.kind = '{kind}' "
            "AND s.person_id IS NOT NULL AND s.value = ")
    stricter = (f"({people}) > 0 AND ({said}'act') = ({people})" if kind in UNSET_OFFER else f"({said}'offer') > 0")
    op.execute(f"""
        INSERT INTO trust_settings (household_id, connection_id, kind, value)
        SELECT c.household_id, c.id, '{kind}', '{"act" if kind in UNSET_OFFER else "offer"}' FROM connections c
        WHERE c.person_id IS NULL AND c.kind IN ({held}) AND {stricter}""")


def upgrade() -> None:
    op.execute("""
        ALTER TABLE trust_settings DROP CONSTRAINT trust_settings_person_id_fkey,
            DROP CONSTRAINT trust_settings_pkey, ALTER COLUMN person_id DROP NOT NULL,
            ADD COLUMN connection_id bigint REFERENCES connections (id) ON DELETE CASCADE;
        ALTER TABLE trust_revisions DROP CONSTRAINT trust_revisions_pkey, ALTER COLUMN person_id DROP NOT NULL,
            ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            ADD COLUMN connection_id bigint REFERENCES connections (id) ON DELETE CASCADE;
        ALTER TABLE trust_settings_log ALTER COLUMN person_id DROP NOT NULL,
            ADD COLUMN connection_id bigint REFERENCES connections (id) ON DELETE CASCADE,
            ADD COLUMN changed_by bigint""")
    for kind, connection_kinds in KEPT_ON.items():
        _copy(kind, connection_kinds)
    kinds = ", ".join(f"'{k}'" for k in KEPT_ON)
    op.execute(f"""
        INSERT INTO trust_revisions (household_id, connection_id, version, updated_at)
        SELECT DISTINCT household_id, connection_id, 1, now() FROM trust_settings WHERE connection_id IS NOT NULL;
        DELETE FROM trust_settings WHERE person_id IS NOT NULL AND kind IN ({kinds});
        ALTER TABLE trust_settings ADD CONSTRAINT trust_settings_one_owner CHECK ((person_id IS NULL) <> (connection_id IS NULL)),
            ADD FOREIGN KEY (person_id, household_id) REFERENCES people (id, household_id) ON DELETE CASCADE;
        ALTER TABLE trust_revisions ADD CONSTRAINT trust_revisions_one_owner CHECK ((person_id IS NULL) <> (connection_id IS NULL));
        CREATE UNIQUE INDEX trust_settings_person_kind ON trust_settings (person_id, kind) WHERE person_id IS NOT NULL;
        CREATE UNIQUE INDEX trust_settings_connection_kind ON trust_settings (connection_id, kind) WHERE connection_id IS NOT NULL;
        CREATE UNIQUE INDEX trust_revisions_person ON trust_revisions (person_id) WHERE person_id IS NOT NULL;
        CREATE UNIQUE INDEX trust_revisions_connection ON trust_revisions (connection_id) WHERE connection_id IS NOT NULL""")


def downgrade() -> None:
    op.execute("""
        DELETE FROM trust_settings WHERE connection_id IS NOT NULL;
        DELETE FROM trust_revisions WHERE connection_id IS NOT NULL;
        DELETE FROM trust_settings_log WHERE person_id IS NULL;
        DROP INDEX trust_revisions_connection, trust_revisions_person, trust_settings_connection_kind, trust_settings_person_kind;
        ALTER TABLE trust_settings_log DROP COLUMN changed_by, DROP COLUMN connection_id, ALTER COLUMN person_id SET NOT NULL;
        ALTER TABLE trust_revisions DROP CONSTRAINT trust_revisions_one_owner, DROP COLUMN connection_id, DROP COLUMN id,
            ALTER COLUMN person_id SET NOT NULL, ADD PRIMARY KEY (person_id);
        ALTER TABLE trust_settings DROP CONSTRAINT trust_settings_one_owner, DROP COLUMN connection_id,
            DROP CONSTRAINT trust_settings_person_id_household_id_fkey, ALTER COLUMN person_id SET NOT NULL,
            ADD PRIMARY KEY (person_id, kind),
            ADD FOREIGN KEY (person_id) REFERENCES trust_revisions (person_id) ON DELETE CASCADE""")
