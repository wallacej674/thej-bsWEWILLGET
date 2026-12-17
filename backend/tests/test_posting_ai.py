"""Jobs postings get Applications' AI: a shared reading of what each posting asks for
(read once per description, for everyone) and each member's private résumé match.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py and tests/test_job_postings.py."""

from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.api.dependencies.ai_provider import get_ai_provider, get_posting_reader
from app.db.row_security import (
    allow_job_sync,
    allow_posting_insights,
    set_workspace_actor,
)
from app.main import app
from app.models.job_posting import JobPosting
from app.models.job_posting_insight import JobPostingInsight
from app.models.posting_ai_analysis import PostingAiAnalysis
from app.models.user import User
from app.schemas.job_posting_extraction import JobPostingExtraction
from app.services.job_boards.reading import READING_VERSION, posting_document
from app.services.job_boards.sync import record_board_result
from tests.test_account_data import PASSWORD, login
from tests.test_ai_resume_tailor import FakeAiProvider, upload_resume
from tests.test_job_postings import NOW, board, raw, snapshot  # noqa: F401
from tests.test_workspace_rls import runtime_role

DESCRIPTION = "\n".join(
    [
        "Build the payments platform.",
        "What you'll do",
        "• Design APIs for card issuing",
        "What we look for",
        "• 3+ years of Python",
        "• Experience with Kafka is a plus",
        "The base salary range is $140,000 - $165,000 USD per year.",
    ]
)


def reading_for(document) -> JobPostingExtraction:
    """An evidence-linked reading of DESCRIPTION, built from the document's own
    sections the way the model is asked to cite them."""
    sections = document.sections

    def fact(value=None, containing=None):
        ids = [s.id for s in sections if containing and containing in s.text]
        return {
            "value": value,
            "status": "explicit" if value is not None else "missing",
            "evidence_ids": ids,
        }

    missing = fact()
    return JobPostingExtraction.model_validate(
        {
            "is_job_posting": True,
            "requested_posting_identified": True,
            "company_name": fact("Example", "Example"),
            "job_title": fact("Backend Engineer", "Backend Engineer"),
            "department": missing,
            "employment_type": missing,
            "work_arrangement": missing,
            "locations": [],
            "compensation_ranges": [
                {
                    "label": "Base salary",
                    "minimum": fact("140000", "$140,000"),
                    "maximum": fact("165000", "$165,000"),
                    "currency": fact("USD", "USD"),
                    "period": fact("yearly", "per year"),
                    "compensation_type": "base",
                    "locations": [],
                }
            ],
            "responsibilities": [fact("Design APIs for card issuing", "Design APIs")],
            "qualifications": [
                {
                    "fact": fact("3+ years of Python", "3+ years"),
                    "requirement": "required",
                    "category": "experience",
                },
                {
                    "fact": fact("Experience with Kafka", "Kafka"),
                    "requirement": "preferred",
                    "category": "skill",
                },
            ],
            "skills": [
                {"fact": fact("Python", "Python"), "requirement": "required"},
                {"fact": fact("Kafka", "Kafka"), "requirement": "preferred"},
            ],
            "description_sections": [s.id for s in sections],
            "evidence": [
                {"id": s.id, "section_id": s.id, "quote": s.text} for s in sections
            ],
        }
    )


class FakeReader:
    """Read postings without a model, counting each paid request."""

    model = "reader-test"

    def __init__(self) -> None:
        self.calls = 0
        self.transform = reading_for

    async def extract(self, document):
        self.calls += 1
        return self.transform(document)


@pytest.fixture
def reader():
    fake = FakeReader()
    app.dependency_overrides[get_posting_reader] = lambda: fake
    app.dependency_overrides[get_ai_provider] = lambda: FakeAiProvider()
    yield fake
    app.dependency_overrides.pop(get_posting_reader, None)
    app.dependency_overrides.pop(get_ai_provider, None)


@pytest.fixture
def posting(database_session: Session, board) -> JobPosting:  # noqa: F811
    record_board_result(
        database_session,
        board,
        snapshot(raw("1", "Backend Engineer", description=DESCRIPTION)),
        NOW,
    )
    database_session.flush()
    return database_session.scalar(select(JobPosting))


@pytest.fixture
def outsider(database_session: Session) -> User:
    user = User(email="outsider@example.test", display_name="Outsider")
    database_session.add(user)
    database_session.flush()
    return user


def insight_url(workspace, posting) -> str:
    return f"/api/v1/workspaces/{workspace.id}/postings/{posting.id}/insight"


def match_url(workspace, posting) -> str:
    return f"/api/v1/workspaces/{workspace.id}/postings/{posting.id}/ai/resume-tailor"


# Reading a posting


def test_a_posting_document_cites_each_line_with_bullets_as_list_items(
    posting,
) -> None:
    document = posting_document(posting)

    kinds = {section.text: section.kind for section in document.sections}
    assert kinds["Example"] == "employer_identity"
    assert kinds["Backend Engineer"] == "h1"
    assert kinds["Design APIs for card issuing"] == "li"
    assert kinds["Build the payments platform."] == "p"
    assert document.content_hash == posting_document(posting).content_hash


