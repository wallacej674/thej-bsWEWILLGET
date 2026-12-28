"""Job Discovery: the application deadline a posting states.

``application_deadline`` is the last day to apply, from the board's own field or the
description, and ``deadline_may_change`` records that the posting says so. Both start
empty; the next sync re-reads every board (the classifier version changed) and fills them.

Revision ID: 20261222_0019
Revises: 20261216_0018
Create Date: 2026-12-22
"""

import sqlalchemy as sa

from alembic import op

revision = "20261222_0019"
down_revision = "20261216_0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply this revision: add the stated deadline to job postings."""
    op.add_column(
        "job_postings", sa.Column("application_deadline", sa.Date(), nullable=True)
    )
    op.add_column(
        "job_postings",
        sa.Column(
            "deadline_may_change",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Reverse this revision; stored deadlines are removed."""
    op.drop_column("job_postings", "deadline_may_change")
    op.drop_column("job_postings", "application_deadline")
