"""reset no_sitemap backfill state

Data only. Feeds marked `no_sitemap` start over so the backfill tries their archive page.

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


def downgrade() -> None:
    pass  # an unlisted state relists on the next tick under either version
