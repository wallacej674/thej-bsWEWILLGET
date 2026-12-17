"""The job boards ApplyHuddle starts with: the 14 boards from Resume Skill Builder that
still answered on 2026-12-15 (about 3,700 open postings). See
docs/job-discovery/resume-skill-builder-notes.md."""

from __future__ import annotations

from app.core.enums import JobBoardProvider

GREENHOUSE = JobBoardProvider.GREENHOUSE
LEVER = JobBoardProvider.LEVER

# (provider, board token, company name)
SEED_BOARDS: tuple[tuple[JobBoardProvider, str, str], ...] = (
    (GREENHOUSE, "airbnb", "Airbnb"),
    (GREENHOUSE, "cloudflare", "Cloudflare"),
    (GREENHOUSE, "coreweave", "CoreWeave"),
    (GREENHOUSE, "databricks", "Databricks"),
    (GREENHOUSE, "datadog", "Datadog"),
    (GREENHOUSE, "instacart", "Instacart"),
    (GREENHOUSE, "ixllearning", "IXL Learning"),
    (GREENHOUSE, "mixpanel", "Mixpanel"),
    (GREENHOUSE, "nuro", "Nuro"),
    (GREENHOUSE, "roblox", "Roblox"),
    (GREENHOUSE, "stripe", "Stripe"),
    (GREENHOUSE, "twilio", "Twilio"),
    (GREENHOUSE, "twitch", "Twitch"),
    (LEVER, "conversica", "Conversica"),
)
