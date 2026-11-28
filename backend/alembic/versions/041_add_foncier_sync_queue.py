"""add foncier sync queue

Revision ID: 041_add_foncier_sync_queue
Revises: 040_villages_partial_unique
"""
from alembic import op
import sqlalchemy as sa

revision = "041_add_foncier_sync_queue"
down_revision = "040_villages_partial_unique"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "foncier_sync_queue",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("op", sa.String(length=20), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("client_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("resolution", sa.String(length=20), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "op IN ('create', 'update', 'delete')", name="ck_sync_queue_op"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'conflicted', 'resolved')",
            name="ck_sync_queue_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_sync_queue_status", "foncier_sync_queue", ["status"])
    op.create_index(
        "idx_sync_queue_entity", "foncier_sync_queue", ["entity_type", "entity_id"]
    )


def downgrade() -> None:
    op.drop_index("idx_sync_queue_entity", table_name="foncier_sync_queue")
    op.drop_index("idx_sync_queue_status", table_name="foncier_sync_queue")
    op.drop_table("foncier_sync_queue")
