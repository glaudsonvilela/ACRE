#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
source ambiente_metis.sh
[[ -x "$METIS_PYTHON" ]] || { echo 'Execute preparar_st040.sh primeiro.' >&2; exit 2; }
exec "$METIS_PYTHON" treinar_metis.py "$@"
