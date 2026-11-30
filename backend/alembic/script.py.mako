"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
# This Mako template is expanded by Alembic when creating a new revision.
# Revision IDs below define graph order; the filename timestamp is not the graph.
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    """Apply the generated forward operations; review them before deployment."""
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """Describe reversal explicitly, including any data-loss implications."""
    ${downgrades if downgrades else "pass"}
