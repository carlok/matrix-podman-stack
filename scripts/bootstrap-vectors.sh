#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
# shellcheck source=/dev/null
set -a
source .env
set +a
: "${QDRANT_API_KEY:?}"

# shellcheck source=scripts/data_paths.sh
source "$ROOT/scripts/data_paths.sh"
DATA_ROOT="$(data_root "$ROOT")"

python3 "$ROOT/scripts/render_vectors_config.py" \
  --data-root "$DATA_ROOT" \
  --api-key "$QDRANT_API_KEY"

COMPOSE_PROFILES=vectors "$ROOT/scripts/compose_stack.sh" up -d qdrant
ready=0
for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${QDRANT_HTTP_PORT:-16333}/readyz" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" -ne 1 ]]; then
  echo "Qdrant did not become ready; see: podman compose logs qdrant" >&2
  exit 1
fi
echo "Qdrant ready on 127.0.0.1:${QDRANT_HTTP_PORT:-16333}"
