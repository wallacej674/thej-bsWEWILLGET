"""Job Discovery AI: what each posting asks for, and each member's résumé match.

``job_posting_insights`` keeps one AI reading of a posting (skills, qualifications,
responsibilities and any stated salary), shared by every member because the posting is
public. Members read it; only a transaction that set ``app.posting_insights`` (the
summarizing service) writes it. ``posting_ai_analyses`` keeps each member's private
résumé match for a posting, readable and writable by that member only.

Revision ID: 20261216_0018
Revises: 20261216_0017
Create Date: 2026-12-16
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261216_0018"
down_revision = "20261216_0017"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
INSIGHTS = "current_setting('app.posting_insights', true) = 'true'"
SYNC = "current_setting('app.job_sync', true) = 'true'"


def upgrade() -> None:
    """Apply this revision: posting insights, posting analyses, and their row security."""
    op.create_table(
        "job_posting_insights",
        sa.Column("posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        # The description this reading came from; a changed description is read again.
        sa.Column("description_sha256", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        # Null when the posting named nothing to highlight.
        sa.Column("highlights", postgresql.JSONB(), nullable=True),
        sa.Column("salary_min", sa.Numeric(12, 2), nullable=True),
        sa.Column("salary_max", sa.Numeric(12, 2), nullable=True),
        sa.Column("salary_currency", sa.String(length=3), nullable=True),
        sa.Column("salary_period", sa.String(length=10), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["posting_id"],
            ["job_postings.id"],
            name="fk_job_posting_insights_posting_id_job_postings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("posting_id", name="pk_job_posting_insights"),
        sa.CheckConstraint(
            "salary_period IS NULL OR salary_period IN ('hourly', 'monthly', 'yearly')",
            name="ck_job_posting_insights_salary_period",
        ),
    )
    op.create_table(
        "posting_ai_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("provider_name", sa.String(length=80), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["posting_id"],
            ["job_postings.id"],
            name="fk_posting_ai_analyses_posting_id_job_postings",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_posting_ai_analyses_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_posting_ai_analyses"),
        sa.UniqueConstraint(
            "posting_id",
            "user_id",
            "prompt_version",
            name="uq_posting_ai_analyses_posting_user_prompt",
        ),
    )

    # The shared reading: any signed-in member reads it; only the summarizing service
    # writes it. The sync may remove it along with a posting.
    op.execute(f"""
        CREATE POLICY posting_insight_read ON public.job_posting_insights FOR SELECT
        USING ({ACTOR} IS NOT NULL OR {SYNC});
        CREATE POLICY posting_insight_insert ON public.job_posting_insights FOR INSERT
        WITH CHECK ({INSIGHTS});
        CREATE POLICY posting_insight_update ON public.job_posting_insights FOR UPDATE
        USING ({INSIGHTS}) WITH CHECK ({INSIGHTS});
        CREATE POLICY posting_insight_delete ON public.job_posting_insights FOR DELETE
        USING ({SYNC});
    """)
    # A résumé match is private to the member who ran it.
    op.execute(f"""
        CREATE POLICY posting_analysis_access ON public.posting_ai_analyses
        USING (user_id = {ACTOR}) WITH CHECK (user_id = {ACTOR});
    """)
    op.execute("ALTER TABLE public.job_posting_insights ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.posting_ai_analyses ENABLE ROW LEVEL SECURITY")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE
                    ON public.job_posting_insights, public.posting_ai_analyses
                    TO applytogether_app;
            END IF;
        END $$
    """)


def downgrade() -> None:
    """Reverse this revision; saved readings and résumé matches are removed."""
    op.drop_table("posting_ai_analyses")
    op.drop_table("job_posting_insights")
