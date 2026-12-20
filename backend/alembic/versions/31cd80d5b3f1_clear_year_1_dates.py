"""clear year 1 dates

Data only. Hugo sends year 1 for undated pages; the parser now reads it as NULL, but refresh
only rewrites a row when source_updated_at changes, so stored year-1 dates never self-correct.

Revision ID: 31cd80d5b3f1
Revises: 53a0348f1ae1
Create Date: 2026-12-19 22:01:33.741101

"""

from collections.abc import Sequence

from alembic import op

revision: str = "31cd80d5b3f1"
down_revision: str | Sequence[str] | None = "53a0348f1ae1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Same pre-1900 floor as the parser. SQLite stores UTCDateTime as zero-padded text
    # ('0001-01-01 00:00:00.000000'), so a string compare is a date compare.
    for column in ("published_at", "source_updated_at"):
        op.execute(f"UPDATE document SET {column} = NULL WHERE {column} < '1900-01-01'")


def downgrade() -> None:
    pass  # nothing to restore: the placeholder carried no date
