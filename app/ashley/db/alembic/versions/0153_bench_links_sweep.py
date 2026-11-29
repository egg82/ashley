"""The idle-bench link sweep (`ashley.channels.link_sweep`): the spend ledger knows the bench_links task, `bench_tidy` records
when the sweep last proposed for a bench, and `bench_findings` may hold a `link` finding (no quote, the link kind in
`link_kind`, unique per piece, other piece and kind)."""

from alembic import op

revision: str = "0153"
down_revision: str | None = "0152"

_TASKS = ("'command', 'chat', 'brainstorm', 'escalated', 'wrap_up', 'memory_write', 'memory_judge', 'look_up', "
          "'bench_tidy', 'errand', 'action_judge', 'bench_job', 'eval_judge'")
_SPEND = "'transcribe', 'speak', 'embed', 'voiceprint', 'image'"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE inference_calls
            DROP CONSTRAINT inference_calls_task_check,
            ADD CONSTRAINT inference_calls_task_check CHECK (task IN ({_TASKS}, 'bench_links', {_SPEND}));

        ALTER TABLE bench_tidy ADD COLUMN links_at timestamptz;

        ALTER TABLE bench_findings
            ADD COLUMN link_kind text,
            DROP CONSTRAINT bench_findings_kind_check,
            DROP CONSTRAINT bench_findings_quote_check,
            DROP CONSTRAINT bench_findings_bench_id_piece_id_quote_key,
            ADD CONSTRAINT bench_findings_kind_check
                CHECK (kind IN ('superseded', 'contradicts', 'debris', 'duplicate', 'link')),
            ADD CONSTRAINT bench_findings_shape_check CHECK (
                CASE WHEN kind = 'link' THEN quote = '' AND by_piece_id IS NOT NULL AND link_kind IS NOT NULL
                     ELSE quote <> '' AND link_kind IS NULL END);

        CREATE UNIQUE INDEX bench_findings_quote ON bench_findings (bench_id, piece_id, quote) WHERE kind <> 'link';
        CREATE UNIQUE INDEX bench_findings_link ON bench_findings (bench_id, piece_id, by_piece_id, link_kind)
            WHERE kind = 'link';""")


def downgrade() -> None:
    op.execute(f"""
        DELETE FROM bench_findings WHERE kind = 'link';
        DROP INDEX bench_findings_quote, bench_findings_link;
        ALTER TABLE bench_findings
            DROP CONSTRAINT bench_findings_shape_check,
            DROP CONSTRAINT bench_findings_kind_check,
            DROP COLUMN link_kind,
            ADD CONSTRAINT bench_findings_kind_check CHECK (kind IN ('superseded', 'contradicts', 'debris', 'duplicate')),
            ADD CONSTRAINT bench_findings_quote_check CHECK (quote <> ''),
            ADD CONSTRAINT bench_findings_bench_id_piece_id_quote_key UNIQUE (bench_id, piece_id, quote);
        ALTER TABLE bench_tidy DROP COLUMN links_at;
        DELETE FROM inference_calls WHERE task = 'bench_links';
        ALTER TABLE inference_calls
            DROP CONSTRAINT inference_calls_task_check,
            ADD CONSTRAINT inference_calls_task_check CHECK (task IN ({_TASKS}, {_SPEND}));""")
