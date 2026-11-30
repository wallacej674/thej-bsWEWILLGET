"""Exercise posting identity, provider markup, salary/location evidence, safe public
fetching, DNS pinning, and request/body limits.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

import asyncio
import gzip
import ipaddress
import json
import socket
import zlib
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import httpx
import pytest

from app.api.routes import applications
from app.models.user import User
from app.services import job_posting_autofill_service as autofill
from app.services.job_posting_autofill_service import (
    MAX_FETCH_BYTES,
    JobPostingAutofillService,
)

PUBLIC_IP = "93.184.216.34"
OTHER_PUBLIC_IP = "2606:4700::1111"
PUBLIC_URL = "https://jobs.example.test/openings/old"


@pytest.fixture(autouse=True)
def restore_autofill_service() -> None:
    """Reset route-level autofill state around tests so fakes/cache cannot leak between
    cases.
    """
    original = applications.job_posting_autofill_service
    yield
    applications.job_posting_autofill_service = original


def _install_fetcher(fetcher: Callable[[str], str]) -> None:
    """Replace the network boundary with deterministic selected HTML and configurable
    failures.
    """
    applications.job_posting_autofill_service = JobPostingAutofillService(fetcher)


def test_greenhouse_matching_salary_bands_supply_currency_and_period() -> None:
    # Orb's current layout repeats the same amounts in description and pay-range.
    """Only combine repeated compensation evidence when the amounts identify the same
    band; otherwise currency/period may belong to another offer.
    """
    document = """<title>Engineer at Orb</title><h1>Engineer</h1>
    <div class="job__description"><p>The annual base salary range for this role is
    $170,400 – $201,200.</p></div><div class="job__pay-ranges"><div class="pay-range">
    <p>Compensation</p><p><bdi>$170,400</bdi> - <bdi>$201,200</bdi> <bdi>USD</bdi></p>
    </div></div>"""
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/withorb/jobs/8330709"
        )
    )
    fields = result.fields.model_dump(mode="json", exclude_none=True)
    assert fields["salary_min"] == "170400"
    assert fields["salary_max"] == "201200"
    assert fields["salary_currency"] == "USD"
    assert fields["salary_period"] == "yearly"
    assert len(result.salary_options) == 1


def test_greenhouse_deduplicates_complete_locations() -> None:
    document = """<title>Engineer at Scale AI</title><h1>Engineer</h1>
    <div class="job__location">New York, NY; San Francisco, CA; Seattle, WA; New York, NY</div>"""
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/scaleai/jobs/4713608005"
        )
    )
    assert result.fields.location == "New York, NY; San Francisco, CA; Seattle, WA"


def test_workday_office_flexible_is_hybrid() -> None:
    document = autofill._workday_document(
        json.dumps(
            {"jobPostingInfo": {"title": "Engineer", "remoteType": "Office - Flexible"}}
        )
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://salesforce.wd12.myworkdayjobs.com/External/job/Engineer_JR1"
        )
    )
    assert result.fields.work_arrangement == "hybrid"


def test_workday_salary_in_selected_description_is_read() -> None:
    document = autofill._workday_document(
        json.dumps(
            {
                "jobPostingInfo": {
                    "title": "Engineer",
                    "jobDescription": "<p>You will build software and maintain reliable customer systems.</p>"
                    "<h3>Salary Range</h3><p>USD 90,000 - 144,000 per year</p>",
                }
            }
        )
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://employer.wd5.myworkdayjobs.com/EXT/job/Engineer_R1"
        )
    )
    assert result.fields.salary_min == 90000
    assert result.fields.salary_max == 144000
    assert result.fields.salary_currency == "USD"
    assert result.fields.salary_period == "yearly"


def test_workday_preserves_primary_location_country_without_assigning_it_to_other_locations() -> (
    None
):
    document = autofill._workday_document(
        json.dumps(
            {
                "jobPostingInfo": {
                    "title": "Engineer",
                    "location": "Houston",
                    "additionalLocations": ["Remote", "Toronto"],
                    "country": {"descriptor": "United States of America"},
                }
            }
        )
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://employer.wd5.myworkdayjobs.com/EXT/job/Engineer_R1"
        )
    )
    assert (
        result.fields.location == "Houston, United States of America; Remote; Toronto"
    )


def test_workday_salary_cannot_borrow_period_or_currency_from_unrelated_benefits() -> (
    None
):
    document = autofill._workday_document(
        json.dumps(
            {
                "jobPostingInfo": {
                    "title": "Engineer",
                    "jobDescription": "<p>We build financial systems. Annual incentive bonuses are paid in USD.</p>"
                    "<h3>Salary Range</h3><p>$90,000.00 - $144,000.00</p>",
                }
            }
        )
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://employer.wd5.myworkdayjobs.com/EXT/job/Engineer_R1"
        )
    )
    assert result.fields.salary_min is None
    assert result.salary_options == []
    assert any("pay period" in warning for warning in result.warnings)


def test_matching_salary_bands_with_conflicting_currencies_remain_empty() -> None:
    document = """<title>Engineer at Acme</title><div class="job__description">
    <p>Annual base salary: USD 100,000 - 120,000</p></div>
    <div class="pay-range"><p>Compensation: CAD 100,000 - 120,000 per year</p></div>"""
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.salary_min is None
    assert result.salary_options == []


def test_between_salary_amounts_keep_their_currency_and_period() -> None:
    document = '<title>Engineer at Acme</title><div class="salary">Annual base salary is between $98,400 and $164,000 USD.</div>'
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.salary_min == 98400
    assert result.fields.salary_max == 164000
    assert result.fields.salary_currency == "USD"
    assert result.fields.salary_period == "yearly"


def test_recommended_salary_cannot_supply_currency_for_the_selected_posting() -> None:
    document = """<title>Engineer at Acme</title><div class="job__description">
    <p>Annual base salary: $100,000 - $120,000</p></div>
    <div class="recommended-jobs"><div class="pay-range">
    <p>Compensation: USD 100,000 - 120,000 per year</p></div></div>"""
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.salary_min is None
    assert result.salary_options == []


@pytest.mark.parametrize(
    "other_band",
    [
        "$180,000 - $220,000 USD per year",
        "$170,400 - $201,200 CAD per year",
    ],
)
def test_salary_evidence_does_not_cross_amounts_or_conflicting_currencies(
    other_band,
) -> None:
    document = f"""<title>Engineer at Acme</title><div class="job__description">
    <p>Annual base salary: $170,400 - $201,200</p></div>
    <div class="pay-range"><p>Compensation: {other_band}</p></div>"""
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert all(
        option.salary_currency != "USD" or option.salary_min != 170400
        for option in result.salary_options
    )


def test_affirm_regional_salary_and_prior_internship_experience() -> None:
    document = (
        Path(__file__).parent
        / "fixtures"
        / "job_postings"
        / "affirm_regional_salary.html"
    ).read_text(encoding="utf-8")
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/affirm/jobs/8017340003?gh_src=689c81d53us"
        )
    )
    assert result.fields.employment_type is None
    assert result.fields.salary_min is None
    assert result.model_dump(mode="json")["salary_options"] == [
        {
            "label": "USA base pay range (CA, WA, NY, NJ, CT) per year",
            "salary_min": "130000",
            "salary_max": "180000",
            "salary_currency": "USD",
            "salary_period": "yearly",
        },
        {
            "label": "USA base pay range (all other U.S. states) per year",
            "salary_min": "115000",
            "salary_max": "165000",
            "salary_currency": "USD",
            "salary_period": "yearly",
        },
    ]
    assert "employment type" in " ".join(result.warnings)


@pytest.mark.parametrize(
    "description,expected",
    [
        ("Requirements: previous internship experience developing software.", None),
        ("You will work alongside full-time employees and contractors.", None),
        (
            "This is a full-time role. Requirements include prior internship experience.",
            "full_time",
        ),
        (
            "We are hiring for an internship position. You will build APIs.",
            "internship",
        ),
        (
            "This position is a contract role. You will build reliable software.",
            "contract",
        ),
    ],
)
def test_description_classification_requires_evidence_about_the_role(
    description, expected
) -> None:
    document = (
        '<title>Engineer at Acme</title><div class="job__description">'
        + description
        + "</div>"
    )
    response = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/acme/jobs/1"
        )
    )
    assert response.fields.employment_type == expected


def test_single_labeled_salary_band_fills_the_existing_salary_fields() -> None:
    document = '<title>Engineer at Acme</title><div class="job__description"><p>You will develop customer APIs and build reliable software.</p><p>USA base pay range per year: $115,000 - $165,000</p></div>'
    response = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/acme/jobs/1"
        )
    )
    fields = response.fields.model_dump(mode="json", exclude_none=True)
    assert fields["salary_min"] == "115000"
    assert fields["salary_max"] == "165000"
    assert fields["salary_currency"] == "USD"
    assert fields["salary_period"] == "yearly"
    assert len(response.salary_options) == 1


def test_greenhouse_company_logo_fills_title_variant_without_company() -> None:
    document = '<title>Software Engineer I, Fullstack (Search)</title><a class="logo"><img alt="Affirm Logo"></a><h1>Software Engineer I, Fullstack (Search)</h1>'
    response = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://job-boards.greenhouse.io/affirm/jobs/8017340003"
        )
    )
    assert response.fields.company_name == "Affirm"


@pytest.mark.parametrize(
    "fixture,url,expected",
    [
        (
            "linkedin_guest",
            "https://www.linkedin.com/jobs/view/software-engineer-4470982992",
            {
                "company_name": "LinkedIn",
                "job_title": "Software Engineer",
                "location": "Bellevue, WA",
                "employment_type": "contract",
            },
        ),
        (
            "indeed_detail",
            "https://www.indeed.com/viewjob?jk=0123456789abcdef",
            {
                "company_name": "Maple Systems",
                "job_title": "Platform Engineer",
                "location": "Austin, TX",
                "employment_type": "contract",
                "salary_min": "90000",
                "salary_max": "110000",
                "salary_currency": "USD",
                "salary_period": "yearly",
            },
        ),
    ],
)
def test_job_board_detail_markup(fixture, url, expected) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / f"{fixture}.html"
    ).read_text(encoding="utf-8")
    result = asyncio.run(JobPostingAutofillService(lambda _: document).autofill(url))
    fields = result.fields.model_dump(mode="json", exclude_none=True)
    assert {key: fields.get(key) for key in expected} == expected
    assert "Create your account" not in fields["job_description"]
    assert "Recommended jobs" not in fields["job_description"]


@pytest.mark.parametrize(
    "url,path",
    [
        (
            "https://www.linkedin.com/jobs/view/software-engineer-4470982992?trackingId=test",
            "/jobs-guest/jobs/api/jobPosting/4470982992",
        ),
        (
            "https://www.linkedin.com/jobs/search/?currentJobId=4470982992",
            "/jobs-guest/jobs/api/jobPosting/4470982992",
        ),
        (
            "https://uk.linkedin.com/jobs/view/4470982992",
            "/jobs-guest/jobs/api/jobPosting/4470982992",
        ),
    ],
)
def test_linkedin_uses_public_guest_detail(
    url, path, autofill_request, mock_fetch_network
) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / "linkedin_guest.html"
    ).read_bytes()
    _, requests = mock_fetch_network(
        lambda _: httpx.Response(
            200, headers={"content-type": "text/html"}, stream=RecordingStream(document)
        )
    )
    response = autofill_request(url)
    assert response.status_code == 200
    assert requests[0].url.path == path
    assert requests[0].headers["host"] == "www.linkedin.com"
    assert response.json()["fields"]["company_name"] == "LinkedIn"


def test_workday_fetches_public_job_data(autofill_request, mock_fetch_network) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / "workday_cxs.json"
    ).read_bytes()
    _, requests = mock_fetch_network(
        lambda _: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            stream=RecordingStream(document),
        )
    )
    response = autofill_request(
        "https://maple.wd1.myworkdayjobs.com/en-US/External/job/Austin/Systems-Software-Engineer_JR12345"
    )
    assert response.status_code == 200
    assert (
        requests[0].url.path
        == "/wday/cxs/maple/External/job/Austin/Systems-Software-Engineer_JR12345"
    )
    assert response.json()["source"] == "workday"
    assert response.json()["fields"]["company_name"] == "Maple Systems"
    assert response.json()["fields"]["location"] == "Austin, TX; Seattle, WA"
    assert response.json()["fields"]["work_arrangement"] == "hybrid"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.indeed.com/jobs?q=engineer&vjk=0123456789abcdef",
        "https://www.indeed.com/rc/clk?jk=0123456789abcdef&from=test",
    ],
)
def test_indeed_selected_job_links_fetch_the_detail(
    url, autofill_request, mock_fetch_network
) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / "indeed_detail.html"
    ).read_bytes()
    _, requests = mock_fetch_network(
        lambda _: httpx.Response(
            200, headers={"content-type": "text/html"}, stream=RecordingStream(document)
        )
    )
    response = autofill_request(url)
    assert response.status_code == 200
    assert requests[0].url.path == "/viewjob"
    assert dict(requests[0].url.params) == {"jk": "0123456789abcdef"}
    assert response.json()["fields"]["company_name"] == "Maple Systems"


@pytest.mark.parametrize(
    "url",
    [
        "https://maple.wd1.myworkdayjobs.com/External/job/Austin/Systems-Software-Engineer_JR12345",
        "https://maple.wd1.myworkdayjobs.com/en-US/External/job/Austin/Systems-Software-Engineer_JR12345/apply",
    ],
)
def test_workday_locale_and_application_url_variants(
    url, autofill_request, mock_fetch_network
) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / "workday_cxs.json"
    ).read_bytes()
    _, requests = mock_fetch_network(
        lambda _: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            stream=RecordingStream(document),
        )
    )
    response = autofill_request(url)
    assert response.status_code == 200
    assert (
        requests[0].url.path
        == "/wday/cxs/maple/External/job/Austin/Systems-Software-Engineer_JR12345"
    )


def test_selected_indeed_url_matches_structured_posting_identity() -> None:
    posting = {
        "@type": "JobPosting",
        "url": "https://www.indeed.com/viewjob?jk=0123456789abcdef",
        "title": "Engineer",
        "hiringOrganization": {"name": "Maple Systems"},
    }
    document = '<script type="application/ld+json">' + json.dumps(posting) + "</script>"
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            "https://www.indeed.com/jobs?q=engineer&vjk=0123456789abcdef"
        )
    )
    assert result.fields.company_name == "Maple Systems"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com:8080/jobs/view/4470982992",
        "https://www.indeed.com:8080/viewjob?jk=0123456789abcdef",
        "https://maple.wd1.myworkdayjobs.com:8080/External/job/Austin/Engineer_JR1",
    ],
)
def test_provider_rewrites_do_not_allow_blocked_ports(
    url, autofill_request, mock_fetch_network
) -> None:
    _, requests = mock_fetch_network(lambda _: httpx.Response(200))
    response = autofill_request(url)
    assert response.status_code == 400
    assert not requests


@pytest.mark.parametrize("status", [401, 403, 429])
def test_provider_refusals_are_not_retried(
    status, autofill_request, mock_fetch_network
) -> None:
    _, requests = mock_fetch_network(lambda _: httpx.Response(status))
    response = autofill_request(
        "https://maple.wd1.myworkdayjobs.com/External/job/Austin/Engineer_JR1"
    )
    assert response.status_code == 502
    assert len(requests) == 1


@pytest.mark.parametrize(
    "document",
    [b"not json", b"[]", b'{"similarJobs":[{"title":"Unrelated Engineer"}]}'],
)
def test_invalid_workday_data_does_not_import_recommendations(
    document, autofill_request, mock_fetch_network
) -> None:
    mock_fetch_network(
        lambda _: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            stream=RecordingStream(document),
        )
    )
    response = autofill_request(
        "https://maple.wd1.myworkdayjobs.com/External/job/Austin/Engineer_JR1"
    )
    assert response.status_code == 502


def test_workday_data_obeys_response_size_limit(
    autofill_request, mock_fetch_network
) -> None:
    stream = RecordingStream(b"x" * MAX_FETCH_BYTES, b"x", b"unread")
    mock_fetch_network(
        lambda _: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=stream
        )
    )
    response = autofill_request(
        "https://maple.wd1.myworkdayjobs.com/External/job/Austin/Engineer_JR1"
    )
    assert response.status_code == 413
    assert stream.read_count == 2
    assert stream.closed


def test_workday_redirect_still_blocks_private_addresses(
    autofill_request, mock_fetch_network
) -> None:
    _, requests = mock_fetch_network(
        lambda _: httpx.Response(302, headers={"location": "http://127.0.0.1/private"})
    )
    response = autofill_request(
        "https://maple.wd1.myworkdayjobs.com/External/job/Austin/Engineer_JR1"
    )
    assert response.status_code == 400
    assert len(requests) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://linkedin.com.attacker.test/jobs/view/4470982992",
        "https://indeed.com.attacker.test/viewjob?jk=0123456789abcdef",
        "https://maple.wd1.myworkdayjobs.com.attacker.test/External/job/Austin/Engineer_JR1",
    ],
)
def test_lookalike_hosts_are_not_rewritten(url) -> None:
    assert autofill._posting_fetch_target(url).url == url


@pytest.mark.parametrize(
    "url,document,expected",
    [
        (
            "https://careers.example.test/jobs/1",
            '<title>Engineer at Acme</title><div class="location">Austin, TX</div>',
            {"location": "Austin, TX"},
        ),
        (
            "https://jobs.lever.co/acme/1",
            '<title>Acme - Software Engineer</title><div class="posting-headline">'
            '<h2>Software Engineer</h2><div class="posting-categories">'
            '<span class="location">Austin, TX</span><span>Engineering</span>'
            '<span class="commitment">Full-time</span></div></div>',
            {"location": "Austin, TX", "employment_type": "full_time"},
        ),
        (
            "https://job-boards.greenhouse.io/acme/jobs/1",
            "<title>Job Application for Engineer at Acme</title><h1>Engineer</h1>"
            '<div class="job__location">Austin, TX; London, UK</div>',
            {"location": "Austin, TX; London, UK"},
        ),
    ],
)
def test_autofill_preserves_location_boundaries(url, document, expected) -> None:
    result = asyncio.run(JobPostingAutofillService(lambda _: document).autofill(url))
    fields = result.fields.model_dump(mode="json", exclude_none=True)
    assert {key: fields.get(key) for key in expected} == expected


def test_explicit_contract_and_remote_eligibility_override_description() -> None:
    posting = {
        "@type": "JobPosting",
        "title": "Engineer",
        "employmentType": "CONTRACT",
        "jobLocationType": "TELECOMMUTE",
        "applicantLocationRequirements": {"@type": "Country", "name": "United States"},
        "description": "You will build APIs alongside full-time employees in our hybrid office.",
    }
    document = '<script type="application/ld+json">' + json.dumps(posting) + "</script>"
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.employment_type == "contract"
    assert result.fields.work_arrangement == "remote"
    assert result.fields.location == "United States"


@pytest.mark.parametrize(
    "fixture,url,expected",
    [
        (
            "greenhouse",
            "https://job-boards.greenhouse.io/fern/jobs/1",
            {
                "company_name": "Fern Labs",
                "job_title": "Backend Engineer",
                "location": "Austin, TX; London, UK",
                "work_arrangement": "hybrid",
            },
        ),
        (
            "lever",
            "https://jobs.lever.co/rivet/1",
            {
                "company_name": "Rivet AI",
                "location": "London, UK",
                "employment_type": "contract",
                "work_arrangement": "hybrid",
            },
        ),
        (
            "ashby",
            "https://jobs.ashbyhq.com/canopy/1",
            {
                "company_name": "Canopy Works",
                "location": "United States; Canada",
                "employment_type": "full_time",
                "work_arrangement": "remote",
                "salary_min": "130000",
                "salary_max": "175000",
                "salary_currency": "USD",
                "salary_period": "yearly",
            },
        ),
        (
            "workday",
            "https://maple.wd1.myworkdayjobs.com/jobs/job/1",
            {
                "company_name": "Maple Systems",
                "location": "Austin, TX, US; Seattle, WA, US",
                "employment_type": "full_time",
            },
        ),
        (
            "employer",
            "https://careers.example.test/jobs/1",
            {
                "company_name": "Harbor Tools",
                "location": "Berlin, Germany",
                "employment_type": "contract",
                "work_arrangement": "onsite",
                "salary_min": "70000",
                "salary_max": "90000",
                "salary_currency": "EUR",
                "salary_period": "yearly",
            },
        ),
        (
            "linkedin",
            "https://www.linkedin.com/jobs/view/1",
            {
                "company_name": "Northstar Labs",
                "location": "Denver, CO, US",
                "employment_type": "part_time",
            },
        ),
    ],
)
def test_representative_posting_fixtures(fixture, url, expected) -> None:
    document = (
        Path(__file__).parent / "fixtures" / "job_postings" / f"{fixture}.html"
    ).read_text(encoding="utf-8")
    result = asyncio.run(JobPostingAutofillService(lambda _: document).autofill(url))
    fields = result.fields.model_dump(mode="json", exclude_none=True)
    assert {key: fields.get(key) for key in expected} == expected
    assert fields["job_description"]
    assert "Recommended job" not in fields["job_description"]
    assert not result.warnings


@pytest.mark.parametrize(
    "heading",
    ["Search Jobs - Google Careers", "Sign in", "Just a moment...", "Job not found"],
)
def test_non_posting_pages_do_not_fill_fields(heading) -> None:
    document = f"<title>{heading}</title><h1>{heading}</h1><main>Build your career. Full-time and remote jobs for engineers. Requirements and experience.</main>"
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.model_dump(exclude_none=True) == {}
    assert result.source == "none"
    assert "direct job posting" in " ".join(result.warnings)


def test_selects_current_job_over_richer_recommendation() -> None:
    current = {
        "@type": "JobPosting",
        "url": PUBLIC_URL,
        "title": "Current Engineer",
        "hiringOrganization": {"name": "Current Co"},
    }
    recommendation = {
        "@type": "JobPosting",
        "url": "https://jobs.example.test/other",
        "title": "Other Engineer",
        "hiringOrganization": {"name": "Other Co"},
        "description": "You will build APIs. Requirements include Python experience.",
        "employmentType": "FULL_TIME",
    }
    document = (
        '<script type="application/ld+json">'
        + json.dumps({"@graph": [recommendation, current]})
        + "</script>"
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(
            PUBLIC_URL + "?gh_src=referral"
        )
    )
    assert result.fields.job_title == "Current Engineer"
    assert result.fields.company_name == "Current Co"
    assert result.fields.job_description is None


def test_malformed_script_does_not_discard_valid_posting() -> None:
    document = (
        '<script type="application/ld+json">{broken}</script><script type="application/ld+json">'
        + json.dumps({"@type": "JobPosting", "title": "Valid Engineer"})
        + "</script>"
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.job_title == "Valid Engineer"


def test_ambiguous_jobs_without_an_identity_match_are_not_combined() -> None:
    postings = [
        {"@type": "JobPosting", "title": "Engineer", "jobLocation": {"name": location}}
        for location in ("Austin", "London")
    ]
    document = (
        '<title>Careers</title><script type="application/ld+json">'
        + json.dumps(postings)
        + "</script>"
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.model_dump(exclude_none=True) == {}
    assert "multiple jobs" in " ".join(result.warnings)


def test_duplicate_markup_syntaxes_for_one_job_are_supported() -> None:
    document = (
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "JobPosting",
                "title": "Engineer",
                "hiringOrganization": {"name": "Acme"},
            }
        )
        + '</script><section itemscope itemtype="https://schema.org/JobPosting"><span itemprop="title">Engineer</span></section>'
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.job_title == "Engineer"
    assert result.fields.company_name == "Acme"


def test_remote_eligibility_takes_precedence_over_headquarters() -> None:
    posting = {
        "@type": "JobPosting",
        "title": "Engineer",
        "jobLocationType": "TELECOMMUTE",
        "jobLocation": {"name": "Austin headquarters"},
        "applicantLocationRequirements": {"name": "Canada"},
    }
    document = '<script type="application/ld+json">' + json.dumps(posting) + "</script>"
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.location == "Canada"


def test_structured_locations_keep_complete_entries_within_form_limit() -> None:
    posting = {
        "@type": "JobPosting",
        "title": "Engineer",
        "jobLocation": [
            {"name": "City " + str(index) + " region " * 5} for index in range(12)
        ],
    }
    document = '<script type="application/ld+json">' + json.dumps(posting) + "</script>"
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.location
    assert len(result.fields.location) <= 200
    assert all(
        name.startswith("City ") and name.endswith("region")
        for name in result.fields.location.split("; ")
    )


@pytest.mark.parametrize(
    "salary",
    [
        {
            "currency": "USD",
            "value": {"minValue": 200, "maxValue": 100, "unitText": "YEAR"},
        },
        {"currency": "USD", "value": {"minValue": 100, "maxValue": 200}},
        {
            "currency": "???",
            "value": {"minValue": 100, "maxValue": 200, "unitText": "YEAR"},
        },
        {
            "currency": "USD",
            "value": {"minValue": "NaN", "maxValue": "Infinity", "unitText": "YEAR"},
        },
    ],
)
def test_invalid_or_incomplete_compensation_is_omitted(salary) -> None:
    document = (
        '<script type="application/ld+json">'
        + json.dumps({"@type": "JobPosting", "title": "Engineer", "baseSalary": salary})
        + "</script>"
    )
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert not any(
        key.startswith("salary_") for key in result.fields.model_dump(exclude_none=True)
    )


@pytest.mark.parametrize(
    "salary",
    [
        "Salary: $100k - $120k per year",
        "Salary: USD 100k - 120k",
        "USD 100k - 120k per year; CAD 90k - 100k per year",
    ],
)
def test_ambiguous_html_compensation_is_omitted(salary) -> None:
    document = f'<title>Engineer at Acme</title><div class="salary">{salary}</div>'
    result = asyncio.run(
        JobPostingAutofillService(lambda _: document).autofill(PUBLIC_URL)
    )
    assert result.fields.salary_min is None


@pytest.mark.parametrize(
    "status,phrase",
    [
        (401, "blocked access"),
        (403, "blocked access"),
        (429, "limiting requests"),
        (404, "unavailable"),
        (410, "unavailable"),
    ],
)
def test_fetch_failures_give_actionable_messages(
    status, phrase, autofill_request, mock_fetch_network
) -> None:
    mock_fetch_network(lambda _: httpx.Response(status))
    response = autofill_request()
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "job_posting_fetch_failed"
    assert phrase in response.json()["error"]["message"]
    assert "direct employer URL" in response.json()["error"]["message"]


def test_autofill_extracts_schema_org_job_posting(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "JobPosting",
            "title": "Senior Backend Engineer",
            "description": "<p>Build APIs with Python and PostgreSQL.</p>",
            "employmentType": "FULL_TIME",
            "jobLocationType": "TELECOMMUTE",
            "hiringOrganization": {"name": "Acme Health"},
            "jobLocation": {
              "address": {
                "addressLocality": "Austin",
                "addressRegion": "TX",
                "addressCountry": "US"
              }
            },
            "baseSalary": {
              "currency": "USD",
              "value": {
                "minValue": 110000,
                "maxValue": 140000,
                "unitText": "YEAR"
              }
            }
          }
          </script>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.example.test/backend"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "json_ld"
    assert body["fields"] == {
        "company_name": "Acme Health",
        "job_title": "Senior Backend Engineer",
        "location": "Austin, TX, US",
        "work_arrangement": "remote",
        "employment_type": "full_time",
        "salary_min": "110000",
        "salary_max": "140000",
        "salary_currency": "USD",
        "salary_period": "yearly",
        "job_description": "Build APIs with Python and PostgreSQL.",
    }
    assert body["warnings"] == []


def test_autofill_extracts_microdata_job_posting(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <body itemscope itemtype="https://schema.org/JobPosting">
            <h1 itemprop="title">Operations Manager</h1>
            <div itemprop="hiringOrganization" itemscope itemtype="https://schema.org/Organization">
              <span itemprop="name">Maple Systems</span>
            </div>
            <div itemprop="jobLocation" itemscope itemtype="https://schema.org/Place">
              <div itemprop="address" itemscope itemtype="https://schema.org/PostalAddress">
                <span itemprop="addressLocality">Chicago</span>
                <span itemprop="addressRegion">IL</span>
                <span itemprop="addressCountry">US</span>
              </div>
            </div>
            <meta itemprop="employmentType" content="FULL_TIME" />
            <section itemprop="description">
              <p>Responsibilities include managing fulfillment workflows and improving
              vendor operations across multiple teams.</p>
            </section>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.example.test/ops"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "json_ld"
    assert body["fields"]["company_name"] == "Maple Systems"
    assert body["fields"]["job_title"] == "Operations Manager"
    assert body["fields"]["location"] == "Chicago, IL, US"
    assert body["fields"]["employment_type"] == "full_time"
    assert "Responsibilities include managing" in body["fields"]["job_description"]


def test_autofill_uses_html_metadata_when_structured_data_is_missing(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head>
            <meta property="og:title" content="Product Designer at Northstar Labs" />
            <meta property="og:site_name" content="Northstar Labs" />
            <meta name="description" content="Hybrid contract role in Denver, CO." />
          </head>
          <body>
            <h1>Product Designer</h1>
            <main>Hybrid contract role in Denver, CO. Portfolio required.</main>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.example.test/designer"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "html"
    assert body["fields"]["company_name"] == "Northstar Labs"
    assert body["fields"]["job_title"] == "Product Designer"
    assert body["fields"]["work_arrangement"] == "hybrid"
    assert body["fields"]["employment_type"] == "contract"
    assert "job_description" not in body["fields"]


def test_autofill_extracts_greenhouse_page_with_high_confidence(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head><title>Job Application for Platform Engineer at Fern Labs</title></head>
          <body>
            <h1>Platform Engineer</h1>
            <div class="company-name">Fern Labs</div>
            <div class="location">New York, NY</div>
            <div id="content">
              <p>About the role</p>
              <p>Build reliable Python services and internal tooling.</p>
              <p>Responsibilities include API design, testing, and operations.</p>
            </div>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://boards.greenhouse.io/fernlabs/jobs/123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "greenhouse"
    assert body["fields"]["company_name"] == "Fern Labs"
    assert body["fields"]["job_title"] == "Platform Engineer"
    assert body["fields"]["location"] == "New York, NY"
    assert "Build reliable Python services" in body["fields"]["job_description"]
    assert body["field_sources"]["job_title"] == "ats"


def test_autofill_extracts_lever_page_without_reversing_company_and_title(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head><title>Rivet AI - Machine Learning Engineer</title></head>
          <body>
            <div class="posting-headline">
              <h2>Machine Learning Engineer</h2>
              <div class="posting-categories">
                <span>San Francisco, CA</span>
                <span>Engineering</span>
                <span>Full-time</span>
              </div>
            </div>
            <div class="main-header-logo"><img alt="Rivet AI"></div>
            <div data-qa="job-description">
              We build production ML systems for healthcare teams. This role owns APIs,
              model evaluation, and deployment workflows.
            </div>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.lever.co/rivetai/abc"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "lever"
    assert body["fields"]["company_name"] == "Rivet AI"
    assert body["fields"]["job_title"] == "Machine Learning Engineer"
    assert body["fields"]["employment_type"] == "full_time"


def test_autofill_extracts_ashby_page_from_embedded_job_data(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <body>
            <script id="__NEXT_DATA__" type="application/json">
            {
              "props": {
                "pageProps": {
                  "jobPosting": {
                    "title": "Frontend Engineer",
                    "companyName": "Canopy Works",
                    "locationName": "Remote - US",
                    "employmentType": "Full-time",
                    "descriptionHtml": "<p>Own React workflows and product polish across the app.</p>"
                  }
                }
              }
            }
            </script>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.ashbyhq.com/canopy/123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "ashby"
    assert body["fields"]["company_name"] == "Canopy Works"
    assert body["fields"]["job_title"] == "Frontend Engineer"
    assert body["fields"]["work_arrangement"] == "remote"


def test_autofill_uses_main_content_fallback_for_generic_company_page(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head>
            <title>Backend Developer at Harbor Tools</title>
          </head>
          <body>
            <nav>Careers Home Search Open Roles</nav>
            <main>
              <h1>Backend Developer</h1>
              <p>About the role</p>
              <p>You will develop APIs, improve PostgreSQL workflows, and build
              reliable integrations for customer operations teams.</p>
              <p>Requirements include Python experience, testing habits, and strong
              collaboration skills.</p>
            </main>
          </body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://harbortools.example.test/jobs/backend"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "html"
    assert body["fields"]["company_name"] == "Harbor Tools"
    assert body["fields"]["job_title"] == "Backend Developer"
    assert "You will develop APIs" in body["fields"]["job_description"]


def test_autofill_workday_best_effort_warns_when_page_is_javascript_shell(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head><title>Careers</title></head>
          <body><div id="root"></div><script src="/wday/app.js"></script></body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://acme.wd1.myworkdayjobs.com/jobs/job/123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "workday"
    assert body["fields"] == {}
    assert "Workday" in " ".join(body["warnings"])


def test_autofill_ignores_job_board_site_name_and_short_meta_description(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(
        lambda _url: (
            """
        <html>
          <head>
            <meta property="og:title" content="Data Analyst - LinkedIn" />
            <meta property="og:site_name" content="LinkedIn" />
            <meta name="description" content="View this job on LinkedIn." />
          </head>
          <body><h1>Data Analyst</h1></body>
        </html>
        """
        )
    )

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://www.linkedin.com/jobs/view/123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["fields"].get("job_title") == "Data Analyst"
    assert "company_name" not in body["fields"]
    assert "job_description" not in body["fields"]


def test_autofill_rejects_localhost_before_fetching(
    api_client, active_member, shared_workspace
) -> None:
    called = False

    def fetcher(_url: str) -> str:
        nonlocal called
        called = True
        return "<html></html>"

    _install_fetcher(fetcher)

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "http://127.0.0.1:8000/internal"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "job_posting_url_not_allowed"
    assert called is False


def test_autofill_requires_workspace_access(
    api_client, database_session, shared_workspace
) -> None:
    outsider = User(email="outsider@example.test", display_name="Outsider")
    database_session.add(outsider)
    database_session.flush()

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(outsider.id)},
        json={"job_posting_url": "https://jobs.example.test/backend"},
    )

    assert response.status_code == 403


def test_autofill_does_not_create_an_application(
    api_client, active_member, shared_workspace
) -> None:
    _install_fetcher(lambda _url: "<html><h1>Backend Engineer</h1></html>")

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": "https://jobs.example.test/backend-empty"},
    )

    assert response.status_code == 200

    list_response = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers={"X-User-Id": str(active_member.id)},
    )
    assert list_response.status_code == 200
    assert list_response.json()["items"] == []


class RecordingStream(httpx.AsyncByteStream):
    """Expose streamed bytes/close behavior so limits are checked before full buffering."""

    def __init__(self, *chunks: bytes) -> None:
        self.chunks = chunks
        self.read_count = 0
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            self.read_count += 1
            yield chunk

    async def aclose(self) -> None:
        self.closed = True


@pytest.fixture
def mock_fetch_network(monkeypatch):
    def install(
        handler: Callable[[httpx.Request], httpx.Response],
        resolve: Callable[[str], list[str]] | None = None,
    ) -> tuple[list[str], list[httpx.Request]]:
        lookups: list[str] = []
        requests: list[httpx.Request] = []

        def getaddrinfo(
            host: str, port: int, _family: int, type: int, _proto: int, _flags: int
        ) -> list[tuple]:
            lookups.append(host)
            addresses = resolve(host) if resolve is not None else [PUBLIC_IP]
            return [
                (socket.AF_INET6, type, socket.IPPROTO_TCP, "", (address, port, 0, 0))
                if ipaddress.ip_address(address).version == 6
                else (socket.AF_INET, type, socket.IPPROTO_TCP, "", (address, port))
                for address in addresses
            ]

        async def send(_transport: object, request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return handler(request)

        monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
        monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
        return lookups, requests

    return install


@pytest.fixture
def autofill_request(api_client, active_member, shared_workspace):
    def post(url: str = PUBLIC_URL) -> httpx.Response:
        return api_client.post(
            f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
            headers={"X-User-Id": str(active_member.id)},
            json={"job_posting_url": url},
        )

    return post


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "169.254.169.254", "10.0.0.1", "100.64.0.1", "redirect.example.test"],
)
def test_autofill_blocks_private_redirect_before_connecting(
    host, autofill_request, mock_fetch_network
) -> None:
    redirect_body = RecordingStream(b"unused")
    lookups, requests = mock_fetch_network(
        lambda _request: httpx.Response(
            302, headers={"location": f"http://{host}/internal"}, stream=redirect_body
        ),
        lambda name: ["10.0.0.1"] if name == "redirect.example.test" else [PUBLIC_IP],
    )

    response = autofill_request()

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "job_posting_url_not_allowed"
    assert lookups[0] == "jobs.example.test"
    assert lookups[1:] == ([host] if host == "redirect.example.test" else [])
    assert [request.url.host for request in requests] == [PUBLIC_IP]
    assert redirect_body.read_count == 0
    assert redirect_body.closed


def test_autofill_pins_connection_against_dns_rebinding(
    autofill_request, mock_fetch_network
) -> None:
    answers = iter([[PUBLIC_IP], ["127.0.0.1"]])
    lookups, requests = mock_fetch_network(
        lambda _request: httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=RecordingStream(b"<html><h1>Backend Engineer</h1></html>"),
        ),
        lambda _host: next(answers),
    )

    assert autofill_request().status_code == 200
    assert lookups == ["jobs.example.test"]
    assert len(requests) == 1
    assert requests[0].url.host == PUBLIC_IP
    assert requests[0].headers["host"] == "jobs.example.test"
    assert requests[0].extensions["sni_hostname"] == "jobs.example.test"


@pytest.mark.parametrize("port", [0, 22, 6379])
def test_autofill_blocks_disallowed_ports(
    port, autofill_request, mock_fetch_network
) -> None:
    lookups, requests = mock_fetch_network(lambda _request: httpx.Response(200))

    response = autofill_request(f"https://jobs.example.test:{port}/opening")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "job_posting_url_not_allowed"
    assert lookups == requests == []


@pytest.mark.parametrize(
    "private_answer",
    [
        "::ffff:127.0.0.1",
        "2002:7f00:1::",
        "2001:0:7f00:0001::ffff:fffe",
        "64:ff9b::7f00:1",
    ],
)
def test_autofill_blocks_mixed_dns_answers_with_embedded_private_addresses(
    private_answer, autofill_request, mock_fetch_network
) -> None:
    _, requests = mock_fetch_network(
        lambda _request: httpx.Response(200), lambda _host: [PUBLIC_IP, private_answer]
    )

    response = autofill_request()

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "job_posting_url_not_allowed"
    assert requests == []


@pytest.mark.parametrize(
    ("encoding", "encode"),
    [("identity", bytes), ("gzip", gzip.compress), ("deflate", zlib.compress)],
)
def test_autofill_aborts_oversize_body_mid_stream(
    encoding, encode, autofill_request, mock_fetch_network
) -> None:
    body = b"x" * (MAX_FETCH_BYTES + 1)
    encoded = encode(body)
    halfway = len(encoded) // 2
    stream = RecordingStream(encoded[:halfway], encoded[halfway:], b"unused")
    mock_fetch_network(
        lambda _request: httpx.Response(
            200,
            headers={"content-type": "text/html", "content-encoding": encoding},
            stream=stream,
        )
    )

    response = autofill_request()

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "job_posting_response_too_large"
    assert stream.read_count == 2
    assert stream.closed


@pytest.mark.parametrize(
    ("headers", "status", "code"),
    [
        ({}, 415, "job_posting_content_type_unsupported"),
        (
            {"content-type": "text/html-extra"},
            415,
            "job_posting_content_type_unsupported",
        ),
        (
            {"content-type": "text/html", "content-length": str(MAX_FETCH_BYTES + 1)},
            413,
            "job_posting_response_too_large",
        ),
    ],
)
def test_autofill_rejects_bad_headers_before_reading_body(
    headers, status, code, autofill_request, mock_fetch_network
) -> None:
    stream = RecordingStream(b"unused")
    mock_fetch_network(
        lambda _request: httpx.Response(200, headers=headers, stream=stream)
    )

    response = autofill_request()

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert stream.read_count == 0
    assert stream.closed


@pytest.mark.parametrize(
    ("encoding", "encode"),
    [
        ("gzip", lambda body: gzip.compress(body) + gzip.compress(b"")),
        ("deflate", zlib.compress),
        ("deflate", lambda body: zlib.compress(body, wbits=-zlib.MAX_WBITS)),
    ],
)
def test_autofill_resolves_public_redirects_against_the_original_origin(
    encoding, encode, autofill_request, mock_fetch_network
) -> None:
    document = b"<html><h1>Backend Engineer</h1></html>"
    encoded = encode(document)
    responses = iter(
        [
            httpx.Response(302, headers={"location": "../new"}),
            httpx.Response(
                307, headers={"location": "https://careers.example.test/new"}
            ),
            httpx.Response(
                200,
                headers={
                    "content-type": "application/xhtml+xml; charset=UTF-8",
                    "content-encoding": encoding,
                },
                stream=RecordingStream(encoded[:1], encoded[1:]),
            ),
        ]
    )
    lookups, requests = mock_fetch_network(
        lambda _request: next(responses),
        lambda host: (
            [OTHER_PUBLIC_IP] if host == "careers.example.test" else [PUBLIC_IP]
        ),
    )

    response = autofill_request()

    assert response.status_code == 200
    assert response.json()["fields"]["job_title"] == "Backend Engineer"
    assert lookups == ["jobs.example.test", "jobs.example.test", "careers.example.test"]
    assert [request.url.host for request in requests] == [
        PUBLIC_IP,
        PUBLIC_IP,
        OTHER_PUBLIC_IP,
    ]
    assert [request.url.path for request in requests] == [
        "/openings/old",
        "/new",
        "/new",
    ]
    assert [request.extensions["sni_hostname"] for request in requests] == lookups


def test_autofill_limits_redirects_to_three(
    autofill_request, mock_fetch_network
) -> None:
    _, requests = mock_fetch_network(
        lambda _request: httpx.Response(302, headers={"location": "/another"})
    )

    response = autofill_request()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "job_posting_fetch_failed"
    assert len(requests) == 4


def test_autofill_deadline_is_shared_across_redirects_and_body(
    monkeypatch, autofill_request, mock_fetch_network
) -> None:
    scopes: list[asyncio.Timeout] = []
    timeout = asyncio.timeout

    def record_timeout(delay: float | None) -> asyncio.Timeout:
        scope = timeout(delay)
        if delay == autofill.FETCH_TIMEOUT_SECONDS:
            scopes.append(scope)
        return scope

    class SlowStream(RecordingStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            assert scopes[0].when() == hop_deadlines[0] == hop_deadlines[1]
            scopes[0].reschedule(asyncio.get_running_loop().time())
            await asyncio.sleep(0)
            yield b"<html></html>"

    stream = SlowStream()
    monkeypatch.setattr(asyncio, "timeout", record_timeout)
    responses = iter(
        [
            httpx.Response(302, headers={"location": "/another"}),
            httpx.Response(200, headers={"content-type": "text/html"}, stream=stream),
        ]
    )
    hop_deadlines: list[float | None] = []

    def send(_request: httpx.Request) -> httpx.Response:
        hop_deadlines.append(scopes[0].when())
        return next(responses)

    _, requests = mock_fetch_network(send)

    response = autofill_request()

    assert response.status_code == 504
    assert response.json()["error"]["code"] == "job_posting_fetch_timeout"
    assert len(requests) == 2
    assert len(scopes) == 1
    assert stream.closed
