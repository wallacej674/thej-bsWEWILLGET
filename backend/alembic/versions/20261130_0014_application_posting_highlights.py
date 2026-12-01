"""Saved posting highlights on job applications.

Revision ID: 20261130_0014
Revises: 20261114_merge_security
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261130_0014"
down_revision = "20261114_merge_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply this revision: saved posting highlights on job applications."""
    # Skills, qualifications, and responsibilities reviewed from autofill. Nullable:
    # existing and hand-entered applications have none and show their description.
    op.add_column(
        "job_applications",
        sa.Column(
            "posting_highlights",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Revert this revision: saved posting highlights on job applications."""
    op.drop_column("job_applications", "posting_highlights")
