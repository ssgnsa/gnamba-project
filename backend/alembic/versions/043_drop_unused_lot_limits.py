"""Drop unused textual limits from foncier lots.

Revision ID: 043_drop_unused_lot_limits
Revises: 042_drop_unused_village_columns
"""
from alembic import op
import sqlalchemy as sa


revision = "043_drop_unused_lot_limits"
down_revision = "042_drop_unused_village_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("foncier_lots", "limites_nord")
    op.drop_column("foncier_lots", "limites_sud")
    op.drop_column("foncier_lots", "limites_est")
    op.drop_column("foncier_lots", "limites_ouest")


def downgrade() -> None:
    op.add_column("foncier_lots", sa.Column("limites_ouest", sa.Text(), nullable=True))
    op.add_column("foncier_lots", sa.Column("limites_est", sa.Text(), nullable=True))
    op.add_column("foncier_lots", sa.Column("limites_sud", sa.Text(), nullable=True))
    op.add_column("foncier_lots", sa.Column("limites_nord", sa.Text(), nullable=True))
