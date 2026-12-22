-- Local PostgreSQL initialization script for Nexora
-- Runs once automatically when the Postgres Docker volume is first created.
-- Enables pgvector and creates a restricted, non-superuser application role
-- so PostgreSQL Row-Level Security (RLS) is enforced from day one.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Separate the database schema owner (nexora_owner, used by Alembic) from
-- the application runtime role (nexora_app, non-superuser, NO BYPASSRLS).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexora_app') THEN
        CREATE ROLE nexora_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION
            NOBYPASSRLS
            PASSWORD 'change-me-local-app-password';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE nexora TO nexora_app;
GRANT USAGE ON SCHEMA public TO nexora_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nexora_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO nexora_app;
