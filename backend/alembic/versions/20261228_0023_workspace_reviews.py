"""Extend reviews with immutable workspace audiences and flat comment threads.

Revision ID: 20261228_0023
Revises: 20261228_0022
Create Date: 2026-12-28

Legacy rows remain private teammate reviews. Workspace recipients are captured only
when a new post is created; readmission never clears their revocation timestamps.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261228_0023"
down_revision = "20261228_0022"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
MEMBER = "public.applytogether_workspace_role(workspace_id) IS NOT NULL"
PERSONAL = "current_setting('app.account_data', true) = 'true'"


def _help_policies(workspace: bool) -> None:
    """Keep private helper rules separate from fixed group recipient grants."""
    for policy in (
        "help_request_read",
        "help_request_create",
        "help_request_update",
        "help_request_delete",
    ):
        op.execute(f"DROP POLICY {policy} ON public.help_requests")
    requester = f"requester_id = {ACTOR}"
    helper = f"helper_id = {ACTOR}"
    direct = f"({helper} AND helper_access_revoked_at IS NULL)"
    group = "FALSE"
    if workspace:
        direct = f"(audience = 'teammate' AND {direct})"
        group = f"""(audience = 'workspace' AND EXISTS (
            SELECT FROM public.review_recipients r
            WHERE r.review_id = help_requests.id AND r.user_id = {ACTOR}
                AND r.revoked_at IS NULL))"""
    op.execute(f"""
        CREATE POLICY help_request_read ON public.help_requests FOR SELECT
        USING (({MEMBER} AND ({requester} OR (deleted_at IS NULL AND ({direct} OR {group}))))
            OR ({PERSONAL} AND ({requester} OR {helper})));
        CREATE POLICY help_request_create ON public.help_requests FOR INSERT
        WITH CHECK ({MEMBER} AND {requester});
        CREATE POLICY help_request_update ON public.help_requests FOR UPDATE
        USING (({MEMBER} AND ({requester} OR {direct})) OR ({PERSONAL} AND ({requester} OR {helper})))
        WITH CHECK (({MEMBER} OR {PERSONAL}) AND ({requester} OR {helper}));
        CREATE POLICY help_request_delete ON public.help_requests FOR DELETE
        USING (({MEMBER} OR {PERSONAL}) AND {requester});
    """)


def _revocation(workspace: bool) -> None:
    recipient_update = ""
    open_condition = "FALSE"
    if workspace:
        open_condition = "(audience = 'workspace' AND status = 'open')"
        recipient_update = """
            UPDATE public.review_recipients
            SET revoked_at = coalesce(revoked_at, now())
            WHERE workspace_id = target_workspace
                AND (user_id = target_user OR requester_id = target_user);
        """
    op.execute(f"""
        CREATE OR REPLACE FUNCTION public.applytogether_revoke_help_access(target_workspace uuid, target_user uuid)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
        AS $$
        BEGIN
            IF (public.applytogether_workspace_role(target_workspace) = 'owner'
                OR ({PERSONAL} AND {ACTOR} = target_user)) IS NOT TRUE THEN
                RAISE EXCEPTION 'Workspace removal authority is required' USING ERRCODE = '42501';
            END IF;
            {recipient_update}
            UPDATE public.help_requests
            SET helper_access_revoked_at = coalesce(helper_access_revoked_at, now()),
                status = CASE WHEN status IN ('pending', 'accepted') OR {open_condition}
                    THEN 'cancelled' ELSE status END,
                updated_at = now()
            WHERE workspace_id = target_workspace
                AND (requester_id = target_user OR helper_id = target_user);
        END;
        $$;
    """)


def upgrade() -> None:
    """Add captured audiences without changing any existing private review grant."""
    op.add_column(
        "help_requests",
        sa.Column("audience", sa.String(20), server_default="teammate", nullable=False),
    )
    op.add_column("help_requests", sa.Column("closed_at", sa.DateTime(timezone=True)))
    op.alter_column(
        "help_requests",
        "helper_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    op.drop_constraint("ck_help_requests_status", "help_requests", type_="check")
    op.create_check_constraint(
        "ck_help_requests_status",
        "help_requests",
        "status IN ('pending', 'accepted', 'completed', 'declined', 'cancelled', 'open', 'closed')",
    )
    op.create_check_constraint(
        "ck_help_requests_audience",
        "help_requests",
        "(audience = 'teammate' AND helper_id IS NOT NULL) OR (audience = 'workspace' AND helper_id IS NULL)",
    )
    op.create_unique_constraint(
        "uq_help_requests_workspace_author",
        "help_requests",
        ["id", "workspace_id", "requester_id"],
    )
    op.create_table(
        "review_recipients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["review_id", "workspace_id", "requester_id"],
            [
                "help_requests.id",
                "help_requests.workspace_id",
                "help_requests.requester_id",
            ],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "review_id", "user_id", name="uq_review_recipients_review_user"
        ),
    )
    op.create_index(
        "ix_review_recipients_member",
        "review_recipients",
        ["workspace_id", "user_id", "revoked_at"],
    )
    op.create_table(
        "review_comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("creation_fingerprint", sa.String(64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["review_id", "workspace_id", "requester_id"],
            [
                "help_requests.id",
                "help_requests.workspace_id",
                "help_requests.requester_id",
            ],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "review_id", "user_id", "request_id", name="uq_review_comments_retry"
        ),
    )
    op.create_index(
        "ix_review_comments_review", "review_comments", ["review_id", "created_at"]
    )

    # Recipient reads use only their own columns, never a parent lookup. This
    # prevents recursive HelpRequest -> recipient -> HelpRequest policies.
    self_or_author = f"(user_id = {ACTOR} OR requester_id = {ACTOR})"
    owned_parent = f"""EXISTS (SELECT FROM public.help_requests h
        WHERE h.id = review_id AND h.workspace_id = review_recipients.workspace_id
            AND h.requester_id = {ACTOR} AND h.audience = 'workspace'
            AND h.status = 'open' AND h.deleted_at IS NULL)"""
    op.execute(f"""
        CREATE POLICY review_recipient_read ON public.review_recipients FOR SELECT
        USING (({MEMBER} OR {PERSONAL}) AND {self_or_author});
        CREATE POLICY review_recipient_create ON public.review_recipients FOR INSERT
        WITH CHECK ({MEMBER} AND requester_id = {ACTOR} AND {owned_parent});
        CREATE POLICY review_recipient_update ON public.review_recipients FOR UPDATE
        USING (({MEMBER} AND requester_id = {ACTOR}) OR ({PERSONAL} AND {self_or_author}))
        WITH CHECK (({MEMBER} AND requester_id = {ACTOR}) OR ({PERSONAL} AND {self_or_author}));
        CREATE POLICY review_recipient_delete ON public.review_recipients FOR DELETE
        USING ({PERSONAL} AND {self_or_author});
    """)
    parent = """EXISTS (SELECT FROM public.help_requests h
        WHERE h.id = review_id AND h.workspace_id = review_comments.workspace_id
            AND h.deleted_at IS NULL)"""
    open_parent = """EXISTS (SELECT FROM public.help_requests h
        WHERE h.id = review_id AND h.workspace_id = review_comments.workspace_id
            AND h.deleted_at IS NULL AND h.status IN ('open', 'pending', 'accepted'))"""
    # A scrubbed tombstone remains selectable by its visible audience so an author
    # can perform the UPDATE that removes its text; HTTP listings omit it.
    op.execute(f"""
        CREATE POLICY review_comment_read ON public.review_comments FOR SELECT
        USING (({MEMBER} AND {parent}) OR ({PERSONAL} AND {self_or_author}));
        CREATE POLICY review_comment_create ON public.review_comments FOR INSERT
        WITH CHECK ({MEMBER} AND user_id = {ACTOR} AND {open_parent});
        CREATE POLICY review_comment_update ON public.review_comments FOR UPDATE
        USING (({MEMBER} AND {parent} AND {self_or_author}) OR ({PERSONAL} AND {self_or_author}))
        WITH CHECK (({MEMBER} AND {parent} AND {self_or_author}) OR ({PERSONAL} AND {self_or_author}));
        CREATE POLICY review_comment_delete ON public.review_comments FOR DELETE
        USING ({PERSONAL} AND {self_or_author});
    """)
    _help_policies(True)
    for table in ("review_recipients", "review_comments"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    _revocation(True)

    # Content/audience cannot be edited into a broader publication or resurrected
    # after deletion, including through direct database writes by the runtime role.
    op.execute("""
        CREATE FUNCTION public.applytogether_review_snapshot_immutable() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id OR NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
                OR NEW.requester_id IS DISTINCT FROM OLD.requester_id
                OR NEW.helper_id IS DISTINCT FROM OLD.helper_id OR NEW.audience IS DISTINCT FROM OLD.audience
                OR (OLD.deleted_at IS NOT NULL AND NEW.deleted_at IS NULL)
                OR (NEW.deleted_at IS NULL AND (NEW.resume_text IS DISTINCT FROM OLD.resume_text
                    OR NEW.question IS DISTINCT FROM OLD.question)) THEN
                RAISE EXCEPTION 'Review audience and selected text are immutable' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$;
        REVOKE ALL ON FUNCTION public.applytogether_review_snapshot_immutable() FROM PUBLIC;
        CREATE TRIGGER review_snapshot_immutable BEFORE UPDATE ON public.help_requests
            FOR EACH ROW EXECUTE FUNCTION public.applytogether_review_snapshot_immutable();
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON public.review_recipients, public.review_comments TO applytogether_app;
            END IF;
        END $$;
    """)


def downgrade() -> None:
    """Remove new threads/groups; preserve legacy private records in terminal states."""
    op.execute("DROP TRIGGER review_snapshot_immutable ON public.help_requests")
    op.execute("DROP FUNCTION public.applytogether_review_snapshot_immutable()")
    _help_policies(False)
    _revocation(False)
    op.drop_table("review_comments")
    op.drop_table("review_recipients")
    op.execute("DELETE FROM public.help_requests WHERE audience = 'workspace'")
    op.execute(
        "UPDATE public.help_requests SET status = 'cancelled', helper_access_revoked_at = coalesce(helper_access_revoked_at, now()) WHERE status = 'closed'"
    )
    op.drop_constraint(
        "uq_help_requests_workspace_author", "help_requests", type_="unique"
    )
    op.drop_constraint("ck_help_requests_audience", "help_requests", type_="check")
    op.drop_constraint("ck_help_requests_status", "help_requests", type_="check")
    op.create_check_constraint(
        "ck_help_requests_status",
        "help_requests",
        "status IN ('pending', 'accepted', 'completed', 'declined', 'cancelled')",
    )
    op.alter_column(
        "help_requests",
        "helper_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
    op.drop_column("help_requests", "closed_at")
    op.drop_column("help_requests", "audience")
