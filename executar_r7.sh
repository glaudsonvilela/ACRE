#!/usr/bin/env bash
set -euo pipefail
umask 077
SSD=/mnt/sherlock-ssd
BASE="$SSD/ChainArtex-Cognition/ACRE-ST-040"
R7="$BASE/R7-AGORA"
R6="$BASE/R6"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ "$(pwd -P)" == "$R7" ]] || { echo "Instale em $R7 (não sobrescreva R6)." >&2; exit 2; }
mountpoint -q "$SSD" && [[ "$(stat -c %d "$SSD")" != "$(stat -c %d /)" ]] || { echo 'SSD Sherlock ausente ou não separado de /.' >&2; exit 2; }
[[ "$(realpath "$SSD")" == "$SSD" && "$(stat -c %d .)" == "$(stat -c %d "$SSD")" ]] || exit 2
python3 -B metis_storage.py
sha256sum --check --quiet R7_SHA256SUMS
PY="$R6/.venv-metis/bin/python"
FOUNDATION="$R6/treinamento/fundacao/foundation.pt"
[[ -x "$PY" && -f "$FOUNDATION" && "$(realpath "$FOUNDATION")" == "$FOUNDATION" && "$(realpath "$R6/.venv-metis")" == "$R6/.venv-metis" && "$(stat -c %d "$FOUNDATION")" == "$(stat -c %d "$SSD")" ]] || { echo 'R6: ambiente ou fundação original ausente. Nenhuma instalação automática.' >&2; exit 2; }
python3 -B - <<'PY'
from metis_storage import confined,PROJECT
for rel in ('treinamento','treinamento/tmp','treinamento/cache','runs'):
    p=PROJECT/rel
    if p.resolve()!=p:raise SystemExit('Caminho redirecionado: '+str(p))
    confined(p,10);p.mkdir(parents=True,exist_ok=True)
PY
export TMPDIR="$R7/treinamento/tmp" TMP="$R7/treinamento/tmp" TEMP="$R7/treinamento/tmp"
export XDG_CACHE_HOME="$R7/treinamento/cache/xdg" TORCH_HOME="$R7/treinamento/cache/torch" HF_HOME="$R7/treinamento/cache/hf" PIP_CACHE_DIR="$R7/treinamento/cache/pip" PYTHONPYCACHEPREFIX="$R7/treinamento/cache/pycache" TORCHINDUCTOR_CACHE_DIR="$R7/treinamento/cache/torchinductor" TRITON_CACHE_DIR="$R7/treinamento/cache/triton"
export PYTHONNOUSERSITE=1 PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
# Lock covers all supported launcher invocations; no simultaneous tests in R7.
exec 9> "$R7/treinamento/launcher.lock"
flock -n 9 || { echo 'Outra execução R7 já está ativa.' >&2; exit 2; }
"$PY" verify_r7_preflight.py check --foundation "$FOUNDATION"
common=(--agora-full --agora-arm D --population 10 --max-population 20 --lab-slots 20 --backtests-per-tick 256 --initial-credits 100 --credit-cap 200 --credit-grant 0 --neat --metis-model "$FOUNDATION" --rpm 4 --api-workers 1 --conditions full --seed 42 --test-sets 1 --port 8053 --evaluation-reserve .20 --evaluation-seed 605042 --scientific-credit-pool 8000 --review-credit-reward .02 --review-share .30 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 --synergy-tasks 3 --synergy-min-credits 12 --max-helpers 2 --metis-threads 4 --checkpoint 60 --publish-every 1 --keep-open)
case "${1:-check}" in
 check) echo 'Manifesto, SSD, ambiente NEAT e fundação OK. Ainda é preciso o preflight.' ;;
 preflight)
   rm -f -- "$R7/treinamento/preflight_ok.json"
   OUT="$R7/runs/preflight-$(date +%Y%m%d-%H%M%S)-$$"
   echo 'PRÉ-VALIDAÇÃO: API artificial, dados sintéticos; não é a campanha real.'
   "$PY" acre_st040_athena.py "${common[@]}" --synthetic --market-days 30 --ticks 80 --minutes 10 --selection-every 8 --selection-min-turns 3 --career-turns 48 --api-calls 4 --mock-api --token-budget 100000 --metis-every 4 --metis-steps 160 --metis-birth-steps 2 --method-finalists 2 --garden-pairs 2 --aci-per-generation 1 --visual-delay .35 --output "$OUT"
   "$PY" verify_r7_preflight.py record --foundation "$FOUNDATION" --report "$OUT/seed42_full/report.json"
   ;;
 live)
   "$PY" verify_r7_preflight.py gate --foundation "$FOUNDATION"
   echo 'R7: fundadoras 10, máximo 20; 48 min de desenvolvimento + reserva de avaliação de 12 min. Limite 48 chamadas reais, 4 RPM; nenhuma ordem real.'
   OUT="$R7/runs/live-$(date +%Y%m%d-%H%M%S)-$$"
   "$PY" acre_st040_athena.py "${common[@]}" --market-days 90 --ticks 2400 --minutes 60 --project-turns 120 --career-turns 600 --selection-every 60 --selection-min-turns 40 --career-jitter .2 --parent-min-credits 6 --api-calls 48 --token-budget 1500000 --api-error-limit 3 --metis-every 32 --metis-steps 6000 --metis-birth-steps 4 --forecast-live --visual-delay 1.2 --output "$OUT"
   ;;
 *) echo 'Uso: bash executar_r7.sh {check|preflight|live}' >&2;exit 2;;
esac
