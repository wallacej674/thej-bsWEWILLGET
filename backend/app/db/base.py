"""Define the shared SQLAlchemy declarative metadata.

Models inherit Base so Alembic sees one coherent schema.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Share one SQLAlchemy metadata collection across every mapped table and Alembic."""

    pass
