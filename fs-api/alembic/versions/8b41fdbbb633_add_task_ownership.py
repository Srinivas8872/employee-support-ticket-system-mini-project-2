"""add task ownership

Revision ID: 8b41fdbbb633
Revises: de2b6bc2f981
Create Date: 2026-11-27 11:15:03.688151

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b41fdbbb633'
down_revision: Union[str, Sequence[str], None] = 'de2b6bc2f981'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Add task ownership using SQLite-compatible batch operations."""
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("owner_id", sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_tasks_owner_id_users",
            "users",
            ["owner_id"],
            ["id"],
        )
        batch_op.create_index(
            "ix_tasks_owner_id",
            ["owner_id"],
            unique=False,
        )


def downgrade() -> None:
    """Remove task ownership."""
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index("ix_tasks_owner_id")
        batch_op.drop_constraint(
            "fk_tasks_owner_id_users",
            type_="foreignkey",
        )
        batch_op.drop_column("owner_id")
