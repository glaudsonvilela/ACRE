#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
ROOT="$BASE/R9.2-MEDUZA"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$ROOT" && "$(realpath "$SSD")" == "$SSD" ]] || { echo "Instale em $ROOT" >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || { echo 'SSD Sherlock ausente; sem fallback' >&2; exit 2; }
sha256sum --check --quiet R92_SHA256SUMS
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
common=(--async-engine --metis-per-tick 2 --metis-tick-seconds .75 --memory-efficient --agora-full --agora-arm E --initial-credits 100 --credit-cap 200 --credit-grant 0 --neat --metis-model "$METIS" --meduza-model "$MEDUZA" --hermes-model "$ROOT/weights/hermes.pt" --rpm 4 --api-workers 1 --conditions full --seed 42 --test-sets 1 --port 8054 --evaluation-reserve .20 --evaluation-seed 605942 --metis-eval-seed 9690041 --scientific-credit-pool 8000 --review-credit-reward .02 --review-share .30 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 --max-helpers 2 --metis-threads 4 --checkpoint 120 --publish-every 1)
stamp="$(date +%Y%m%d-%H%M%S)-$$"
case "${1:-check}" in smoke12|preflight|boot100|stress100|live)
 "$PY" -B - <<'PY2'
import socket
s=socket.socket()
try:s.bind(('127.0.0.1',8054))
except OSError:raise SystemExit('Porta 8054 ocupada. Encerre a campanha anterior normalmente; não inicie dois motores.')
finally:s.close()
PY2
;; esac
case "${1:-check}" in
 check)
   findmnt -n -o SOURCE,FSTYPE,SIZE,AVAIL,TARGET --target "$SSD"
   "$PY" -B verify_r9_preflight.py check
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime
   ;;
 smoke12)
   "$PY" -B verify_r9_preflight.py check
   rm -f -- treinamento/preflight_ok.json
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime
   OUT="$ROOT/runs/preflight-$stamp"
   echo 'Pré-validação com 12 fundadoras, máximo 16, API MOCK, dados sintéticos. O painel é encerrado automaticamente.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 12 --max-population 16 --lab-slots 16 --backtests-per-tick 256 --synthetic --market-days 30 --ticks 60 --minutes 10 --selection-every 8 --selection-min-turns 3 --career-turns 48 --api-calls 4 --mock-api --token-budget 100000 --metis-every 4 --metis-steps 100 --metis-birth-steps 2 --meduza-every 1 --meduza-steps 80 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --visual-delay .15 --output "$OUT"
   "$PY" -B verify_r9_preflight.py record --report "$OUT/seed42_full/report.json"
   ;;
 boot100)
   "$PY" -B verify_r9_preflight.py check
   OUT="$ROOT/runs/boot100-$stamp"
   echo 'Diagnóstico: 100 fundadoras reais, 3 ciclos, dados sintéticos, API desligada. Não certifica a pré-validação.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 100 --max-population 120 --lab-slots 100 --backtests-per-tick 512 --synthetic --market-days 30 --ticks 3 --minutes 10 --api-calls 0 --metis-steps 40 --meduza-steps 20 --method-finalists 1 --garden-pairs 0 --aci-per-generation 0 --output "$OUT"
   ;;
 preflight|stress100)
   "$PY" -B verify_r9_preflight.py check
   rm -f -- treinamento/stress100_ok.json
   OUT="$ROOT/runs/stress100-$stamp"
   "$PY" -B -m unittest -v test_r9 test_agora_r7 test_r91_memory test_r92_runtime
   echo 'Diagnóstico de carga: 100 fundadoras, 150 ciclos, METIS a cada 32 decisões, checkpoint 120, API MOCK. Não é campanha científica real.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 100 --max-population 120 --lab-slots 100 --backtests-per-tick 512 --synthetic --market-days 30 --ticks 150 --minutes 60 --project-turns 120 --career-turns 600 --selection-every 60 --selection-min-turns 40 --career-jitter .2 --parent-min-credits 6 --api-calls 4 --mock-api --token-budget 100000 --metis-every 32 --metis-steps 320 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 160 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --output "$OUT"
   "$PY" -B verify_r9_preflight.py record-stress --report "$OUT/seed42_full/report.json"
   ;;
 live)
   "$PY" -B verify_r9_preflight.py gate
   OUT="$ROOT/runs/live-$stamp"
   echo '100 fundadoras, até 120 vivas; preparação separada; 48 min de desenvolvimento + reserva de 12 min; até 48 consultas, 4 RPM. Paper research, sem ordens reais.'
   "$PY" -B acre_st040_athena.py "${common[@]}" --population 100 --max-population 120 --lab-slots 100 --backtests-per-tick 512 --market-days 90 --ticks 10000 --minutes 60 --project-turns 120 --career-turns 600 --selection-every 60 --selection-min-turns 40 --career-jitter .2 --parent-min-credits 6 --api-calls 48 --token-budget 1500000 --api-error-limit 3 --metis-every 32 --metis-steps 1600 --metis-birth-steps 2 --meduza-every 2 --meduza-steps 800 --forecast-live --visual-delay .15 --keep-open --output "$OUT"
   ;;
 *) echo 'Uso: bash executar_r9.sh {check|boot100|smoke12|preflight|stress100|live}' >&2;exit 2;;
esac
