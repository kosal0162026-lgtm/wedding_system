"""Add local wedding media manifest.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("wedding_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("media_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["wedding_id"], ["weddings.id"], ondelete="CASCADE", name="fk_media_assets_wedding_id_weddings"),
        sa.PrimaryKeyConstraint("id", name="pk_media_assets"),
        sa.UniqueConstraint("wedding_id", "storage_key", name="uq_media_assets_wedding_storage_key"),
    )
    op.create_index("ix_media_assets_wedding_id", "media_assets", ["wedding_id"])
    op.create_index("ix_media_assets_role", "media_assets", ["role"])


def downgrade() -> None:
    op.drop_index("ix_media_assets_role", table_name="media_assets")
    op.drop_index("ix_media_assets_wedding_id", table_name="media_assets")
    op.drop_table("media_assets")
