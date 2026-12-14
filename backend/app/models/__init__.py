"""Import mapped model classes so shared SQLAlchemy metadata includes every table.
Alembic imports this registry before inspecting the schema."""

from app.models.ai_analysis import ApplicationAiAnalysis
from app.models.ai_quota import AiQuotaBucket
from app.models.application import JobApplication
from app.models.auth_session import AuthenticationSession
from app.models.invitation import WorkspaceInvitation
from app.models.login_throttle import LoginThrottleBucket
from app.models.membership import WorkspaceMembership
from app.models.password_reset import PasswordResetToken
from app.models.pending_registration import PendingRegistration
from app.models.posting_pass import PostingPass
from app.models.rate_limit import RateLimitCounter
from app.models.resume import UserResume
from app.models.user import User
from app.models.workspace import Workspace

# Importing these models registers every table on Base.metadata before Alembic
# inspects it.
__all__ = [
    "AiQuotaBucket",
    "ApplicationAiAnalysis",
    "AuthenticationSession",
    "JobApplication",
    "LoginThrottleBucket",
    "PasswordResetToken",
    "PendingRegistration",
    "PostingPass",
    "RateLimitCounter",
    "User",
    "UserResume",
    "Workspace",
    "WorkspaceInvitation",
    "WorkspaceMembership",
]
