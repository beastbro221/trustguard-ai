#!/bin/bash
# script/backup.sh — Automated PostgreSQL backup to S3.
#
# Compresses the database dump and uploads to an encrypted S3 bucket.
# S3 lifecycle policy handles the 30-day retention.
#
# Usage:
#   ./backup.sh                    # One-off backup
#   cron: 0 2 * * * /scripts/backup.sh  # Daily at 2 AM
#
# Required env vars:
#   DATABASE_URL, BACKUP_BUCKET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY

set -euo pipefail

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
FILENAME="trustguard_backup_${TIMESTAMP}.sql.gz"
TMP_FILE="/tmp/${FILENAME}"

echo "╔══════════════════════════════════════════════╗"
echo "║  TrustGuard AI — Database Backup             ║"
echo "╚══════════════════════════════════════════════╝"
echo ""
echo "  Timestamp:  ${TIMESTAMP}"
echo "  Filename:   ${FILENAME}"

# ── Extract connection info from DATABASE_URL ─────────────────────────────
# Format: postgresql://user:pass@host:port/dbname
DB_URL="${DATABASE_URL:-postgresql://trustguard_user:trustguard_pass@postgres:5432/trustguard_db}"

# Parse the URL (strip the driver prefix)
DB_URL_CLEAN=$(echo "$DB_URL" | sed 's/postgresql+psycopg:\/\//postgresql:\/\//')

echo "  Database:   ${DB_URL_CLEAN%%@*}@***"

# ── 1. Dump and compress ─────────────────────────────────────────────────
echo ""
echo "  [1/3] Dumping database..."
pg_dump "$DB_URL_CLEAN" | gzip -9 > "$TMP_FILE"

FILE_SIZE=$(du -h "$TMP_FILE" | cut -f1)
echo "  ✓ Dump complete: ${FILE_SIZE}"

# ── 2. Upload to S3 ──────────────────────────────────────────────────────
BUCKET="${BACKUP_BUCKET:-trustguard-backups}"

if [ -n "${AWS_ACCESS_KEY_ID:-}" ]; then
    echo "  [2/3] Uploading to S3: s3://${BUCKET}/db-backups/${FILENAME}"
    aws s3 cp "$TMP_FILE" "s3://${BUCKET}/db-backups/${FILENAME}" \
        --storage-class STANDARD_IA \
        --sse AES256 \
        --quiet
    echo "  ✓ Upload complete"
else
    echo "  [2/3] AWS credentials not set — skipping S3 upload"
    echo "        Backup saved locally: ${TMP_FILE}"
fi

# ── 3. Cleanup ────────────────────────────────────────────────────────────
if [ -n "${AWS_ACCESS_KEY_ID:-}" ]; then
    echo "  [3/3] Cleaning up temp file..."
    rm -f "$TMP_FILE"
    echo "  ✓ Temp file removed"
else
    echo "  [3/3] Keeping local backup: ${TMP_FILE}"
fi

echo ""
echo "  ✓ Backup complete!"
echo ""
