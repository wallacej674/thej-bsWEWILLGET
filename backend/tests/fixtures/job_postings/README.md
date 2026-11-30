# Job-posting samples

These raw HTML/JSON files are deterministic extraction inputs for
[`test_job_posting_autofill.py`](../../test_job_posting_autofill.py). They preserve
provider markup and edge cases without contacting a live job board. Read the
test assertions to see which fields must be filled, omitted, or reviewed.

| File | Why it is here |
| --- | --- |
| `affirm_regional_salary.html` | Distinct regional pay ranges and experience wording that must not turn the current role into an internship. |
| `ashby.html` | Embedded Ashby job data and its surrounding page. |
| `employer.html` | Generic employer content when provider-specific selectors are unavailable. |
| `greenhouse.html` | Greenhouse job title, company, locations, description, and compensation structure. |
| `indeed_detail.html` | Selected Indeed job detail rather than unrelated search recommendations. |
| `lever.html` | Lever company/title orientation and posting categories. |
| `linkedin.html` | LinkedIn public posting identity and page structure. |
| `linkedin_guest.html` | Public guest-detail response used by the safe LinkedIn fetch rewrite. |
| `workday.html` | Workday HTML/job-shell behavior and extraction warnings. |
| `workday_cxs.json` | Public Workday job-data response converted to an inert structured document. |

Keep sample bytes faithful to the parsing case. An explanatory comment inserted
into an HTML script or JSON object can change what the parser sees; document the
case here or in the test instead. Do not add downloaded credentials, session
cookies, applicant information, or an entire unrelated employer website.

`test_job_posting_llm.py` also builds small source documents and model responses
inline so evidence IDs and deliberate invalid facts can be controlled precisely.
Network transport tests use fake responses/streams separately from these samples:
parsing correct HTML does not establish redirect, address, size, or timeout safety.
