"""Enable guest-name placement for the Blue Invitation template.

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-20
"""
from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("UPDATE templates SET guest_name_supported = :supported WHERE template_key = :key")
        .bindparams(supported=True, key="blue_invitation")
    )


def downgrade() -> None:
    op.execute(
        sa.text("UPDATE templates SET guest_name_supported = :supported WHERE template_key = :key")
        .bindparams(supported=False, key="blue_invitation")
    )
