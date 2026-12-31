#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
DB_URL="${DATABASE_URL:?DATABASE_URL must be set}"

mkdir -p "$BACKUP_DIR"
OUT_FILE="${BACKUP_DIR}/lms_backup_${TIMESTAMP}.sql.gz"

echo "Creating PostgreSQL backup at ${OUT_FILE}..."
pg_dump "$DB_URL" | gzip > "$OUT_FILE"
echo "Backup complete: ${OUT_FILE}"
