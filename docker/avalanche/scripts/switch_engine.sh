#!/usr/bin/env bash
# switch_engine.sh NAME: put one of the kept engines live. Each is an image strata-avalanche:NAME and its settings .env.NAME.
#   v0.2.42r        v0.2.42d with the R9700 fast paths opened and windows of 8 (2026-12-26)
#   v0.2.42d        v0.2.42n with the DFlash2 drafter (2026-12-26)
#   v0.2.42n        Strata v0.2.42 with fewer launches (2026-12-26)
#   v0.2.42b        Strata v0.2.42 as first live (2026-12-25 22:01)
#   small-launches  the engine before v0.2.42 (2026-12-25 17:18)
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# = 1 ] && [ -f ".env.$1" ] && docker image inspect "strata-avalanche:$1" >/dev/null || { sed -n '2,7s/^# //p' "$0"; exit 1; }
cp -p .env ".env.replaced-$(date +%Y%m%d-%H%M%S)"
cp -p ".env.$1" .env
docker tag "strata-avalanche:$1" strata-avalanche:local
docker compose up -d strata
