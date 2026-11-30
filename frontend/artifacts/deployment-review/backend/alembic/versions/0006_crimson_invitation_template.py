"""Add Crimson Palette invitation template.

Revision ID: 0006
Revises: 0005
"""
import uuid

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            INSERT INTO templates
                (id, name, slug, template_key, guest_name_supported, is_active, created_at, updated_at)
            SELECT :id, :name, :slug, :key, TRUE, TRUE, NOW(), NOW()
            WHERE NOT EXISTS (SELECT 1 FROM templates WHERE template_key = :key)
            """
        ).bindparams(
            id=uuid.uuid4(), name="Crimson Palette invitation",
            slug="crimson-invitation", key="crimson_invitation",
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM templates WHERE template_key = :key")
        .bindparams(key="crimson_invitation")
    )
