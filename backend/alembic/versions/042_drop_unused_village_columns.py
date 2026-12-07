"""Drop unused foncier village columns.

Revision ID: 042_drop_unused_village_columns
Revises: 041_add_foncier_sync_queue
"""
from alembic import op
import sqlalchemy as sa


revision = "042_drop_unused_village_columns"
down_revision = "041_add_foncier_sync_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("foncier_villages", "statut")
    op.drop_column("foncier_villages", "superficie_totale")


def downgrade() -> None:
    op.add_column(
        "foncier_villages",
        sa.Column("superficie_totale", sa.Float(), nullable=True),
    )
    op.add_column(
        "foncier_villages",
        sa.Column("statut", sa.String(), nullable=True),
    )
