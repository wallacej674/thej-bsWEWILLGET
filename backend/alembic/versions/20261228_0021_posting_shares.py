"""Durable workspace posting shares, fixed audiences and private decisions.

Revision ID: 20261228_0021
Revises: 20261228_0020
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261228_0021"
down_revision = "20261228_0020"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
MEMBER = "public.applytogether_workspace_role(workspace_id) IS NOT NULL"
PERSONAL = "current_setting('app.account_data', true) = 'true'"
SENDER = "public.applytogether_share_sender(share_id)"
TABLES = (
    "shared_postings",
    "posting_shares",
    "posting_share_recipients",
    "shared_posting_decisions",
)


def _uuid(name: str, *, nullable: bool = False) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _created() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    """Create collaboration storage; the sync role gets no additional privileges."""
    op.create_table(
        "shared_postings",
        _uuid("id"),
        _uuid("workspace_id"),
        _uuid("created_by_user_id"),
        sa.Column("posting_identity", sa.String(2048), nullable=False),
        sa.Column("posting_key", sa.String(300)),
        _uuid("job_posting_id", nullable=True),
        sa.Column("company_name", sa.String(200), nullable=False),
        sa.Column("job_title", sa.String(200), nullable=False),
        sa.Column("job_posting_url", sa.String(2048), nullable=False),
        sa.Column("normalized_job_posting_url", sa.String(2048), nullable=False),
        sa.Column("location", sa.String(200), nullable=False),
        sa.Column("work_arrangement", sa.String(20), nullable=False),
        sa.Column("employment_type", sa.String(20), nullable=False),
        sa.Column("job_description", sa.Text()),
        sa.Column("posting_highlights", postgresql.JSONB()),
        sa.Column("salary_min", sa.Numeric(12, 2)),
        sa.Column("salary_max", sa.Numeric(12, 2)),
        sa.Column("salary_currency", sa.String(3)),
        sa.Column("salary_period", sa.String(20)),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_shared_postings"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["job_posting_id"], ["job_postings.id"], ondelete="SET NULL"
        ),
        sa.UniqueConstraint(
            "workspace_id", "posting_identity", name="uq_shared_posting_identity"
        ),
        sa.UniqueConstraint("id", "workspace_id", name="uq_shared_posting_workspace"),
        sa.CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0", name="ck_shared_posting_salary_min"
        ),
        sa.CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0", name="ck_shared_posting_salary_max"
        ),
        sa.CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="ck_shared_posting_salary_range",
        ),
    )
    op.create_table(
        "posting_shares",
        _uuid("id"),
        _uuid("workspace_id"),
        _uuid("shared_posting_id"),
        _uuid("sender_id"),
        _uuid("request_id"),
        sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("recipient_count", sa.Integer(), nullable=False),
        _created(),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id", name="pk_posting_shares"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["shared_posting_id", "workspace_id"],
            ["shared_postings.id", "shared_postings.workspace_id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", "workspace_id", name="uq_posting_share_workspace"),
        sa.UniqueConstraint(
            "workspace_id", "sender_id", "request_id", name="uq_posting_share_request"
        ),
    )
    op.create_index(
        "ix_posting_shares_posting",
        "posting_shares",
        ["shared_posting_id", "created_at"],
    )
    op.create_table(
        "posting_share_recipients",
        _uuid("id"),
        _uuid("workspace_id"),
        _uuid("share_id"),
        _uuid("user_id"),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id", name="pk_posting_share_recipients"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["share_id", "workspace_id"],
            ["posting_shares.id", "posting_shares.workspace_id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("share_id", "user_id", name="uq_posting_share_recipient"),
    )
    op.create_index(
        "ix_posting_share_recipient_user",
        "posting_share_recipients",
        ["workspace_id", "user_id", "revoked_at"],
    )
    op.create_table(
        "shared_posting_decisions",
        _uuid("id"),
        _uuid("workspace_id"),
        _uuid("shared_posting_id"),
        _uuid("user_id"),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_shared_posting_decisions"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["shared_posting_id", "workspace_id"],
            ["shared_postings.id", "shared_postings.workspace_id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "shared_posting_id", "user_id", name="uq_shared_posting_decision"
        ),
        sa.CheckConstraint(
            "decision IN ('saved', 'passed')", name="ck_shared_posting_decision"
        ),
    )
    # Definer helpers avoid recursive share/recipient RLS. They expose no content and
    # pin their search path; service methods also enforce the active audience.
    op.execute("""
        CREATE FUNCTION public.applytogether_share_sender(target uuid) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
        AS $$ SELECT sender_id FROM public.posting_shares WHERE id = target $$;
        CREATE FUNCTION public.applytogether_share_recipient(target uuid) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
        AS $$ SELECT EXISTS (SELECT FROM public.posting_share_recipients
              WHERE share_id = target
                AND user_id = public.applytogether_workspace_actor()
                AND revoked_at IS NULL) $$;
        CREATE FUNCTION public.applytogether_revoke_posting_shares(target_workspace uuid, target_user uuid) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
        AS $$ BEGIN
            IF public.applytogether_workspace_role(target_workspace) IS DISTINCT FROM 'owner'
               AND NOT COALESCE((target_user = public.applytogether_workspace_actor()
                        AND current_setting('app.account_data', true) = 'true'), false) THEN
                RAISE EXCEPTION 'Sharing revocation requires workspace ownership or account deletion'
                    USING ERRCODE = '42501';
            END IF;
            UPDATE public.posting_shares SET revoked_at = COALESCE(revoked_at, now())
                WHERE workspace_id = target_workspace AND sender_id = target_user;
            UPDATE public.posting_share_recipients SET revoked_at = COALESCE(revoked_at, now())
                WHERE workspace_id = target_workspace AND user_id = target_user;
        END $$;
    """)
    op.execute(f"""
        CREATE POLICY shared_posting_read ON public.shared_postings FOR SELECT USING ({MEMBER});
        CREATE POLICY shared_posting_insert ON public.shared_postings FOR INSERT
            WITH CHECK ({MEMBER} AND created_by_user_id = {ACTOR});
        CREATE POLICY shared_posting_update ON public.shared_postings FOR UPDATE
            USING ({MEMBER}) WITH CHECK ({MEMBER});
        CREATE POLICY posting_share_read ON public.posting_shares FOR SELECT
            USING (({MEMBER} AND (sender_id = {ACTOR} OR (revoked_at IS NULL AND public.applytogether_share_recipient(id))))
                   OR ({PERSONAL} AND sender_id = {ACTOR}));
        CREATE POLICY posting_share_insert ON public.posting_shares FOR INSERT
            WITH CHECK ({MEMBER} AND sender_id = {ACTOR});
        CREATE POLICY posting_share_update ON public.posting_shares FOR UPDATE
            USING (sender_id = {ACTOR} AND ({MEMBER} OR {PERSONAL}))
            WITH CHECK (sender_id = {ACTOR} AND ({MEMBER} OR {PERSONAL}));
        CREATE POLICY posting_share_delete ON public.posting_shares FOR DELETE
            USING ({PERSONAL} AND sender_id = {ACTOR});
        CREATE POLICY posting_share_recipient_read ON public.posting_share_recipients FOR SELECT
            USING (({MEMBER} AND (user_id = {ACTOR} OR {SENDER} = {ACTOR})) OR ({PERSONAL} AND user_id = {ACTOR}));
        CREATE POLICY posting_share_recipient_insert ON public.posting_share_recipients FOR INSERT
            WITH CHECK ({MEMBER} AND {SENDER} = {ACTOR});
        CREATE POLICY posting_share_recipient_update ON public.posting_share_recipients FOR UPDATE
            USING (({MEMBER} AND ({SENDER} = {ACTOR} OR public.applytogether_workspace_role(workspace_id) = 'owner')) OR ({PERSONAL} AND user_id = {ACTOR}))
            WITH CHECK (({MEMBER} AND ({SENDER} = {ACTOR} OR public.applytogether_workspace_role(workspace_id) = 'owner')) OR ({PERSONAL} AND user_id = {ACTOR}));
        CREATE POLICY posting_share_recipient_delete ON public.posting_share_recipients FOR DELETE
            USING ({PERSONAL} AND user_id = {ACTOR});
        CREATE POLICY shared_posting_decision_access ON public.shared_posting_decisions
            USING (user_id = {ACTOR} AND ({MEMBER} OR {PERSONAL}))
            WITH CHECK (user_id = {ACTOR} AND {MEMBER});
    """)
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    for signature in (
        "applytogether_share_sender(uuid)",
        "applytogether_share_recipient(uuid)",
        "applytogether_revoke_posting_shares(uuid,uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION public.{signature} FROM PUBLIC")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON public.shared_postings,
                    public.posting_shares, public.posting_share_recipients,
                    public.shared_posting_decisions TO applytogether_app;
                GRANT EXECUTE ON FUNCTION public.applytogether_share_sender(uuid),
                    public.applytogether_share_recipient(uuid),
                    public.applytogether_revoke_posting_shares(uuid,uuid) TO applytogether_app;
            END IF;
        END $$
    """)


def downgrade() -> None:
    """Remove sharing data and its policy helpers in dependency order."""
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute("DROP FUNCTION public.applytogether_share_recipient(uuid)")
    op.execute("DROP FUNCTION public.applytogether_share_sender(uuid)")
    op.execute("DROP FUNCTION public.applytogether_revoke_posting_shares(uuid,uuid)")
