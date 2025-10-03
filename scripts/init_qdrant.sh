#!/usr/bin/env bash
set -euo pipefail

COLLECTION="${QDRANT_COLLECTION:-pk_chunks}"
HOST="${QDRANT_HOST:-qdrant}"
PORT="${QDRANT_PORT:-6333}"
DIM="${QDRANT_DIM:-1536}"

payload=$(cat <<JSON
{
  "name": "${COLLECTION}",
  "vectors": {
    "size": ${DIM},
    "distance": "Cosine"
  },
  "on_disk_payload": true
}
JSON
)

curl -sS -X PUT \
  "http://${HOST}:${PORT}/collections/${COLLECTION}" \
  -H "Content-Type: application/json" \
  -d "${payload}" | jq '.'
