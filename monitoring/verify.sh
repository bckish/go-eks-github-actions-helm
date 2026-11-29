#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
project="go-monitoring-$(date +%s)-$$"
d(){ docker compose --project-name "$project" "$@"; }
trap 'd down -v >/dev/null 2>&1 || true' EXIT
d up -d --build api prometheus
d exec -T prometheus promtool check rules /etc/prometheus/rules.yml
d run --rm -T --no-deps probe python /verify.py
