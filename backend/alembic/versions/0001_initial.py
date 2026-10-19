"""Initial schema: users, plans, templates, weddings, guests

Revision ID: 0001
Revises:
Create Date: 2026-10-19
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), server_default="super_admin", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(32), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("guest_limit", sa.Integer(), nullable=True),
        sa.Column("features", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_plans"),
        sa.UniqueConstraint("name", name="uq_plans_name"),
    )

    op.create_table(
        "templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("preview_image", sa.String(500), nullable=True),
        sa.Column("template_key", sa.String(40), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_templates"),
        sa.UniqueConstraint("slug", name="uq_templates_slug"),
        sa.UniqueConstraint("template_key", name="uq_templates_template_key"),
    )

    op.create_table(
        "weddings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("slug", sa.String(60), nullable=False),
        sa.Column("couple_names", sa.String(160), nullable=False),
        sa.Column("wedding_date", sa.Date(), nullable=True),
        sa.Column("venue_name", sa.String(160), nullable=True),
        sa.Column("venue_address", sa.String(400), nullable=True),
        sa.Column("map_url", sa.String(500), nullable=True),
        sa.Column("language", sa.String(16), server_default="bilingual", nullable=False),
        sa.Column("content", JSONType, nullable=False),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("plan_price_at_purchase", sa.Numeric(10, 2), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft','published','archived')", name="ck_weddings_status"),
        sa.CheckConstraint("language IN ('km','en','bilingual')", name="ck_weddings_language"),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plans.id"], name="fk_weddings_plan_id_plans", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["templates.id"],
            name="fk_weddings_template_id_templates",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_weddings_created_by_users", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_weddings"),
        sa.UniqueConstraint("slug", name="uq_weddings_slug"),
    )
    op.create_index("ix_weddings_plan_id", "weddings", ["plan_id"])
    op.create_index("ix_weddings_template_id", "weddings", ["template_id"])
    op.create_index("ix_weddings_status", "weddings", ["status"])

    op.create_table(
        "guests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("wedding_id", sa.Uuid(), nullable=False),
        sa.Column("guest_name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["wedding_id"], ["weddings.id"], name="fk_guests_wedding_id_weddings", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guests"),
        sa.UniqueConstraint("token_hash", name="uq_guests_token_hash"),
        sa.UniqueConstraint("wedding_id", "name_key", name="uq_guests_wedding_id_name_key"),
    )
    op.create_index("ix_guests_wedding_id", "guests", ["wedding_id"])


def downgrade() -> None:
    op.drop_index("ix_guests_wedding_id", table_name="guests")
    op.drop_table("guests")
    op.drop_index("ix_weddings_status", table_name="weddings")
    op.drop_index("ix_weddings_template_id", table_name="weddings")
    op.drop_index("ix_weddings_plan_id", table_name="weddings")
    op.drop_table("weddings")
    op.drop_table("templates")
    op.drop_table("plans")
    op.drop_table("users")
