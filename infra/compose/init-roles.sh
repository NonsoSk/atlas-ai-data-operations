#!/bin/sh
set -eu
ATLAS_REGISTRY_ROLE_PASSWORD=$(cat /run/secrets/registry_app_password)
export ATLAS_REGISTRY_ROLE_PASSWORD
psql -X --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password ATLAS_REGISTRY_ROLE_PASSWORD
CREATE ROLE atlas_registry_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER ROLE atlas_registry_app PASSWORD :'app_password';
CREATE SCHEMA IF NOT EXISTS atlas_registry AUTHORIZATION atlas_registry_owner;
GRANT USAGE ON SCHEMA atlas_registry TO atlas_registry_app;
ALTER DEFAULT PRIVILEGES FOR ROLE atlas_registry_owner IN SCHEMA atlas_registry GRANT SELECT, INSERT ON TABLES TO atlas_registry_app;
SQL
unset ATLAS_REGISTRY_ROLE_PASSWORD
