"""Private reviews/actions and explicitly published weekly check-ins.

Revision ID: 20261228_0022
Revises: 20261228_0021
Create Date: 2026-12-28
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261228_0022"
down_revision = "20261228_0021"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
MEMBER = "public.applytogether_workspace_role(workspace_id) IS NOT NULL"
PERSONAL = "current_setting('app.account_data', true) = 'true'"


def _timestamps() -> list[sa.Column]:
    return [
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
    ]


def _context_columns() -> list[sa.Column]:
    return [
        sa.Column(
            "shared_posting_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("shared_postings.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("job_applications.id", ondelete="SET NULL"),
        ),
        sa.Column("context_snapshot", postgresql.JSONB()),
    ]


def upgrade() -> None:
    """Add bounded collaboration records and participant/author row policies."""
    op.create_table(
        "help_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id"),
            nullable=False,
        ),
        sa.Column(
            "requester_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "helper_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("creation_fingerprint", sa.String(64), nullable=False),
        sa.Column("context_key", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("resume_text", sa.Text(), nullable=False),
        sa.Column("feedback", sa.Text()),
        *_context_columns(),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True)),
        sa.Column("helper_access_revoked_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'completed', 'declined', 'cancelled')",
            name="ck_help_requests_status",
        ),
        sa.CheckConstraint(
            "requester_id <> helper_id", name="ck_help_requests_distinct"
        ),
        sa.CheckConstraint(
            "shared_posting_id IS NULL OR application_id IS NULL",
            name="ck_help_requests_one_context",
        ),
    )
    op.create_index(
        "uq_help_requests_outstanding_context",
        "help_requests",
        ["workspace_id", "requester_id", "helper_id", "context_key"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('pending', 'accepted') AND deleted_at IS NULL"
        ),
    )
    op.create_index(
        "ix_help_requests_requester", "help_requests", ["workspace_id", "requester_id"]
    )
    op.create_index(
        "ix_help_requests_helper", "help_requests", ["workspace_id", "helper_id"]
    )
    op.create_table(
        "personal_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("creation_fingerprint", sa.String(64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("type", sa.String(40)),
        sa.Column("due_date", sa.Date()),
        *_context_columns(),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.CheckConstraint(
            "shared_posting_id IS NULL OR application_id IS NULL",
            name="ck_personal_actions_one_context",
        ),
    )
    op.create_index(
        "ix_personal_actions_owner",
        "personal_actions",
        ["workspace_id", "user_id", "due_date"],
    )
    op.create_table(
        "weekly_checkins",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("progress", sa.Text(), nullable=False),
        sa.Column("blocker", sa.Text()),
        sa.Column("next_commitment", sa.Text(), nullable=False),
        sa.Column("application_count_snapshot", sa.Integer(), nullable=False),
        sa.Column("weekly_goal_snapshot", sa.Integer()),
        sa.Column(
            "published_at",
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
        sa.UniqueConstraint(
            "workspace_id",
            "user_id",
            "week_start",
            name="uq_weekly_checkins_member_week",
        ),
    )
    op.create_index(
        "ix_weekly_checkins_workspace_week",
        "weekly_checkins",
        ["workspace_id", "week_start"],
    )

    requester = f"requester_id = {ACTOR}"
    helper = f"helper_id = {ACTOR}"
    participant = f"({requester} OR ({helper} AND helper_access_revoked_at IS NULL))"
    authored = f"user_id = {ACTOR}"
    op.execute(f"""
        CREATE POLICY help_request_read ON public.help_requests FOR SELECT
        USING (({MEMBER} AND ({requester} OR ({helper} AND helper_access_revoked_at IS NULL AND deleted_at IS NULL)))
            OR ({PERSONAL} AND ({requester} OR {helper})));
        CREATE POLICY help_request_create ON public.help_requests FOR INSERT
        WITH CHECK ({MEMBER} AND {requester});
        CREATE POLICY help_request_update ON public.help_requests FOR UPDATE
        USING (({MEMBER} AND {participant}) OR ({PERSONAL} AND ({requester} OR {helper})))
        WITH CHECK (({MEMBER} OR {PERSONAL}) AND ({requester} OR {helper}));
        CREATE POLICY help_request_delete ON public.help_requests FOR DELETE
        USING (({MEMBER} OR {PERSONAL}) AND {requester});

        CREATE POLICY personal_action_access ON public.personal_actions
        USING ({authored} AND ({MEMBER} OR {PERSONAL}))
        WITH CHECK ({authored} AND ({MEMBER} OR {PERSONAL}));

        CREATE POLICY checkin_read ON public.weekly_checkins FOR SELECT
        USING ({MEMBER} OR ({PERSONAL} AND {authored}));
        CREATE POLICY checkin_create ON public.weekly_checkins FOR INSERT
        WITH CHECK ({MEMBER} AND {authored});
        CREATE POLICY checkin_update ON public.weekly_checkins FOR UPDATE
        USING ({MEMBER} AND {authored}) WITH CHECK ({MEMBER} AND {authored});
        CREATE POLICY checkin_delete ON public.weekly_checkins FOR DELETE
        USING (({MEMBER} OR {PERSONAL}) AND {authored});
    """)
    for table in ("help_requests", "personal_actions", "weekly_checkins"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")

    # Removal must revoke old helper grants without giving an owner SELECT access
    # to private content. The narrow definer helper changes only lifecycle fields.
    op.execute(f"""
        CREATE FUNCTION public.applytogether_decline_help_request(target uuid)
        RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
        AS $$
        DECLARE declined_at timestamptz;
        BEGIN
            UPDATE public.help_requests
            SET status = 'declined', helper_access_revoked_at = clock_timestamp(),
                updated_at = clock_timestamp()
            WHERE id = target AND helper_id = {ACTOR}
                AND public.applytogether_workspace_role(workspace_id) IS NOT NULL
                AND status = 'pending' AND deleted_at IS NULL
                AND helper_access_revoked_at IS NULL
            RETURNING updated_at INTO declined_at;
            RETURN declined_at;
        END;
        $$;
        REVOKE ALL ON FUNCTION public.applytogether_decline_help_request(uuid) FROM PUBLIC;
        CREATE FUNCTION public.applytogether_revoke_help_access(target_workspace uuid, target_user uuid)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
        AS $$
        BEGIN
            IF (public.applytogether_workspace_role(target_workspace) = 'owner'
                OR ({PERSONAL} AND {ACTOR} = target_user)) IS NOT TRUE THEN
                RAISE EXCEPTION 'Workspace removal authority is required' USING ERRCODE = '42501';
            END IF;
            UPDATE public.help_requests
            SET helper_access_revoked_at = coalesce(helper_access_revoked_at, now()),
                status = CASE WHEN status IN ('pending', 'accepted') THEN 'cancelled' ELSE status END,
                updated_at = now()
            WHERE workspace_id = target_workspace
                AND (requester_id = target_user OR helper_id = target_user);
        END;
        $$;
        REVOKE ALL ON FUNCTION public.applytogether_revoke_help_access(uuid, uuid) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE
                    ON public.help_requests, public.personal_actions, public.weekly_checkins
                    TO applytogether_app;
                GRANT EXECUTE ON FUNCTION public.applytogether_revoke_help_access(uuid, uuid)
                    TO applytogether_app;
                GRANT EXECUTE ON FUNCTION public.applytogether_decline_help_request(uuid)
                    TO applytogether_app;
            END IF;
        END $$;
    """)


def downgrade() -> None:
    """Remove collaboration history and the narrow revocation function."""
    op.execute("DROP FUNCTION public.applytogether_revoke_help_access(uuid, uuid)")
    op.execute("DROP FUNCTION public.applytogether_decline_help_request(uuid)")
    op.drop_table("weekly_checkins")
    op.drop_table("personal_actions")
    op.drop_table("help_requests")
