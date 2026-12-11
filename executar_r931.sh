#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
ROOT="$BASE/R9.3.1-SCIENCE-CINEMATIC"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$ROOT" && "$(realpath "$SSD")" == "$SSD" ]] || { echo "Instale em $ROOT" >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || { echo 'SSD Sherlock ausente; sem fallback' >&2; exit 2; }
sha256sum --check --quiet R931_SHA256SUMS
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
flock -n 9 || { echo 'Outra execução R9 ativa'; exit 2; }
common=(--episteme --nursery-turns 12 --birth-spacing 8 --poverty-floor .10 --poverty-grace 12 --min-retained 1 --async-engine --metis-per-tick 2 --metis-tick-seconds .75 --memory-efficient --agora-full --agora-arm E --initial-credits 100 --credit-cap 200 --credit-grant 0 --neat --metis-model "$METIS" --meduza-model "$MEDUZA" --hermes-model "$ROOT/weights/hermes.pt" --rpm 4 --api-workers 1 --conditions full --seed 42 --test-sets 1 --port 8056 --evaluation-reserve .20 --evaluation-seed 839327 --metis-eval-seed 9690041 --scientific-credit-pool 8000 --review-credit-reward .02 --review-share .30 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 --max-helpers 2 --metis-threads 4 --checkpoint 120 --publish-every 1)
stamp="$(date +%Y%m%d-%H%M%S)-$$"
case "${1:-check}" in preview|preflight|live)
 "$PY" -B - <<'PY2'
import socket
s=socket.socket()
try:s.bind(('127.0.0.1',8056))
except OSError:raise SystemExit('Porta 8056 ocupada. Encerre o outro motor.')
finally:s.close()
PY2
;; esac
case "${1:-check}" in
 preview)
   "$PY" -B preview_r931.py
   ;;
 check)
   findmnt -n -o SOURCE,FSTYPE,SIZE,AVAIL,TARGET --target "$SSD"
   "$PY" -B verify_r93_preflight.py check
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime test_r93_episteme test_r931_science
   ;;
 preflight)
   "$PY" -B verify_r93_preflight.py check
   rm -f -- treinamento/stress50_ok.json
   OUT="$ROOT/runs/stress50-$stamp"
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime test_r93_episteme test_r931_science
   echo 'Diagnóstico: 40 fundadoras, até 50, 150 ciclos, API MOCK, carreira nominal 8 (sem aposentadoria). Não é resultado financeiro.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 40 --max-population 50 --lab-slots 50 --backtests-per-tick 256 --synthetic --market-days 30 --ticks 150 --minutes 60 --project-turns 120 --career-turns 8 --selection-min-turns 8 --parent-min-credits 6 --api-calls 4 --mock-api --token-budget 100000 --metis-every 32 --metis-steps 320 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 160 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --output "$OUT"
   "$PY" -B verify_r93_preflight.py record-stress --report "$OUT/seed42_full/report.json"
   ;;
 live)
   "$PY" -B verify_r93_preflight.py gate
   OUT="$ROOT/runs/live-$stamp"
   echo '40 fundadoras, máximo 50 (inclui berçário), 60 min de pesquisa + 15 min de reserva; até 48 consultas / 4 RPM; BTC paper research, sem ordens reais.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 40 --max-population 50 --lab-slots 50 --backtests-per-tick 512 --market-days 180 --ticks 10000 --minutes 75 --project-turns 120 --career-turns 600 --selection-min-turns 16 --parent-min-credits 6 --api-calls 48 --token-budget 1500000 --api-error-limit 3 --metis-every 32 --metis-steps 1600 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 800 --forecast-live --visual-delay .15 --keep-open --output "$OUT"
   ;;
 *) echo 'Uso: bash executar_r931.sh {check|preview|preflight|live}' >&2;exit 2;;
esac
