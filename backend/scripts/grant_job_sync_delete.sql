-- Let the production job board sync delete long-closed postings (ADR 0009).
-- Run once with psql using the direct production neondb_owner maintenance login,
-- before deploying the release that deletes them. Safe to run again.
\set ON_ERROR_STOP on

BEGIN;

DO $preflight$
BEGIN
    IF current_database() <> 'neondb' OR session_user <> 'neondb_owner'
        OR current_user <> 'neondb_owner' THEN
        RAISE EXCEPTION 'Use the direct production maintenance login';
    END IF;
END $preflight$;

SET LOCAL ROLE applytogether_migrator;
-- Postings only. Their AI readings and résumé matches go through foreign keys, so the
-- sync still can't read or delete those tables itself.
GRANT DELETE ON public.job_postings TO applytogether_job_sync;

COMMIT;
