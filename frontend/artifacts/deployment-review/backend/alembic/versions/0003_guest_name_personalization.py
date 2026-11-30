"""Add guest-name personalization settings and template capabilities.

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-20
"""
from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "templates",
        sa.Column("guest_name_supported", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "weddings",
        sa.Column("guest_name_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.execute(
        sa.text("UPDATE templates SET guest_name_supported = :supported WHERE template_key = :key")
        .bindparams(supported=True, key="floral")
    )


def downgrade() -> None:
    op.drop_column("weddings", "guest_name_enabled")
    op.drop_column("templates", "guest_name_supported")
