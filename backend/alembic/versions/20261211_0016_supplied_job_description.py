"""Keep a supplied job description with a personal résumé analysis.

When a teammate's application has no saved job description, a member can fetch or
paste one for their own résumé analysis. The text is stored with that member's
analysis (never on the teammate's application) so regenerating reuses it and "I
applied" can copy it onto the member's own record. Row-level security on
application_ai_analyses already limits each row to its requester.

Revision ID: 20261211_0016
Revises: 20261211_0015
Create Date: 2026-12-11
"""

import sqlalchemy as sa

from alembic import op

revision = "20261211_0016"
down_revision = "20261211_0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the nullable supplied-description column."""
    op.add_column(
        "application_ai_analyses",
        sa.Column("job_description", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Drop the supplied-description column."""
    op.drop_column("application_ai_analyses", "job_description")
