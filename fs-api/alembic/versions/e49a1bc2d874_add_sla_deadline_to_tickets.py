"""add sla deadline to tickets

Revision ID: e49a1bc2d874
Revises: 8b41fdbbb633
Create Date: 2026-11-27 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e49a1bc2d874'
down_revision: Union[str, Sequence[str], None] = '8b41fdbbb633'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add sla_deadline column to tickets table with index and backfill historical rows."""
    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("sla_deadline", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_index(
            "ix_tickets_sla_deadline",
            ["sla_deadline"],
            unique=False,
        )

    # Backfill historical tickets based on creation timestamp and priority
    # High: +4 hours, Medium: +24 hours, Low: +72 hours
    op.execute("""
        UPDATE tickets
        SET sla_deadline = CASE
            WHEN priority = 'high' THEN datetime(created_at, '+4 hours')
            WHEN priority = 'medium' THEN datetime(created_at, '+24 hours')
            WHEN priority = 'low' THEN datetime(created_at, '+72 hours')
            ELSE datetime(created_at, '+72 hours')
        END
        WHERE sla_deadline IS NULL
    """)


def downgrade() -> None:
    """Remove sla_deadline column and its index."""
    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.drop_index("ix_tickets_sla_deadline")
        batch_op.drop_column("sla_deadline")
