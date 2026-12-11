#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
ROOT="$BASE/R10-DISCOVERY"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ ! -f r109_modular.py ]] || { echo "R10.9 instalada: utilize executar_r109.sh; live não autorizado" >&2; exit 2; }
[[ "$(pwd -P)" == "$ROOT" && "$(realpath "$SSD")" == "$SSD" ]] || { echo "Instale em $ROOT" >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || { echo 'SSD Sherlock ausente; sem fallback' >&2; exit 2; }
sha256sum --check --quiet R10_SHA256SUMS
PY="$BASE/R6/.venv-metis/bin/python"
METIS="$BASE/R8-COGNITION/treinamento/fundacao/foundation_r8.pt"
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
mode="${1:-check}"
arm="${2:-candidate}"
[[ "$arm" == candidate || "$arm" == baseline ]] || { echo 'Braço inválido'; exit 2; }
common=(--r104 --r105 --r106 --r107 --discovery --episteme --nursery-turns 12 --birth-spacing 4 --poverty-floor .10 --poverty-grace 12 --min-retained 1 --async-engine --metis-per-tick 2 --metis-tick-seconds .75 --memory-efficient --agora-full --agora-arm E --initial-credits 100 --credit-cap 200 --credit-grant 0 --neat --metis-model "$METIS" --meduza-model "$ROOT/olympus_weights/$arm/meduza.pt" --hermes-model "$ROOT/olympus_weights/$arm/hermes.pt" --olympus-arm "$arm" --daedalus-per-tick "${DAEDALUS_PER_TICK:-4}" --rpm 4 --api-workers 1 --conditions full --seed 42 --test-sets 1 --port 8056 --evaluation-reserve .20 --evaluation-seed 839327 --metis-eval-seed 9690041 --scientific-credit-pool 8000 --review-credit-reward .02 --review-share .30 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 --max-helpers 2 --metis-threads 4 --checkpoint 120 --publish-every 1)
stamp="$(date +%Y%m%d-%H%M%S)-$$"
case "$mode" in
 preparar_chaos)
   VENV="$BASE/R106-PRAXIS-FORMACAO/.venv-runtime-r106"
   mkdir -p "$BASE/R106-PRAXIS-FORMACAO" "$BASE/R106-PRAXIS-FORMACAO/cache/huggingface"
   [[ "$(realpath -m "$VENV")" == "$VENV" ]] || { echo 'venv redirecionado';exit 2; }
   export HF_HOME="$BASE/R106-PRAXIS-FORMACAO/cache/huggingface" HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKENIZERS_PARALLELISM=false
   if [[ ! -x "$VENV/bin/python" ]]; then python3 -m venv "$VENV"; fi
   "$VENV/bin/python" -m pip install 'torch>=2.6,<3' --index-url https://download.pytorch.org/whl/cpu
   "$VENV/bin/python" -m pip install 'transformers==4.57.6' 'adapters==1.3.0' 'tokenizers==0.22.2' 'numpy>=1.26,<3' 'huggingface-hub>=0.34,<1'
   "$VENV/bin/python" -B r106_prepare.py --download
   ;;
 check)
   "$PY" -B verify_olympus.py check "$arm" --r104 --r105 --r106 --r107
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime test_r93_episteme test_r931_science test_r10 test_daedalus16 test_olympus_runtime test_r104 test_r105 test_r105_oracle_hotfix test_r106 test_r107 test_r107_world test_r108
   ;;
 preflight)
   "$PY" -B verify_olympus.py check "$arm" --r104 --r105 --r106 --r107
   OUT="$ROOT/runs/r108-preflight-$arm-$stamp"
   echo 'PRE-VALIDACAO: 40/100, até 150 ciclos, MOCK, dados sintéticos. Nenhum acesso à NVIDIA.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 40 --max-population 100 --lab-slots 100 --backtests-per-tick 512 --synthetic --market-days 30 --ticks 150 --minutes 20 --project-turns 120 --career-turns 600 --selection-min-turns 8 --parent-min-credits 6 --api-calls 4 --mock-api --token-budget 600000 --metis-every 32 --metis-steps 320 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 160 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --output "$OUT"
   "$PY" -B verify_olympus.py record "$arm" --r104 --r105 --r106 --r107 --report "$OUT/seed42_full/report.json"
   ;;
 live)
   "$PY" -B verify_olympus.py gate "$arm" --r104 --r105 --r106 --r107
   OUT="$ROOT/runs/r108-live-$arm-$stamp"
   echo 'R10.8 LOGISTIKOS: 60 min de investigação, 15 min reservados ao fechamento. 96 consultas máximas, 4 RPM, paper simulation.'
   echo "RESULTADOS: $OUT"
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 40 --max-population 100 --lab-slots 100 --backtests-per-tick 1024 --market-days 180 --ticks 10000 --minutes 75 --project-turns 120 --career-turns 600 --selection-min-turns 16 --parent-min-credits 6 --api-calls 96 --token-budget "${OLYMPUS_TOKEN_BUDGET:-5000000}" --api-timeout "${OLYMPUS_API_TIMEOUT:-240}" --api-error-limit 3 --metis-every 32 --metis-steps 1600 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 800 --r105-literature --r104-prior "${R105_PRIOR_PATH:-$ROOT/r105_prior_projects.json}" --r104-prior-limit "${R105_PRIOR_LIMIT:-100}" --forecast-live --visual-delay .15 --keep-open --output "$OUT"
   ;;
 *) echo 'Uso: bash executar_r108.sh {preparar_chaos|check|preflight|live} {candidate|baseline}' >&2;exit 2;;
esac
