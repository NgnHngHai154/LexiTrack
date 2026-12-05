-- Runs once, the first time the Postgres volume is created
-- (mounted at /docker-entrypoint-initdb.d/init.sql).
-- To re-run it, remove the volume: `make reset-db` (destroys all data).
-- Tables are created by Alembic migrations, not here.

-- Store and compare timestamps in UTC; user timezones are handled in the app.
DO $$
BEGIN
    EXECUTE format('ALTER DATABASE %I SET timezone TO ''UTC''', current_database());
END
$$;

-- Trigram index support for fuzzy vocabulary search (later phase)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Separate database for pytest so tests never touch development data
SELECT 'CREATE DATABASE lexitrack_test'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'lexitrack_test')\gexec

\connect lexitrack_test
ALTER DATABASE lexitrack_test SET timezone TO 'UTC';
CREATE EXTENSION IF NOT EXISTS pg_trgm;