"""Exercise per-user analysis generation, readiness errors, schema validation,
unconfigured providers, and durable quota windows.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from datetime import UTC, datetime, timedelta

import pytest

from app.api.dependencies.ai_provider import get_ai_provider
from app.core.settings import get_settings
from app.main import app
from app.services import ai_quota
from tests.test_resume_profile import resume_pdf_bytes


class FakeAiProvider:
    """Return deterministic valid suggestions so workflow/quota assertions do not incur
    provider calls.
    """

    name = "fake"
    model = "resume-tailor-test"

    def tailor_resume(self, prompt):
        return {
            "match_score": 87,
            "matched_keywords": ["Python", "FastAPI", "APIs"],
            "missing_keywords": ["Azure OpenAI"],
            "suggested_summary": (
                f"Backend engineer with Python experience aligned to {prompt.job_title}."
            ),
            "suggested_bullets": [
                "Built FastAPI services with PostgreSQL-backed workflows.",
                "Implemented tested AI-ready API integrations.",
            ],
            "interview_talking_points": ["Discuss ApplyHuddle architecture."],
            "caution_notes": ["Do not claim Azure OpenAI production experience."],
            "ats_warnings": prompt.ats_warnings,
        }


class MalformedAiProvider:
    """Break the provider contract deliberately to verify invalid output is never
    persisted.
    """

    name = "fake"
    model = "bad"

    def tailor_resume(self, _prompt):
        return {"match_score": 200}


@pytest.fixture
def fake_ai_provider():
    """Override only the provider dependency and restore it after each test."""
    app.dependency_overrides[get_ai_provider] = lambda: FakeAiProvider()
    yield
    app.dependency_overrides.pop(get_ai_provider, None)


def create_application(api_client, workspace_id, user_id, **overrides):
    payload = {
        "company_name": "Wellfit",
        "job_title": "Associate AI Engineer",
        "job_posting_url": "https://jobs.example.test/wellfit-ai",
        "location": "Dallas, TX",
        "work_arrangement": "hybrid",
        "employment_type": "full_time",
        "job_description": "Python APIs Azure OpenAI prompt engineering testing",
    }
    payload.update(overrides)
    response = api_client.post(
        f"/api/v1/workspaces/{workspace_id}/applications",
        headers={"X-User-Id": str(user_id)},
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


def upload_resume(api_client, user_id) -> None:
    response = api_client.post(
        "/api/v1/profile/resume",
        headers={"X-User-Id": str(user_id)},
        files={"file": ("resume.pdf", resume_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 200


def test_tailor_quota_rejects_21st_request_and_resets_at_utc_midnight(
    api_client, active_member, shared_workspace, fake_ai_provider, monkeypatch
) -> None:
    """Freeze UTC around midnight so quota-window behavior is deterministic and
    independent of local timezone.
    """
    now = datetime(2026, 11, 13, 23, 59, tzinfo=UTC)
    monkeypatch.setattr(ai_quota, "utc_now", lambda: now)
    application = create_application(api_client, shared_workspace.id, active_member.id)
    upload_resume(api_client, active_member.id)
    path = (
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor"
    )
    headers = {"X-User-Id": str(active_member.id)}
    for _ in range(20):
        assert api_client.post(path, headers=headers).status_code == 200
    rejected = api_client.post(path, headers=headers)
    assert rejected.status_code == 429
    assert rejected.json()["error"]["code"] == "ai_quota_exceeded"
    assert rejected.json()["error"]["details"] == {
        "scope": "user",
        "reset_at": "2026-11-14T00:00:00Z",
    }

    now += timedelta(minutes=1)
    assert api_client.post(path, headers=headers).status_code == 200


def test_monthly_quota_rolls_back_partial_reservations(
    database_session, active_member, shared_workspace, monkeypatch
) -> None:
    from uuid import uuid4

    from app.core.errors import AppError

    settings = get_settings()
    monkeypatch.setattr(settings, "ai_tailor_daily_user_limit", 1)
    monkeypatch.setattr(settings, "ai_tailor_daily_workspace_limit", 3)
    monkeypatch.setattr(settings, "ai_tailor_monthly_request_limit", 1)
    ai_quota.reserve_ai_request(database_session, active_member.id, shared_workspace.id)
    other = uuid4()
    with pytest.raises(AppError) as exceeded:
        ai_quota.reserve_ai_request(database_session, other, shared_workspace.id)
    assert exceeded.value.code == "ai_quota_exceeded"
    assert exceeded.value.details["scope"] == "global"
    monkeypatch.setattr(settings, "ai_tailor_monthly_request_limit", 2)
    ai_quota.reserve_ai_request(database_session, other, shared_workspace.id)


def test_application_owner_can_generate_and_fetch_resume_tailor_analysis(
    api_client, active_member, shared_workspace, fake_ai_provider
) -> None:
    application = create_application(api_client, shared_workspace.id, active_member.id)
    upload_resume(api_client, active_member.id)
    path = (
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor"
    )

    response = api_client.post(path, headers={"X-User-Id": str(active_member.id)})

    assert response.status_code == 200
    body = response.json()
    assert body["provider_name"] == "fake"
    assert body["model_name"] == "resume-tailor-test"
    assert body["result"]["match_score"] == 87
    assert "Azure OpenAI" in body["result"]["missing_keywords"]
    assert body["result"]["caution_notes"] == [
        "Do not claim Azure OpenAI production experience."
    ]

    fetched = api_client.get(path, headers={"X-User-Id": str(active_member.id)})
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_workspace_member_can_tailor_resume_for_another_members_application(
    api_client, active_member, second_active_member, shared_workspace, fake_ai_provider
) -> None:
    # A member may tailor their own resume against any application they can see
    # in the workspace. The analysis is keyed per (application, user), so it is
    # the member's own artifact and stays separate from the owner's.
    application = create_application(api_client, shared_workspace.id, active_member.id)
    upload_resume(api_client, second_active_member.id)
    path = (
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor"
    )

    response = api_client.post(
        path, headers={"X-User-Id": str(second_active_member.id)}
    )
    assert response.status_code == 200

    fetched = api_client.get(path, headers={"X-User-Id": str(second_active_member.id)})
    assert fetched.status_code == 200
    assert fetched.json()["id"] == response.json()["id"]

    # Per-user isolation: the application owner has no analysis of their own.
    owner_fetch = api_client.get(path, headers={"X-User-Id": str(active_member.id)})
    assert owner_fetch.status_code == 404


def test_resume_tailor_requires_job_description_and_resume(
    api_client, active_member, shared_workspace, fake_ai_provider
) -> None:
    application = create_application(
        api_client,
        shared_workspace.id,
        active_member.id,
        job_posting_url="https://jobs.example.test/no-description",
        job_description=None,
    )
    path = (
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor"
    )

    no_description = api_client.post(path, headers={"X-User-Id": str(active_member.id)})

    assert no_description.status_code == 400
    assert no_description.json()["error"]["code"] == "job_description_required"

    updated = api_client.patch(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{application['id']}",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_description": "Python APIs prompt engineering"},
    )
    assert updated.status_code == 200

    no_resume = api_client.post(path, headers={"X-User-Id": str(active_member.id)})
    assert no_resume.status_code == 400
    assert no_resume.json()["error"]["code"] == "resume_required"


def test_malformed_ai_provider_response_is_not_persisted(
    api_client, active_member, shared_workspace
) -> None:
    app.dependency_overrides[get_ai_provider] = lambda: MalformedAiProvider()
    try:
        application = create_application(
            api_client, shared_workspace.id, active_member.id
        )
        upload_resume(api_client, active_member.id)
        path = (
            f"/api/v1/workspaces/{shared_workspace.id}/applications/"
            f"{application['id']}/ai/resume-tailor"
        )

        response = api_client.post(path, headers={"X-User-Id": str(active_member.id)})

        assert response.status_code == 502
        assert response.json()["error"]["code"] == "ai_provider_invalid_response"
        fetched = api_client.get(path, headers={"X-User-Id": str(active_member.id)})
        assert fetched.status_code == 404
    finally:
        app.dependency_overrides.pop(get_ai_provider, None)


def test_resume_tailor_is_unconfigured_without_openai_key(
    api_client, active_member, shared_workspace, monkeypatch
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    try:
        application = create_application(
            api_client, shared_workspace.id, active_member.id
        )
        upload_resume(api_client, active_member.id)
        path = (
            f"/api/v1/workspaces/{shared_workspace.id}/applications/"
            f"{application['id']}/ai/resume-tailor"
        )

        response = api_client.post(path, headers={"X-User-Id": str(active_member.id)})

        assert response.status_code == 503
        assert response.json()["error"]["code"] == "ai_provider_unconfigured"
    finally:
        get_settings.cache_clear()


class RecordingAiProvider(FakeAiProvider):
    """Keep each prompt so tests can see which job description was analysed."""

    def __init__(self) -> None:
        self.prompts: list = []

    def tailor_resume(self, prompt):
        self.prompts.append(prompt)
        return super().tailor_resume(prompt)


@pytest.fixture
def recording_ai_provider():
    """Override the provider with one shared recorder for the whole test."""
    provider = RecordingAiProvider()
    app.dependency_overrides[get_ai_provider] = lambda: provider
    yield provider
    app.dependency_overrides.pop(get_ai_provider, None)


def test_member_can_supply_a_job_description_the_record_lacks(
    api_client,
    active_member,
    second_active_member,
    shared_workspace,
    recording_ai_provider,
) -> None:
    """A teammate's record without a description no longer blocks the tailor.

    The supplied text is kept with the member's own analysis, reused when they
    regenerate, and never written to the teammate's record.
    """
    application = create_application(
        api_client,
        shared_workspace.id,
        active_member.id,
        job_posting_url="https://jobs.example.test/no-description",
        job_description=None,
    )
    upload_resume(api_client, second_active_member.id)
    path = (
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor"
    )
    headers = {"X-User-Id": str(second_active_member.id)}

    supplied = api_client.post(
        path, headers=headers, json={"job_description": "  Rust services on Kafka  "}
    )
    assert supplied.status_code == 200, supplied.text
    assert supplied.json()["job_description"] == "Rust services on Kafka"
    assert recording_ai_provider.prompts[-1].job_description == "Rust services on Kafka"

    regenerated = api_client.post(path, headers=headers)
    assert regenerated.status_code == 200
    assert regenerated.json()["job_description"] == "Rust services on Kafka"
    assert recording_ai_provider.prompts[-1].job_description == "Rust services on Kafka"

    record = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{application['id']}",
        headers=headers,
    )
    assert record.json()["job_description"] is None

    # Once the owner saves a description, it wins and the supplied one is dropped.
    updated = api_client.patch(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{application['id']}",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_description": "Go services on Postgres"},
    )
    assert updated.status_code == 200
    after_owner_edit = api_client.post(
        path, headers=headers, json={"job_description": "ignored"}
    )
    assert after_owner_edit.status_code == 200
    assert after_owner_edit.json()["job_description"] is None
    assert (
        recording_ai_provider.prompts[-1].job_description == "Go services on Postgres"
    )


def test_blank_supplied_description_still_requires_one(
    api_client, second_active_member, active_member, shared_workspace, fake_ai_provider
) -> None:
    application = create_application(
        api_client,
        shared_workspace.id,
        active_member.id,
        job_posting_url="https://jobs.example.test/blank-description",
        job_description=None,
    )
    upload_resume(api_client, second_active_member.id)
    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/"
        f"{application['id']}/ai/resume-tailor",
        headers={"X-User-Id": str(second_active_member.id)},
        json={"job_description": "   "},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "job_description_required"
