"""Add one shared chat per workspace.

Revision ID: 20261228_0024
Revises: 20261228_0023
Create Date: 2026-12-28

Current members read the whole conversation. Messages are never edited: the only
permitted update is the deletion that blanks one, by its author or a workspace owner.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261228_0024"
down_revision = "20261228_0023"
branch_labels = None
depends_on = None

ACTOR = "public.applytogether_workspace_actor()"
ROLE = "public.applytogether_workspace_role(workspace_id)"
PERSONAL = "current_setting('app.account_data', true) = 'true'"


def upgrade() -> None:
    """Create the table, its row policies and the runtime role's grant."""
    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint(
            "workspace_id", "user_id", "request_id", name="uq_chat_messages_retry"
        ),
    )
    op.create_index(
        "ix_chat_messages_workspace",
        "chat_messages",
        ["workspace_id", "created_at", "id"],
    )
    author = f"user_id = {ACTOR}"
    # Blanked rows stay selectable: PostgreSQL applies the read policy to the updated
    # row, and they keep retries and page cursors valid. HTTP listings omit them.
    op.execute(f"""
        CREATE POLICY chat_message_read ON public.chat_messages FOR SELECT
        USING ({ROLE} IS NOT NULL OR ({PERSONAL} AND {author}));
        CREATE POLICY chat_message_create ON public.chat_messages FOR INSERT
        WITH CHECK ({ROLE} IS NOT NULL AND {author} AND deleted_at IS NULL);
        CREATE POLICY chat_message_update ON public.chat_messages FOR UPDATE
        USING (({ROLE} IS NOT NULL AND {author}) OR {ROLE} = 'owner'
            OR ({PERSONAL} AND {author}))
        WITH CHECK (deleted_at IS NOT NULL AND text = '');
        ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'applytogether_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON public.chat_messages TO applytogether_app;
            END IF;
        END $$;
    """)


def downgrade() -> None:
    """Permanently remove the conversation; no other table refers to it."""
    op.drop_table("chat_messages")
