-- Run once as neondb_owner, with CI_MIGRATOR_PASSWORD set only in the process.
-- Store the resulting connection URL only in GitHub's Production environment.
\set ON_ERROR_STOP on
\getenv ci_password CI_MIGRATOR_PASSWORD

BEGIN;
DO $preflight$
BEGIN
    IF current_database() <> 'neondb' OR session_user <> 'neondb_owner'
       OR current_user <> 'neondb_owner' THEN
        RAISE EXCEPTION 'Use the direct production maintenance login';
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname='applytogether_ci_migrator') THEN
        RAISE EXCEPTION 'CI migration login already exists; do not rotate implicitly';
    END IF;
END $preflight$;

CREATE ROLE applytogether_ci_migrator LOGIN PASSWORD :'ci_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 2;
GRANT CONNECT ON DATABASE neondb TO applytogether_ci_migrator;
GRANT applytogether_migrator TO applytogether_ci_migrator
    WITH INHERIT FALSE, SET TRUE;
COMMIT;
\unset ci_password
