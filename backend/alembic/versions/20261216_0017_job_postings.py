"""Job Discovery: job boards and the software postings downloaded from them.

Postings are public job ads shared by every workspace. Any signed-in member may read
open postings; only a transaction that set ``app.job_sync`` (the sync command) may
write boards or postings.

Revision ID: 20261216_0017
Revises: 20261211_0016
Create Date: 2026-12-16
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261216_0017"
down_revision = "20261211_0016"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
SYNC = "current_setting('app.job_sync', true) = 'true'"


def upgrade() -> None:
    """Apply this revision: job boards, postings, and their row security."""
    op.create_table(
        "job_boards",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("token", sa.String(length=100), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column(
            "active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("etag", sa.String(length=200), nullable=True),
        sa.Column("classifier_version", sa.Integer(), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_succeeded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "consecutive_failures",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_boards"),
        sa.UniqueConstraint("provider", "token", name="uq_job_boards_provider_token"),
        sa.CheckConstraint(
            "provider IN ('greenhouse', 'lever')", name="ck_job_boards_provider"
        ),
    )
    op.create_table(
        "job_postings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("board_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=100), nullable=False),
        sa.Column("posting_key", sa.String(length=300), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("location", sa.String(length=300), nullable=False),
        sa.Column("department", sa.String(length=200), nullable=True),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("work_arrangement", sa.String(length=20), nullable=False),
        sa.Column("employment_type", sa.String(length=20), nullable=False),
        sa.Column("classifier_version", sa.Integer(), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["board_id"],
            ["job_boards.id"],
            name="fk_job_postings_board_id_job_boards",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_postings"),
        sa.UniqueConstraint(
            "board_id", "external_id", name="uq_job_postings_board_external_id"
        ),
        sa.UniqueConstraint("posting_key", name="uq_job_postings_posting_key"),
        sa.CheckConstraint(
            "level IN ('internship', 'new_grad', 'entry', 'mid', 'senior', "
            "'unspecified')",
            name="ck_job_postings_level",
        ),
        sa.CheckConstraint(
            "work_arrangement IN ('remote', 'hybrid', 'onsite', 'unknown')",
            name="ck_job_postings_work_arrangement",
        ),
        sa.CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract', "
            "'internship', 'temporary', 'unknown')",
            name="ck_job_postings_employment_type",
        ),
    )
    # For you lists open postings newest first.
    op.create_index(
        "ix_job_postings_open_posted",
        "job_postings",
        ["posted_at"],
        postgresql_where=sa.text("closed_at IS NULL"),
    )

    # Boards are the sync's working state; members never read them directly.
    op.execute(f"""
        CREATE POLICY job_board_sync ON public.job_boards
        USING ({SYNC}) WITH CHECK ({SYNC});
    """)
    # Postings are public job ads: any signed-in member reads them, only the sync
    # writes them. Each command gets its own policy so reading never permits writing.
    op.execute(f"""
        CREATE POLICY job_posting_read ON public.job_postings FOR SELECT
        USING ({ACTOR} IS NOT NULL OR {SYNC});
        CREATE POLICY job_posting_insert ON public.job_postings FOR INSERT
        WITH CHECK ({SYNC});
        CREATE POLICY job_posting_update ON public.job_postings FOR UPDATE
        USING ({SYNC}) WITH CHECK ({SYNC});
        CREATE POLICY job_posting_delete ON public.job_postings FOR DELETE
        USING ({SYNC});
    """)
    op.execute("ALTER TABLE public.job_boards ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.job_postings ENABLE ROW LEVEL SECURITY")
    # Tables created after create_db_roles ran rely on its default privileges; grant
    # explicitly too so an existing runtime role can use them immediately. The sync
    # connects as the same role, so the policies above, not grants, keep the API
    # from writing.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE
                    ON public.job_boards, public.job_postings TO applytogether_app;
            END IF;
        END $$
    """)


def downgrade() -> None:
    """Reverse this revision; downloaded boards and postings are removed."""
    op.drop_index("ix_job_postings_open_posted", table_name="job_postings")
    op.drop_table("job_postings")
    op.drop_table("job_boards")
