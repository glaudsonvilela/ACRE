#!/usr/bin/env bash
set -euo pipefail
umask 077
DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$DIR"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
if [[ "${1:-}" != teste ]]; then unset NVIDIA_API_KEY; fi
PY="/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6/.venv-metis/bin/python"
if [[ ! -x "$PY" ]]; then PY="$(command -v python3)"; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
sha256sum --check --quiet SHA256SUMS
exec "$PY" -I -B -u "$DIR/src/principal.py" "$@"
