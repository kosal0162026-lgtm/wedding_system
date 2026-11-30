"""Add shared couple accounts and revocable sessions."""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
    with op.batch_alter_table("weddings") as batch:
        batch.add_column(sa.Column("couple_user_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_weddings_couple_user_id_users", "users", ["couple_user_id"], ["id"], ondelete="SET NULL")
        batch.create_unique_constraint("uq_weddings_couple_user_id", ["couple_user_id"])


def downgrade() -> None:
    with op.batch_alter_table("weddings") as batch:
        batch.drop_constraint("uq_weddings_couple_user_id", type_="unique")
        batch.drop_constraint("fk_weddings_couple_user_id_users", type_="foreignkey")
        batch.drop_column("couple_user_id")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("session_version")
        batch.drop_column("is_active")
