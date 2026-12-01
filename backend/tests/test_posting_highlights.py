"""Exercise saving, reading, trimming, and clearing the posting highlights (skills,
qualifications, responsibilities) reviewed on the application form.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from sqlalchemy import select

from app.models.application import JobApplication
from tests.test_ai_resume_tailor import create_application

HIGHLIGHTS = {
    "skills": [
        {"name": " Python ", "requirement": "required"},
        {"name": "React", "requirement": "preferred"},
    ],
    "qualifications": [
        {
            "text": "Experience with Python or similar programming language",
            "requirement": "required",
            "category": "skill",
        },
        {
            "text": "Familiarity with Python, React, TypeScript and/or SQL",
            "requirement": "preferred",
            "category": "skill",
        },
    ],
    "responsibilities": ["Develop full stack applications with Python and React"],
}


def application_path(workspace_id, application_id) -> str:
    return f"/api/v1/workspaces/{workspace_id}/applications/{application_id}"


def test_highlights_are_saved_trimmed_and_returned_everywhere(
    api_client, active_member, shared_workspace
) -> None:
    created = create_application(
        api_client,
        shared_workspace.id,
        active_member.id,
        posting_highlights=HIGHLIGHTS,
    )
    headers = {"X-User-Id": str(active_member.id)}
    saved = created["posting_highlights"]
    assert [skill["name"] for skill in saved["skills"]] == ["Python", "React"]
    assert saved["qualifications"][1]["requirement"] == "preferred"
    assert saved["responsibilities"] == HIGHLIGHTS["responsibilities"]

    fetched = api_client.get(
        application_path(shared_workspace.id, created["id"]), headers=headers
    ).json()
    assert fetched["posting_highlights"] == saved
    listed = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications", headers=headers
    ).json()
    assert listed["items"][0]["posting_highlights"] == saved


def test_hand_entered_application_has_no_highlights(
    api_client, database_session, active_member, shared_workspace
) -> None:
    created = create_application(api_client, shared_workspace.id, active_member.id)
    assert created["posting_highlights"] is None
    # Stored as SQL NULL, not a JSON null value.
    assert (
        database_session.scalar(
            select(JobApplication.id).where(
                JobApplication.id == created["id"],
                JobApplication.posting_highlights.is_(None),
            )
        )
        is not None
    )


def test_patch_keeps_trims_and_clears_highlights(
    api_client, active_member, shared_workspace
) -> None:
    created = create_application(
        api_client,
        shared_workspace.id,
        active_member.id,
        posting_highlights=HIGHLIGHTS,
    )
    path = application_path(shared_workspace.id, created["id"])
    headers = {"X-User-Id": str(active_member.id)}

    untouched = api_client.patch(path, headers=headers, json={"notes": "Applied"})
    assert untouched.json()["posting_highlights"] == created["posting_highlights"]

    trimmed = api_client.patch(
        path,
        headers=headers,
        json={
            "posting_highlights": {
                **HIGHLIGHTS,
                "skills": [{"name": "Python", "requirement": "required"}],
            }
        },
    )
    assert trimmed.status_code == 200
    assert trimmed.json()["posting_highlights"]["skills"] == [
        {"name": "Python", "requirement": "required"}
    ]

    emptied = api_client.patch(
        path,
        headers=headers,
        json={
            "posting_highlights": {
                "skills": [],
                "qualifications": [],
                "responsibilities": [],
            }
        },
    )
    assert emptied.json()["posting_highlights"] is None


def test_highlights_reject_unknown_fields_blank_items_and_bad_requirements(
    api_client, active_member, shared_workspace
) -> None:
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    headers = {"X-User-Id": str(active_member.id)}
    base = {
        "company_name": "Quora",
        "job_title": "Full Stack Software Engineer",
        "job_posting_url": "https://jobs.example.test/quora",
        "location": "United States",
        "work_arrangement": "remote",
        "employment_type": "full_time",
    }
    for highlights in (
        {"skills": [{"name": "Python", "requirement": "required", "evidence": []}]},
        {"skills": [{"name": "   ", "requirement": "required"}]},
        {"skills": [{"name": "Python", "requirement": "essential"}]},
        {"responsibilities": ["x" * 1501]},
        {
            "skills": [
                {"name": f"Skill {n}", "requirement": "preferred"} for n in range(41)
            ]
        },
    ):
        response = api_client.post(
            path, headers=headers, json={**base, "posting_highlights": highlights}
        )
        assert response.status_code == 422, highlights
