#!/usr/bin/env bash
# Source from a production launcher only. No fallback path.
set -euo pipefail
R6=/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R6
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$R6" ]] || { echo "Instale R6 em $R6" >&2; exit 2; }
python3 -B metis_storage.py
umask 077
export METIS_STORE="$R6/treinamento"
# Validate before creating directories; reject any redirected path or nested mount.
python3 -B - <<'PY'
from metis_storage import confined,STORE,PROJECT
for p in (STORE,STORE/'cache',STORE/'tmp',PROJECT/'.venv-metis',PROJECT/'runs'):
    confined(p,10)
for p in (STORE/'tmp',STORE/'cache',STORE/'cache'/'pip',STORE/'cache'/'torch',STORE/'cache'/'hf',STORE/'cache'/'pycache',STORE/'cache'/'xdg',STORE/'cache'/'torchinductor',STORE/'cache'/'triton'):
    confined(p);p.mkdir(parents=True,exist_ok=True)
PY
export TMPDIR="$METIS_STORE/tmp" TMP="$METIS_STORE/tmp" TEMP="$METIS_STORE/tmp"
export XDG_CACHE_HOME="$METIS_STORE/cache/xdg" PIP_CACHE_DIR="$METIS_STORE/cache/pip" TORCH_HOME="$METIS_STORE/cache/torch" HF_HOME="$METIS_STORE/cache/hf"
export PYTHONPYCACHEPREFIX="$METIS_STORE/cache/pycache" PYTHONNOUSERSITE=1 PYTHONHASHSEED=42
export TORCHINDUCTOR_CACHE_DIR="$METIS_STORE/cache/torchinductor" TRITON_CACHE_DIR="$METIS_STORE/cache/triton"
export PIP_CONFIG_FILE=/dev/null PIP_REQUIRE_VIRTUALENV=true
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
# Avoid accidentally using an existing environment on the Ubuntu volume.
export METIS_PYTHON="$R6/.venv-metis/bin/python"
