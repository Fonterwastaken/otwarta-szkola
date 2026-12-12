#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=app_password="$SKEDIO_APP_PASSWORD" <<'SQL'
CREATE ROLE skedio LOGIN PASSWORD :'app_password' NOSUPERUSER NOBYPASSRLS;
GRANT CONNECT ON DATABASE skedio TO skedio;
GRANT USAGE, CREATE ON SCHEMA public TO skedio;
SQL
