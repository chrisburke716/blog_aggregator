"""reclean content html for footnote ids

Data only. Stored content_html lost its ids to nh3's defaults; re-clean every body from
content_raw_html with the current cleaner so footnote links get their targets back.

Revision ID: ade97528fe2a
Revises: 590e9ed3076d
Create Date: 2026-12-28 12:43:18.618947

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from blog_aggregator.ingestion.content import clean_html

revision: str = "ade97528fe2a"
down_revision: str | Sequence[str] | None = "590e9ed3076d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, content_raw_html FROM document WHERE content_raw_html IS NOT NULL")
    ).all()
    if rows:
        conn.execute(
            sa.text("UPDATE document SET content_html = :html WHERE id = :id"),
            [{"id": id_, "html": clean_html(raw)} for id_, raw in rows],
        )


def downgrade() -> None:
    pass  # the ids are harmless; nothing to restore
