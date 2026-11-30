"""Add personal invitation RSVP fields.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("guests") as batch:
        batch.add_column(sa.Column("max_attendees", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("rsvp_status", sa.String(16), nullable=False, server_default="pending"))
        batch.add_column(sa.Column("attendee_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("rsvp_message", sa.String(1000), nullable=True))
        batch.add_column(sa.Column("rsvp_updated_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_check_constraint("positive_max_attendees", "max_attendees >= 1")
        batch.create_check_constraint("valid_rsvp", "(rsvp_status = 'attending' AND attendee_count >= 1 AND attendee_count <= max_attendees) OR (rsvp_status IN ('pending', 'declined') AND attendee_count = 0)")


def downgrade() -> None:
    with op.batch_alter_table("guests") as batch:
        batch.drop_constraint("valid_rsvp", type_="check")
        batch.drop_constraint("positive_max_attendees", type_="check")
        for name in ("rsvp_updated_at", "rsvp_message", "attendee_count", "rsvp_status", "max_attendees"):
            batch.drop_column(name)
