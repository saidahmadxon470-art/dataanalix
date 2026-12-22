#!/bin/sh
# Logical backup of the application's data (an extra copy, on top of Supabase's own backups).
# Needs pg_dump 15 or newer. Usage:
#   BACKUP_DATABASE_URL='postgresql://postgres:...@db.<ref>.supabase.co:5432/postgres?sslmode=require' \
#     sh infrastructure/scripts/backup-db.sh [folder]
# Use the owner's connection for the backup only (the dataanalix_api role cannot read auth).
# The dump holds personal data and password hashes: encrypt it and keep it off the server.
set -eu
: "${BACKUP_DATABASE_URL:?set BACKUP_DATABASE_URL}"
folder="${1:-backups}"
mkdir -p "$folder"
file="$folder/dataanalix-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_dump "$BACKUP_DATABASE_URL" --schema=public --schema=auth --schema=private \
  --no-owner --no-privileges -Fc -f "$file"
echo "wrote $file ($(wc -c < "$file") bytes)"
