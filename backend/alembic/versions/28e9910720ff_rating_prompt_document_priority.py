"""rating, prompt, document priority

Revision ID: 28e9910720ff
Revises: 31cd80d5b3f1
Create Date: 2026-12-20 08:46:44.927150

"""

from collections.abc import Sequence

import sqlalchemy as sa

import blog_aggregator.models.base  # custom column types (UTCDateTime) render with this prefix
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "28e9910720ff"
down_revision: str | Sequence[str] | None = "31cd80d5b3f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "prompt",
        sa.Column("hash", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("template", sa.String(), nullable=False),
        sa.Column("created_at", blog_aggregator.models.base.UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("hash", name=op.f("pk_prompt")),
    )
    op.create_table(
        "rating",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("dimension", sa.String(), nullable=False),
        sa.Column("score", sa.Double(), nullable=False),
        sa.Column("scale", sa.String(), nullable=False),
        sa.Column("rationale", sa.String(), nullable=True),
        sa.Column(
            "rater",
            sa.Enum("llm", "user", name="rater", native_enum=False, length=None),
            nullable=False,
        ),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("prompt_hash", sa.String(), nullable=True),
        sa.Column("created_at", blog_aggregator.models.base.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_rating_document_id_document"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prompt_hash"], ["prompt.hash"], name=op.f("fk_rating_prompt_hash_prompt")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rating")),
    )
    with op.batch_alter_table("rating", schema=None) as batch_op:
        batch_op.create_index(
            "ix_rating_document_dimension", ["document_id", "dimension", "id"], unique=False
        )

    with op.batch_alter_table("document", schema=None) as batch_op:
        batch_op.add_column(sa.Column("priority", sa.Double(), nullable=True))
        batch_op.create_index(batch_op.f("ix_document_priority"), ["priority"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("document", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_document_priority"))
        batch_op.drop_column("priority")

    with op.batch_alter_table("rating", schema=None) as batch_op:
        batch_op.drop_index("ix_rating_document_dimension")

    op.drop_table("rating")
    op.drop_table("prompt")
