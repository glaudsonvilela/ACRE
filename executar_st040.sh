#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
source ambiente_metis.sh
[[ -x "$METIS_PYTHON" ]] || { echo 'Execute preparar_st040.sh primeiro.' >&2; exit 2; }
exec "$METIS_PYTHON" acre_st040_athena.py --metis-model "$METIS_STORE/fundacao/foundation.pt" --population 40 --max-population 80 --ticks 80 --lab-slots 80 --backtests-per-tick 128 --market-days 90 --test-sets 1 --seed 42 --api-calls 0 --port 8051 --keep-open "$@"
