"""A screen's feed may be a still picture in place of live video (`live_screens.feed_picture`, the camera's id, with
`feed_recording` when it is one its detector captured). Its own column, `feed_camera` left null, so a pod from before
reads such a row as showing nothing rather than opening the camera live."""

from alembic import op

revision: str = "0183"
down_revision: str | None = "0182"


def upgrade() -> None:
    op.execute("ALTER TABLE live_screens ADD COLUMN feed_picture text, ADD COLUMN feed_recording text")


def downgrade() -> None:
    op.execute("ALTER TABLE live_screens DROP COLUMN feed_picture, DROP COLUMN feed_recording")
