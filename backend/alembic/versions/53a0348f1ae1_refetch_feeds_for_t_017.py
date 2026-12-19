"""refetch feeds for T-017

Data only. Clearing the cached ETag/Last-Modified makes each feed's next refresh a full fetch,
so feeds stored before T-017 get Blogger detection and their stubs reprocessed, not a 304.

Revision ID: 53a0348f1ae1
Revises: 9ff9e03b132e
Create Date: 2026-12-18 20:41:59.004692

"""

from collections.abc import Sequence

from alembic import op

revision: str = "53a0348f1ae1"
down_revision: str | Sequence[str] | None = "9ff9e03b132e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE feed SET etag = NULL, last_modified = NULL")


def downgrade() -> None:
    pass  # nothing to restore: the headers are re-cached on the next refresh
