#!/usr/bin/env bash
# Respaldo de PostgreSQL, MongoDB y MinIO en backups/<fecha>/
set -euo pipefail
cd "$(dirname "$0")/.."
source .env
DEST="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DEST"
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > "$DEST/simulif.dump"
docker compose exec -T mongo mongodump --quiet --archive -u "$MONGO_USER" -p "$MONGO_PASSWORD" \
  --authenticationDatabase admin --db licencias_nosql > "$DEST/licencias_nosql.archive"
docker compose run --rm -v "$(realpath "$DEST")":/backup --entrypoint /bin/sh minio-init -c \
  "mc alias set local http://minio:9000 $MINIO_ROOT_USER $MINIO_ROOT_PASSWORD >/dev/null && mc mirror --quiet local /backup/minio"
echo "Respaldo listo en $DEST"
