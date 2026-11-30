"""Add Pink Invitation template.

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-21
"""
import uuid
from alembic import op
import sqlalchemy as sa


revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Insert Pink Invitation if not exists
    template_table = sa.table(
        "templates",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("slug", sa.String()),
        sa.column("template_key", sa.String()),
        sa.column("guest_name_supported", sa.Boolean()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    now = sa.func.now()
    op.execute(
        sa.text(
            """
            INSERT INTO templates (id, name, slug, template_key, guest_name_supported, is_active, created_at, updated_at)
            SELECT :id, :name, :slug, :template_key, :guest_name_supported, :is_active, NOW(), NOW()
            WHERE NOT EXISTS (
                SELECT 1 FROM templates WHERE template_key = :template_key
            )
            """
        ).bindparams(
            id=uuid.uuid4(),
            name="Pink invitation",
            slug="pink-invitation",
            template_key="pink_invitation",
            guest_name_supported=True,
            is_active=True,
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM templates WHERE template_key = :template_key")
        .bindparams(template_key="pink_invitation")
    )