def test_reading_a_posting_finds_what_it_asks_for_and_its_salary(
    api_client, posting, shared_workspace, active_member, reader
) -> None:
    headers = {"X-User-Id": str(active_member.id)}

    response = api_client.post(insight_url(shared_workspace, posting), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["highlights"]["skills"] == [
        {"name": "Python", "requirement": "required"},
        {"name": "Kafka", "requirement": "preferred"},
    ]
    assert [q["text"] for q in body["highlights"]["qualifications"]] == [
        "3+ years of Python",
        "Experience with Kafka",
    ]
    assert body["highlights"]["responsibilities"] == ["Design APIs for card issuing"]
    assert Decimal(body["salary_min"]) == 140000
    assert Decimal(body["salary_max"]) == 165000
    assert (body["salary_currency"], body["salary_period"]) == ("USD", "yearly")
    # The posting's details now carry the reading for everyone.
    detail = api_client.get(f"/api/v1/postings/{posting.id}", headers=headers).json()
    assert detail["insight"] == body


def test_the_salary_comes_from_rules_when_the_reading_misses_it(
    api_client, posting, shared_workspace, active_member, reader
) -> None:
    def without_pay(document):
        reading = reading_for(document)
        return reading.model_copy(update={"compensation_ranges": []})

    reader.transform = without_pay

    body = api_client.post(
        insight_url(shared_workspace, posting),
        headers={"X-User-Id": str(active_member.id)},
    ).json()

    assert Decimal(body["salary_min"]) == 140000
    assert (body["salary_currency"], body["salary_period"]) == ("USD", "yearly")
    assert body["highlights"]["skills"]


@pytest.mark.parametrize(
    ("posting_key", "url", "expected"),
    [
        # Boards often link to the company's own careers site.
        (
            "greenhouse:instacart:8372848",
            "https://instacart.careers/job/?gh_jid=8372848",
            "greenhouse",
        ),
        ("lever:palantir:abc-123", "https://jobs.lever.co/palantir/abc-123", "lever"),
        # A board's name in the link says nothing about where the posting came from.
        ("unknown:board:1", "https://example.com/?next=boards.greenhouse.io", "html"),
    ],
)
def test_the_source_comes_from_the_posting_key_not_the_link(
    posting_key, url, expected
) -> None:
    from app.models.job_posting import JobPosting
    from app.services.posting_ai_service import _source

    assert _source(JobPosting(posting_key=posting_key, url=url)) == expected


def test_the_reading_supplies_a_period_the_rules_cannot_find() -> None:
    from app.schemas.application import (
        JobPostingAutofillFields,
        JobPostingAutofillResponse,
    )
    from app.services.job_boards.reading import reading_salary

    no_period = "Pay range\n$140,000 - $165,000 USD"
    found = JobPostingAutofillResponse(
        fields=JobPostingAutofillFields(
            salary_min=Decimal(140000),
            salary_max=Decimal(165000),
            salary_currency="USD",
            salary_period="yearly",
        ),
        source="greenhouse",
    )
    missed = JobPostingAutofillResponse(
        fields=JobPostingAutofillFields(), source="greenhouse"
    )

    assert reading_salary(no_period, found)[3] == "yearly"
    assert reading_salary(no_period, missed) == (
        Decimal(140000),
        Decimal(165000),
        "USD",
        None,
    )
    assert reading_salary("No pay listed.", missed) == (None, None, None, None)


def test_a_posting_is_read_once_for_every_member(
    api_client,
    posting,
    shared_workspace,
    active_member,
    second_active_member,
    reader,
) -> None:
    for member in (active_member, second_active_member, active_member):
        response = api_client.post(
            insight_url(shared_workspace, posting),
            headers={"X-User-Id": str(member.id)},
        )
        assert response.status_code == 200

    assert reader.calls == 1


def test_a_changed_description_is_read_again(
    api_client, database_session, posting, shared_workspace, active_member, reader
) -> None:
    headers = {"X-User-Id": str(active_member.id)}
    api_client.post(insight_url(shared_workspace, posting), headers=headers)

    allow_job_sync(database_session)
    posting.description = DESCRIPTION + "\nWe now also use Go."
    database_session.flush()

    detail = api_client.get(f"/api/v1/postings/{posting.id}", headers=headers).json()
    assert detail["insight"] is None
    api_client.post(insight_url(shared_workspace, posting), headers=headers)
    assert reader.calls == 2


def test_a_posting_opens_without_a_reading_until_one_is_made(
    api_client, posting, active_member
) -> None:
    detail = api_client.get(
        f"/api/v1/postings/{posting.id}",
        headers={"X-User-Id": str(active_member.id)},
    ).json()

    assert detail["insight"] is None


def test_reading_needs_workspace_membership(
    api_client, posting, shared_workspace, outsider, reader
) -> None:
    response = api_client.post(
        insight_url(shared_workspace, posting),
        headers={"X-User-Id": str(outsider.id)},
    )

    assert response.status_code in {403, 404}
    assert reader.calls == 0


def test_reading_without_a_configured_model_says_so(
    api_client, posting, shared_workspace, active_member, monkeypatch
) -> None:
    from app.core.settings import get_settings

    monkeypatch.setattr(get_settings(), "openai_api_key", None)

    response = api_client.post(
        insight_url(shared_workspace, posting),
        headers={"X-User-Id": str(active_member.id)},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "job_posting_ai_unconfigured"


def test_readings_use_their_own_quota(
    api_client, posting, shared_workspace, active_member, reader, monkeypatch
) -> None:
    from app.core.settings import get_settings

    monkeypatch.setattr(get_settings(), "ai_posting_daily_user_limit", 0)

    response = api_client.post(
        insight_url(shared_workspace, posting),
        headers={"X-User-Id": str(active_member.id)},
    )

    assert response.status_code == 429
    assert response.json()["error"]["details"]["scope"] == "posting_user"
    assert reader.calls == 0


def test_members_read_readings_but_only_the_reading_service_writes_them(
    database_session, posting, active_member
) -> None:
    allow_posting_insights(database_session)
    database_session.add(
        JobPostingInsight(
            posting_id=posting.id,
            description_sha256="x",
            prompt_version=READING_VERSION,
            model_name="m",
        )
    )
    database_session.flush()

    with runtime_role(database_session):
        set_workspace_actor(database_session, active_member.id)
        database_session.execute(
            text("SELECT set_config('app.posting_insights', '', true)")
        )
        database_session.execute(text("SELECT set_config('app.job_sync', '', true)"))
        assert (
            database_session.scalar(text("SELECT count(*) FROM job_posting_insights"))
            == 1
        )
        changed = database_session.execute(
            text("UPDATE job_posting_insights SET model_name = 'hacked'")
        ).rowcount
        assert changed == 0
        removed = database_session.execute(
            text("DELETE FROM job_posting_insights")
        ).rowcount
        assert removed == 0
        savepoint = database_session.begin_nested()
        with pytest.raises(ProgrammingError, match="row-level security"):
            database_session.execute(
                text(
                    "INSERT INTO job_posting_insights (posting_id, description_sha256, "
                    "prompt_version, model_name) VALUES (:id, 'y', 'v', 'm')"
                ),
                {"id": str(posting.id)},
            )
        savepoint.rollback()


# Résumé match


def test_a_member_matches_their_resume_against_a_posting(
    api_client, posting, shared_workspace, active_member, reader
) -> None:
    headers = {"X-User-Id": str(active_member.id)}
    upload_resume(api_client, active_member.id)
    assert api_client.get(match_url(shared_workspace, posting), headers=headers).json()[
        "error"
    ]["code"] == ("ai_analysis_not_found")

    created = api_client.post(match_url(shared_workspace, posting), headers=headers)

    assert created.status_code == 200
    assert created.json()["posting_id"] == str(posting.id)
    assert created.json()["result"]["match_score"] == 87
    saved = api_client.get(match_url(shared_workspace, posting), headers=headers)
    assert saved.json()["id"] == created.json()["id"]


def test_running_a_match_again_replaces_it(
    api_client, database_session, posting, shared_workspace, active_member, reader
) -> None:
    headers = {"X-User-Id": str(active_member.id)}
    upload_resume(api_client, active_member.id)

    first = api_client.post(match_url(shared_workspace, posting), headers=headers)
    second = api_client.post(match_url(shared_workspace, posting), headers=headers)

    assert first.json()["id"] == second.json()["id"]
    assert len(database_session.scalars(select(PostingAiAnalysis)).all()) == 1


def test_a_match_needs_a_resume(
    api_client, posting, shared_workspace, active_member, reader
) -> None:
    response = api_client.post(
        match_url(shared_workspace, posting),
        headers={"X-User-Id": str(active_member.id)},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "resume_required"


def test_a_match_is_private_to_its_member(
    api_client,
    posting,
    shared_workspace,
    active_member,
    second_active_member,
    reader,
) -> None:
    upload_resume(api_client, active_member.id)
    api_client.post(
        match_url(shared_workspace, posting),
        headers={"X-User-Id": str(active_member.id)},
    )

    teammate = api_client.get(
        match_url(shared_workspace, posting),
        headers={"X-User-Id": str(second_active_member.id)},
    )

    assert teammate.status_code == 404


def test_account_export_and_deletion_cover_posting_matches(
    api_client,
    database_session,
    posting,
    shared_workspace,
    active_member,
    second_active_member,
    reader,
) -> None:
    headers = {"X-User-Id": str(active_member.id)}
    upload_resume(api_client, active_member.id)
    api_client.post(match_url(shared_workspace, posting), headers=headers)

    exported = api_client.get("/api/v1/users/me/export", headers=headers)

    assert exported.status_code == 200
    assert [m["posting_id"] for m in exported.json()["posting_matches"]] == [
        str(posting.id)
    ]

    csrf = login(api_client, database_session, active_member)
    deleted = api_client.request(
        "DELETE", "/api/v1/users/me", json={"password": PASSWORD}, headers=csrf
    )

    assert deleted.status_code == 204
    assert database_session.scalars(select(PostingAiAnalysis)).all() == []
