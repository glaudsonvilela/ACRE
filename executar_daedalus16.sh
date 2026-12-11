#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
ROOT="$BASE/R10-DISCOVERY"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$ROOT" && "$(realpath "$SSD")" == "$SSD" ]] || { echo "Instale em $ROOT" >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || { echo 'SSD Sherlock ausente; sem fallback' >&2;exit 2; }
sha256sum --check --quiet R10_SHA256SUMS
sha256sum --check --quiet DAEDALUS16_SHA256SUMS
PY="$BASE/R6/.venv-metis/bin/python"
[[ -x "$PY" && "$(realpath "$BASE/R6/.venv-metis")" == "$BASE/R6/.venv-metis" && "$(stat -c %d "$BASE/R6/.venv-metis")" == "$(stat -c %d "$SSD")" ]] || { echo 'Ambiente R6 ausente/incompatível' >&2;exit 2; }
for p in treinamento runs; do
  if [[ -L "$p" ]] || { [[ -d "$p" ]] && [[ -n "$(find "$p" -type l -print -quit)" ]]; }; then echo 'Link simbólico não permitido nos resultados'; exit 2; fi
done
python3 -B - <<'PY'
from metis_storage import confined,PROJECT
for rel in ('treinamento','treinamento/tmp','treinamento/cache','treinamento/daedalus16'):
    p=PROJECT/rel
    if p.resolve()!=p:raise SystemExit('Caminho redirecionado: '+str(p))
    confined(p,10);p.mkdir(parents=True,exist_ok=True)
PY
export TMPDIR="$ROOT/treinamento/tmp" TMP="$ROOT/treinamento/tmp" TEMP="$ROOT/treinamento/tmp"
export XDG_CACHE_HOME="$ROOT/treinamento/cache/xdg" TORCH_HOME="$ROOT/treinamento/cache/torch" HF_HOME="$ROOT/treinamento/cache/hf" PIP_CACHE_DIR="$ROOT/treinamento/cache/pip" PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=4 OMP_NUM_THREADS=4 PYTHONUNBUFFERED=1
exec 9>treinamento/launcher.lock
flock -n 9 || { echo 'Outra execução R10 ativa. Encerre a prévia/treino.';exit 2; }
mode="${1:-check}"
if (( $# )); then shift; fi
case "$mode" in
 check) "$PY" -B -m unittest -v test_daedalus16; "$PY" -B daedalus16.py info ;;
 train|bench)
    awk '/^MemAvailable:/ {if ($2<5*1024*1024) {print "Menos de 5 GiB de RAM disponível; encerre outros programas." > "/dev/stderr";exit 2}}' /proc/meminfo
    "$PY" -B daedalus16.py "$mode" "$@";;
 export) "$PY" -B export_daedalus16.py "$@";;
 *) echo 'Uso: bash executar_daedalus16.sh {check|train|bench|export}' >&2;exit 2;;
esac
