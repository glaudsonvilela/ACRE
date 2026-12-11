#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
ROOT="$BASE/R10-DISCOVERY"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$ROOT" && "$(realpath "$SSD")" == "$SSD" ]] || { echo "Instale em $ROOT" >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || { echo 'SSD Sherlock ausente; sem fallback' >&2; exit 2; }
sha256sum --check --quiet R10_SHA256SUMS
PY="$BASE/R6/.venv-metis/bin/python"
METIS="$BASE/R8-COGNITION/treinamento/fundacao/foundation_r8.pt"
MEDUZA="$BASE/R8-MEDUZA/treinamento/full/foundation_meduza.pt"
[[ -x "$PY" && "$(realpath "$BASE/R6/.venv-metis")" == "$BASE/R6/.venv-metis" && "$(stat -c %d "$BASE/R6/.venv-metis")" == "$(stat -c %d "$SSD")" ]] || { echo 'Ambiente R6 ausente/incompatível' >&2;exit 2; }
for p in treinamento runs; do
  if [[ -L "$p" ]] || { [[ -d "$p" ]] && [[ -n "$(find "$p" -type l -print -quit)" ]]; }; then echo 'Link simbólico não permitido nos resultados'; exit 2; fi
done
python3 -B - <<'PY'
from metis_storage import confined,PROJECT
for rel in ('treinamento','treinamento/tmp','treinamento/cache','runs'):
    p=PROJECT/rel
    if p.resolve()!=p:raise SystemExit('Caminho redirecionado: '+str(p))
    confined(p,10);p.mkdir(parents=True,exist_ok=True)
PY
export TMPDIR="$ROOT/treinamento/tmp" TMP="$ROOT/treinamento/tmp" TEMP="$ROOT/treinamento/tmp"
export XDG_CACHE_HOME="$ROOT/treinamento/cache/xdg" TORCH_HOME="$ROOT/treinamento/cache/torch" HF_HOME="$ROOT/treinamento/cache/hf" PIP_CACHE_DIR="$ROOT/treinamento/cache/pip" PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=4 OMP_NUM_THREADS=4 PYTHONUNBUFFERED=1
exec 9>treinamento/launcher.lock
flock -n 9 || { echo 'Outra execução R10 ativa'; exit 2; }
common=(--discovery --episteme --nursery-turns 12 --birth-spacing 8 --poverty-floor .10 --poverty-grace 12 --min-retained 1 --async-engine --metis-per-tick 2 --metis-tick-seconds .75 --memory-efficient --agora-full --agora-arm E --initial-credits 100 --credit-cap 200 --credit-grant 0 --neat --metis-model "$METIS" --meduza-model "$MEDUZA" --hermes-model "$ROOT/weights/hermes.pt" --rpm 4 --api-workers 1 --conditions full --seed 42 --test-sets 1 --port 8056 --evaluation-reserve .20 --evaluation-seed 839327 --metis-eval-seed 9690041 --scientific-credit-pool 8000 --review-credit-reward .02 --review-share .30 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 --max-helpers 2 --metis-threads 4 --checkpoint 120 --publish-every 1)
stamp="$(date +%Y%m%d-%H%M%S)-$$"
mode="${1:-check}"
if (( $# )); then shift; fi
case "$mode" in
 check)
   findmnt -n -o SOURCE,FSTYPE,SIZE,AVAIL,TARGET --target "$SSD"
   "$PY" -B verify_r10.py
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime test_r93_episteme test_r931_science test_r10
   ;;
 atlas) "$PY" -B atlas_r10.py inventory "$@" ;;
 acquire) "$PY" -B atlas_r10.py acquire "$@" ;;
 catalog) "$PY" -B atlas_r10.py catalog "$@" ;;
 train) "$PY" -B daedalus_r10.py train "$@" ;;
 bench) "$PY" -B daedalus_r10.py bench "$@" ;;
 preview) "$PY" -B preview_r931.py ;;
 pilot)
   "$PY" -B verify_r10.py
   OUT="$ROOT/runs/pilot-$stamp"
   echo 'PILOTO R10: 12 fundadoras / máximo 16; até 60 ciclos; dados sintéticos; 4 consultas MOCK; nenhum acesso à NVIDIA. DAEDALUS ainda separado.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 12 --max-population 16 --lab-slots 16 --backtests-per-tick 256 --synthetic --market-days 30 --ticks 60 --minutes 12 --project-turns 120 --career-turns 600 --selection-min-turns 8 --parent-min-credits 6 --api-calls 4 --mock-api --token-budget 150000 --metis-every 32 --metis-steps 160 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 120 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --output "$OUT" --no-panel
   ;;
 export) "$PY" -B export_r10.py ;;
 live|preflight) echo 'R10.0 é etapa experimental; campanha real bloqueada. O R9.3.1 permanece independente.' >&2;exit 2;;
 *) echo 'Uso: bash executar_r10.sh {check|atlas|acquire|catalog|train|bench|preview|pilot|export}' >&2;exit 2;;
esac
