#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -z ${DOCKER_HOST:-} || $DOCKER_HOST == unix://* ]]
[[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') == unix://* ]]
project="platform-metrics-$(date +%s)-$$"
export LAB_DB_PASSWORD=$(openssl rand -hex 24)
export LAB_EXPORTER_PASSWORD=$(openssl rand -hex 24)
export LAB_GRAFANA_PASSWORD=$(openssl rand -hex 24)
d(){ docker compose -p "$project" -f compose.yaml "$@"; }
trap 'd down -v >/dev/null 2>&1 || true; unset LAB_DB_PASSWORD LAB_EXPORTER_PASSWORD LAB_GRAFANA_PASSWORD' EXIT
d up -d --build api db node-exporter prometheus grafana
for _ in $(seq 1 60); do if d exec -T db pg_isready -h 127.0.0.1 -U lab -d lab >/dev/null 2>&1; then break; fi; sleep 1; done
d exec -T db pg_isready -h 127.0.0.1 -U lab -d lab >/dev/null
d exec -T db bash -s < init-monitor.sh
d up -d postgres-exporter
d run --rm -T --no-deps probe python /verify.py
role=$(d exec -T db psql -U lab -d lab -Atc "select rolname from pg_roles where rolname='metrics' and not rolsuper and not rolcreaterole;")
test "$role" = metrics
if d exec -T db sh -c 'PGPASSWORD="$LAB_EXPORTER_PASSWORD" psql -h 127.0.0.1 -U metrics -d lab -v ON_ERROR_STOP=1 -c "INSERT INTO synthetic_record VALUES (2)"' >/dev/null 2>&1; then echo 'Monitoring role unexpectedly wrote data' >&2; exit 1; fi
echo 'PASS: PostgreSQL exporter used a non-superuser monitoring role; application write denied'
