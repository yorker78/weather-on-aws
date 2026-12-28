#!/bin/bash
# Starts or updates the API and website. The hourly job runs this after pulling main.
set -eu
cd /opt/weather
env=/data/weather.env

if ! grep -q '^API_DB_PASS=' "$env"; then
  {
    echo API_DB_USER=weather_api
    echo "API_DB_PASS=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"
    echo CADDY_DATA_DIR=/data/caddy
    echo SITE_ADDRESS=weather.billyyork.com
  } >> "$env"
fi
set -a
. "$env"
set +a

docker compose --env-file "$env" up -d --wait db
docker compose --env-file "$env" exec -T -e API_DB_PASS db \
  psql -q -U "$DB_USER" -d weather -v ON_ERROR_STOP=1 < deploy/api_role.sql
docker compose --env-file "$env" up -d --build api caddy
docker image prune -f
