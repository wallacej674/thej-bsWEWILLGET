"""Import mapped model classes so shared SQLAlchemy metadata includes every table.
Alembic imports this registry before inspecting the schema."""

from app.models.ai_analysis import ApplicationAiAnalysis
from app.models.ai_quota import AiQuotaBucket
from app.models.application import JobApplication
from app.models.auth_session import AuthenticationSession
from app.models.collaboration import (
    ChatMessage,
    HelpRequest,
    PersonalAction,
    ReviewComment,
    ReviewRecipient,
    WeeklyCheckin,
)
from app.models.invitation import WorkspaceInvitation
from app.models.job_board import JobBoard
from app.models.job_posting import JobPosting
from app.models.job_posting_insight import JobPostingInsight
from app.models.login_throttle import LoginThrottleBucket
from app.models.membership import WorkspaceMembership
from app.models.password_reset import PasswordResetToken
from app.models.pending_registration import PendingRegistration
from app.models.posting_ai_analysis import PostingAiAnalysis
from app.models.posting_pass import PostingPass
from app.models.posting_share import (
    PostingShare,
    PostingShareRecipient,
    SharedPosting,
    SharedPostingDecision,
)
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
    "ChatMessage",
    "HelpRequest",
    "JobApplication",
    "JobBoard",
    "JobPosting",
    "JobPostingInsight",
    "LoginThrottleBucket",
    "PasswordResetToken",
    "PendingRegistration",
    "PersonalAction",
    "PostingAiAnalysis",
    "PostingPass",
    "PostingShare",
    "PostingShareRecipient",
    "RateLimitCounter",
    "ReviewComment",
    "ReviewRecipient",
    "SharedPosting",
    "SharedPostingDecision",
    "User",
    "UserResume",
    "WeeklyCheckin",
    "Workspace",
    "WorkspaceInvitation",
    "WorkspaceMembership",
]
