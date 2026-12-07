"""Rename the lot catalog price column.

Revision ID: 044_rename_lot_prix_catalogue
Revises: 043_drop_unused_lot_limits
"""
from alembic import op
import sqlalchemy as sa


revision = "044_rename_lot_prix_catalogue"
down_revision = "043_drop_unused_lot_limits"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "foncier_lots",
        "prix",
        new_column_name="prix_catalogue",
        existing_type=sa.Numeric(12, 2),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "foncier_lots",
        "prix_catalogue",
        new_column_name="prix",
        existing_type=sa.Numeric(12, 2),
        existing_nullable=True,
    )
