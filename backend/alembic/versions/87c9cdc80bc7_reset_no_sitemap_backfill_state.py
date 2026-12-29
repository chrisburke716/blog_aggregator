"""reset no_sitemap backfill state

Data only. Feeds marked `no_sitemap` start over so the backfill tries their archive page, and
non-article links whose URL is now a stored document (not their own) point at it.

Revision ID: 87c9cdc80bc7
Revises: ade97528fe2a
Create Date: 2026-12-29 11:00:38.534652

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "87c9cdc80bc7"
down_revision: str | Sequence[str] | None = "ade97528fe2a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE feed SET backfill_state = '{}'"
            " WHERE json_extract(backfill_state, '$.no_sitemap') = 1"
        )
    )
    # Link URLs are normalized without a trailing slash; stored URLs may keep one.
    match = (
        "SELECT min(d.id) FROM document d WHERE d.url IN (l.url, l.url || '/')"
        " AND d.id != l.from_document_id"
    )
    op.execute(
        sa.text(
            f"UPDATE document_link AS l SET status = 'article', target_document_id = ({match})"
            f" WHERE l.status != 'article' AND ({match}) IS NOT NULL"
        )
    )


def downgrade() -> None:
    pass  # both changes are right under either version
