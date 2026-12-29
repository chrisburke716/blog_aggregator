"""rederive content of noscript documents

Data only. nh3 kept <noscript> content as escaped text, so hamel.dev's Google Tag Manager <iframe>
showed as literal markup in excerpts, text and bodies. Re-derive those fields from content_raw_html
with the current cleaner, which drops <noscript>.

Revision ID: f87666f492bc
Revises: ade97528fe2a
Create Date: 2026-12-29

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from blog_aggregator.ingestion.content import from_html
from blog_aggregator.models import ContentStatus

revision: str = "f87666f492bc"
down_revision: str | Sequence[str] | None = "ade97528fe2a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, content_raw_html, content_status FROM document"
            " WHERE content_raw_html LIKE '%<noscript%'"
        )
    ).all()
    updates = []
    for id_, raw, status in rows:
        # Excerpts of these rows came from the same description HTML as the body (hamel.dev).
        content = from_html(raw, ContentStatus(status))
        updates.append(
            {
                "id": id_,
                "excerpt": content.excerpt,
                "html": content.html,
                "text": content.text,
                "words": content.word_count,
            }
        )
    if updates:
        conn.execute(
            sa.text(
                "UPDATE document SET excerpt = :excerpt, content_html = :html,"
                " content_text = :text, word_count = :words WHERE id = :id"
            ),
            updates,
        )


def downgrade() -> None:
    pass  # the old fields were the bug; nothing to restore
