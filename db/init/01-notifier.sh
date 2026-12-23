#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v n_user="$NOTIFIER_DB_USER" -v n_pass="$NOTIFIER_DB_PASSWORD" -v n_db="$NOTIFIER_DB_NAME" <<'SQL'
CREATE ROLE :"n_user" LOGIN PASSWORD :'n_pass';
CREATE DATABASE :"n_db" OWNER :"n_user";
SQL
