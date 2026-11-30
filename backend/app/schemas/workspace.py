"""Describe workspace creation, memberships, role edits, invitations, inbox items, and
paginated responses. Service authorization determines which fields and email addresses
are visible."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.core.enums import MembershipRole


class WorkspaceSummary(BaseModel):
    """Include the current viewer's role with each accessible workspace, not a global
    user role.
    """

    id: UUID
    name: str
    role: MembershipRole


class WorkspaceListResponse(BaseModel):
    """Wrap the accessible workspace choices used after login and invitation acceptance."""

    items: list[WorkspaceSummary]


class WorkspaceMemberUser(BaseModel):
    """Expose member identity with email visibility decided by the service."""

    id: UUID
    display_name: str
    # Shown only to owners and admins, and to the member themselves (SEC-16).
    email: str | None = None
    avatar_url: str | None


class WorkspaceMember(BaseModel):
    """Associate a safe profile with its role and membership creation time."""

    user: WorkspaceMemberUser
    role: MembershipRole
    joined_at: datetime


class Pagination(BaseModel):
    """Report one-based workspace-list paging and the filtered result count."""

    page: int
    page_size: int
    total_items: int
    total_pages: int


class WorkspaceCreate(BaseModel):
    """Accept only a workspace name; the authenticated creator becomes its owner."""

    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        return value.strip()


class WorkspaceMemberListResponse(BaseModel):
    """Keep filtered page totals separate from the workspace-wide active member count."""

    items: list[WorkspaceMember]
    pagination: Pagination
    # Total active members in the workspace, independent of the current search
    # filter — used for the cap and the "N members" header.
    member_count: int


class WorkspaceMemberRoleUpdate(BaseModel):
    """Allow admin/member transitions, excluding ownership transfer from this endpoint."""

    role: Literal[MembershipRole.ADMIN, MembershipRole.MEMBER]


class WorkspaceInvitationCreate(BaseModel):
    """Normalize the recipient identity used to match invitations at sign-in."""

    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Normalize the recipient matching key and reject missing local/domain parts
        without DNS lookup.
        """
        normalized = value.strip().lower()
        if (
            "@" not in normalized
            or normalized.startswith("@")
            or normalized.endswith("@")
        ):
            raise ValueError("Enter a valid email address")
        return normalized


class WorkspaceInvitationResponse(BaseModel):
    """Describe a pending member invitation; owners cannot invite directly into
    ownership.
    """

    id: UUID
    email: str
    role: Literal["member"] = "member"
    status: Literal["pending"]
    invited_at: datetime


class WorkspaceInvitationListResponse(BaseModel):
    """Page pending invitation management results for the workspace owner."""

    items: list[WorkspaceInvitationResponse]
    pagination: Pagination


class InvitationWorkspace(BaseModel):
    """Expose only the destination ID/name needed by the invitee before joining."""

    id: UUID
    name: str


class InvitationSender(BaseModel):
    """Identify the inviter by display name without disclosing their account email."""

    display_name: str


class InvitationInboxItem(BaseModel):
    """Join invitation identity, destination, and inviter for an explicit accept/decline
    action.
    """

    id: UUID
    workspace: InvitationWorkspace
    invited_by: InvitationSender
    invited_at: datetime


class InvitationInboxResponse(BaseModel):
    """Return invitations matched to the authenticated account's normalized email."""

    items: list[InvitationInboxItem]
