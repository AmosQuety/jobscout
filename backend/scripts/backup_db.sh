#!/bin/bash
# Daily PostgreSQL backup — add to cron: 0 2 * * * /app/scripts/backup_db.sh
set -e
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR=${BACKUP_DIR:-/backups}
mkdir -p "$BACKUP_DIR"
pg_dump "$DATABASE_URL" | gzip > "$BACKUP_DIR/jobscout_$TIMESTAMP.sql.gz"
# Keep last 14 days
find "$BACKUP_DIR" -name "jobscout_*.sql.gz" -mtime +14 -delete
echo "Backup complete: jobscout_$TIMESTAMP.sql.gz"
