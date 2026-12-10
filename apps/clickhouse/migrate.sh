#!/bin/sh
# Applies schema/*.sql in name order, each once, and records it in
# soc.schema_migrations. Runs in the schema Job with the ClickHouse image.
# Files are idempotent (IF NOT EXISTS), so a rerun after a failure is safe.
set -eu

ch() {
  clickhouse-client --host clickhouse --user admin --password "$CLICKHOUSE_ADMIN_PASSWORD" "$@"
}

until ch --query 'SELECT 1' >/dev/null 2>&1; do
  echo "waiting for clickhouse"
  sleep 3
done

ch --query 'CREATE DATABASE IF NOT EXISTS soc'
ch --query 'CREATE TABLE IF NOT EXISTS soc.schema_migrations
  (version String, applied_at DateTime DEFAULT now())
  ENGINE = MergeTree ORDER BY version'

for file in /schema/*.sql; do
  version="$(basename "$file" .sql)"
  if [ "$(ch --param_v="$version" --query 'SELECT count() FROM soc.schema_migrations WHERE version = {v:String}')" != 0 ]; then
    echo "skip  $version"
    continue
  fi
  ch --multiquery <"$file"
  ch --param_v="$version" --query 'INSERT INTO soc.schema_migrations (version) SELECT {v:String}'
  echo "apply $version"
done
