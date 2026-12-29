"""Add optional board identity to applications and private posting passes.

Keep every historical application and pass, even when old alternate links resolve
to the same posting. New writes serialize author duplicate checks; existing URL
uniqueness remains in force. Unknown or ambiguous links keep their URL fallback.

Revision ID: 20261228_0020
Revises: 20261222_0019
"""

import re
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import UUID

import sqlalchemy as sa

from alembic import op

revision = "20261228_0020"
down_revision = "20261222_0019"
branch_labels = None
depends_on = None


def _key(value: str) -> str | None:
    """Frozen board-link resolver so future application changes cannot alter this revision."""
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme not in {"http", "https"} or parsed.port not in {
            None,
            80 if parsed.scheme == "http" else 443,
        }:
            return None
        host = (parsed.hostname or "").lower()
        parts = [unquote(part) for part in parsed.path.split("/") if part]
        board = external_id = provider = None
        if host in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
            if len(parts) in {3, 4} and parts[1] == "jobs":
                if len(parts) == 3 or parts[3] in {"apply", "application"}:
                    board, external_id = parts[0], parts[2]
            elif parts == ["embed", "job_app"]:
                query = parse_qs(parsed.query)
                boards, tokens = query.get("for", []), query.get("token", [])
                if len(boards) == len(tokens) == 1:
                    board, external_id = boards[0], tokens[0]
            if external_id is not None:
                if not external_id.isascii() or not external_id.isdigit():
                    return None
                external_id = external_id.lstrip("0") or "0"
            provider = "greenhouse"
        elif host in {"jobs.lever.co", "jobs.eu.lever.co", "jobs.ashbyhq.com"}:
            if len(parts) not in {2, 3} or (
                len(parts) == 3 and parts[2] not in {"apply", "application"}
            ):
                return None
            board, external_id = parts[0], str(UUID(parts[1]))
            provider = "ashby" if host == "jobs.ashbyhq.com" else "lever"
        if (
            provider is None
            or board is None
            or external_id is None
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,200}", board) is None
        ):
            return None
        key = f"{provider}:{board}:{external_id}"
        return key if len(key) <= 300 else None
    except ValueError:
        return None


def upgrade() -> None:
    """Add identity indexes and conservatively backfill recognizable board links."""
    for table_name, user_column, index_name in (
        (
            "job_applications",
            "owner_id",
            "ix_job_applications_workspace_owner_posting_key",
        ),
        (
            "posting_passes",
            "user_id",
            "ix_posting_passes_workspace_user_posting_key",
        ),
    ):
        op.add_column(
            table_name, sa.Column("posting_key", sa.String(512), nullable=True)
        )
        op.create_index(
            index_name, table_name, ["workspace_id", user_column, "posting_key"]
        )
        table = sa.table(
            table_name,
            sa.column("id", sa.Uuid()),
            sa.column("normalized_job_posting_url", sa.String()),
            sa.column("posting_key", sa.String()),
        )
        connection = op.get_bind()
        rows = connection.execute(
            sa.select(table.c.id, table.c.normalized_job_posting_url)
        ).all()
        for row in rows:
            key = _key(row.normalized_job_posting_url)
            if key is not None:
                connection.execute(
                    table.update().where(table.c.id == row.id).values(posting_key=key)
                )
        # Some boards link to an employer's own site. Reuse a downloaded key only
        # when this exact URL has one unambiguous identity; never guess a board from
        # a bare query-string job number.
        postings = sa.table(
            "job_postings",
            sa.column("url", sa.String()),
            sa.column("posting_key", sa.String()),
        )
        known = (
            sa.select(postings.c.url, sa.func.min(postings.c.posting_key).label("key"))
            .group_by(postings.c.url)
            .having(sa.func.count(sa.distinct(postings.c.posting_key)) == 1)
            .subquery()
        )
        connection.execute(
            table.update()
            .where(
                table.c.posting_key.is_(None),
                table.c.normalized_job_posting_url == known.c.url,
            )
            .values(posting_key=known.c.key)
        )


def downgrade() -> None:
    """Remove derived keys without changing application or pass history."""
    op.drop_index("ix_posting_passes_workspace_user_posting_key", "posting_passes")
    op.drop_column("posting_passes", "posting_key")
    op.drop_index("ix_job_applications_workspace_owner_posting_key", "job_applications")
    op.drop_column("job_applications", "posting_key")
