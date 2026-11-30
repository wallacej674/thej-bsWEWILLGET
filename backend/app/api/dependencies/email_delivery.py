"""Provide the SMTP email sender through a cached, replaceable FastAPI dependency.
Authentication routes use this boundary for verification and password-related mail."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.services.email_delivery import EmailSender, SmtpEmailSender


@lru_cache
def get_email_sender() -> EmailSender:
    """Reuse the SMTP adapter through dependency injection so tests can replace actual
    delivery.
    """
    return SmtpEmailSender()


EmailSenderDependency = Annotated[EmailSender, Depends(get_email_sender)]
