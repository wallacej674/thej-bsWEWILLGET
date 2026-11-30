"""Merge authentication and workspace administration heads

Revision ID: a40908e3b1e6
Revises: 20260620_0003, 20260620_0005
Create Date: 2026-06-20 16:45:22.030523

"""

# revision identifiers, used by Alembic.
revision = "a40908e3b1e6"
down_revision = ("20260620_0003", "20260620_0005")
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Join revision histories; no schema statements are required."""
    pass


def downgrade() -> None:
    """Reverse the merge marker; no schema statements are required."""
    pass
