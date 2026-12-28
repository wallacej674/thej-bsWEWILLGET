-- Run once with psql using the direct production neondb_owner maintenance login.
-- The password comes from a process environment variable, never an argument/file.
\set ON_ERROR_STOP on
\getenv job_sync_password JOB_SYNC_DB_PASSWORD

BEGIN;

DO $preflight$
BEGIN
    IF current_database() <> 'neondb' OR session_user <> 'neondb_owner'
        OR current_user <> 'neondb_owner' THEN
        RAISE EXCEPTION 'Use the direct production maintenance login';
    END IF;
END $preflight$;

CREATE ROLE applytogether_job_sync LOGIN PASSWORD :'job_sync_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 2;
GRANT CONNECT ON DATABASE neondb TO applytogether_job_sync;
GRANT USAGE ON SCHEMA public TO applytogether_job_sync;

SET LOCAL ROLE applytogether_migrator;
GRANT SELECT, INSERT, UPDATE ON public.job_boards, public.job_postings
    TO applytogether_job_sync;
GRANT DELETE ON public.job_postings TO applytogether_job_sync;
GRANT EXECUTE ON FUNCTION public.applytogether_workspace_actor()
    TO applytogether_job_sync;

COMMIT;

\unset job_sync_password
