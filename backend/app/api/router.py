"""Combine authentication, applications, posting shares, private reviews/actions,
weekly check-ins, chat, resume analysis, postings, profile and workspace routers under the
configured API version prefix."""

from fastapi import APIRouter

from app.api.routes.ai_analysis import router as ai_analysis_router
from app.api.routes.applications import router as applications_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.help_requests import router as help_requests_router
from app.api.routes.invitations import router as invitations_router
from app.api.routes.personal_actions import router as personal_actions_router
from app.api.routes.posting_shares import router as posting_shares_router
from app.api.routes.postings import ai_router as posting_ai_router
from app.api.routes.postings import router as postings_router
from app.api.routes.profile import router as profile_router
from app.api.routes.users import router as users_router
from app.api.routes.weekly_checkins import router as weekly_checkins_router
from app.api.routes.workspaces import router as workspaces_router

# main.py mounts this collection under the version prefix; health routes are mounted
# separately.
api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(invitations_router)
api_router.include_router(applications_router)
api_router.include_router(ai_analysis_router)
api_router.include_router(postings_router)
api_router.include_router(posting_ai_router)
api_router.include_router(profile_router)
api_router.include_router(users_router)
api_router.include_router(workspaces_router)
api_router.include_router(posting_shares_router)
api_router.include_router(help_requests_router)
api_router.include_router(personal_actions_router)
api_router.include_router(weekly_checkins_router)
api_router.include_router(chat_router)
