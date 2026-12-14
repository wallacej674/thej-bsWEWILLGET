"""The "To apply" queue: found-by credit and personal posting passes.

Revision ID: 20261211_0015
Revises: 20261130_0014
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261211_0015"
down_revision = "20261130_0014"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
MEMBER = "public.applytogether_workspace_role(workspace_id) IS NOT NULL"
PERSONAL = "current_setting('app.account_data', true) = 'true'"


def upgrade() -> None:
    """Apply this revision: found-by credit and personal posting passes."""
    # Credit for the teammate whose posting led to this application. Users are
    # anonymized rather than removed, so RESTRICT matches owner_id and the credit
    # outlives the original record.
    op.add_column(
        "job_applications",
        sa.Column("found_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_job_applications_found_by_user_id_users",
        "job_applications",
        "users",
        ["found_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_job_applications_found_by_user_id",
        "job_applications",
        ["workspace_id", "found_by_user_id"],
    )
    # The queue groups and anti-joins by posting within a workspace; the uniqueness
    # key leads with owner_id, so it cannot serve that lookup.
    op.create_index(
        "ix_job_applications_workspace_normalized_url",
        "job_applications",
        ["workspace_id", "normalized_job_posting_url"],
    )

    # "Not for me": one person's decision to drop a posting from their own queue.
    # Keyed by the posting URL, so every teammate's record of it is hidden at once.
    op.create_table(
        "posting_passes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("normalized_job_posting_url", sa.String(length=2048), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_posting_passes"),
        sa.UniqueConstraint(
            "workspace_id",
            "user_id",
            "normalized_job_posting_url",
            name="uq_posting_passes_workspace_user_url",
        ),
    )
    # A pass is private to the person who made it, like a personal AI analysis.
    op.execute(f"""
        CREATE POLICY posting_pass_access ON public.posting_passes
        USING (user_id = {ACTOR} AND ({MEMBER} OR {PERSONAL}))
        WITH CHECK (user_id = {ACTOR} AND {MEMBER});
    """)
    op.execute("ALTER TABLE public.posting_passes ENABLE ROW LEVEL SECURITY")
    # Tables created after create_db_roles ran rely on its default privileges; grant
    # explicitly too so an existing runtime role can use the table immediately.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON public.posting_passes
                    TO applytogether_app;
            END IF;
        END $$
    """)


def downgrade() -> None:
    """Reverse this revision; saved passes and found-by credit are removed."""
    op.execute("DROP POLICY posting_pass_access ON public.posting_passes")
    op.drop_table("posting_passes")
    op.drop_index(
        "ix_job_applications_workspace_normalized_url", table_name="job_applications"
    )
    op.drop_index("ix_job_applications_found_by_user_id", table_name="job_applications")
    op.drop_constraint(
        "fk_job_applications_found_by_user_id_users",
        "job_applications",
        type_="foreignkey",
    )
    op.drop_column("job_applications", "found_by_user_id")
