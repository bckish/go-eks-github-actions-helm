#!/usr/bin/env bash
set -euo pipefail
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 --set=monitor_password="$LAB_EXPORTER_PASSWORD" <<'SQL'
CREATE ROLE metrics LOGIN PASSWORD :'monitor_password';
GRANT pg_monitor TO metrics;
CREATE TABLE synthetic_record (id int PRIMARY KEY);
INSERT INTO synthetic_record VALUES (1);
SQL
