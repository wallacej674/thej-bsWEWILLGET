# ADR 0011: Monitor production availability outside Vercel

## Status

Accepted. The owner chose the existing GitHub setup at an approximately five-minute
cadence, accepting scheduling delays and public-repository inactivity suspension.

## Context

Deployment and migration alerts report release failures but do not detect outages
after a release succeeds. The website can stop serving its JavaScript, the API or
database can become unavailable, or the frontend's API routing can break later.

## Decision

- Run **Production uptime monitor** on a five-minute GitHub schedule offset from
  the hour, after trusted Vercel production success/promotion events, and manually.
  Use trusted main-branch code with job-scoped issue write permission and no
  application, database, SMTP, or Vercel credentials. Pull requests run tests only.
- Probe the public HTML shell and current same-origin JavaScript entry asset, API
  liveness, database readiness, and the existing frontend API route's expected
  unauthenticated JSON response. Verify status and content, refuse redirects, and
  bound response reads and request duration. Do not execute downloaded JavaScript.
- Retry a failing component after 20 seconds. Two failed attempts create one
  assigned Website or API incident, using the existing GitHub/email delivery from
  ADR 0010. Copy only safe failure codes and public URLs into alerts.
- Keep durable incident state in bot-authored GitHub issues. An unresolved incident
  suppresses subsequent alerts even if someone manually closes it. On recovery,
  post one marked recovery comment, mark durable state recovered, and close the
  issue. Retry interrupted recovery safely by checking the comment marker first.
  Serialize live monitor runs to prevent concurrent incident creation. Isolated
  delivery tests use separate per-run concurrency groups so deployment event bursts
  cannot replace their pending recovery tests or delay real health checks.
- Provide an isolated manual delivery test that simulates Website/API outage and
  recovery using a test-only namespace, without changing production or live state.

## Consequences

No new service account is required, and a Vercel outage does not prevent GitHub from
running checks. GitHub Actions/API and email availability remain dependencies.
Schedules may be delayed or dropped; public-repository schedules are suspended
after 60 days without repository activity. This has no uptime or detection SLA.
Re-enable suspended workflows and run a manual check after maintenance.

Probes validate public availability and entry-asset delivery, not React execution,
authenticated workflows, every static asset, or every API operation. The database
probe executes only SELECT 1. Monitor changes must update the corresponding Node
tests and operational runbook. Hidden incident-state markers and bot issue history
are operational state and must be preserved.
