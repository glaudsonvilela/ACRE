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
sha256sum --check --quiet DAEDALUS16_SHA256SUMS
sha256sum --check --quiet GENESIS_SHA256SUMS
sha256sum --check --quiet GENESIS_CUDA_SHA256SUMS
PY="$BASE/R6/.venv-metis/bin/python"
[[ -x "$PY" && "$(realpath "$BASE/R6/.venv-metis")" == "$BASE/R6/.venv-metis" && "$(stat -c %d "$BASE/R6/.venv-metis")" == "$(stat -c %d "$SSD")" ]] || { echo 'Ambiente R6 ausente/incompatível' >&2;exit 2; }
mode="${1:-check}"
ORIGINAL_PY="$PY"
export GENESIS_DEVICE="${GENESIS_DEVICE:-cuda}"
[[ "$GENESIS_DEVICE" == cuda || "$GENESIS_DEVICE" == cpu ]] || { echo 'GENESIS_DEVICE deve ser cpu ou cuda'; exit 2; }
if [[ "$mode" != setup && "$GENESIS_DEVICE" == cuda && -d "$ROOT/.venv-genesis-cuda" ]]; then
  [[ ! -L "$ROOT/.venv-genesis-cuda" && "$(stat -c %d "$ROOT/.venv-genesis-cuda")" == "$(stat -c %d "$SSD")" ]] || exit 2
  PY="$ROOT/.venv-genesis-cuda/bin/python"
  [[ -x "$PY" ]] || { echo 'Ambiente CUDA incompleto';exit 2; }
fi
for p in treinamento runs; do
  if [[ -L "$p" ]] || { [[ -d "$p" ]] && [[ -n "$(find "$p" -type l -print -quit)" ]]; }; then echo 'Link simbólico não permitido nos resultados'; exit 2; fi
done
python3 -B - <<'PY'
from metis_storage import confined,PROJECT
for rel in ('treinamento','treinamento/tmp','treinamento/cache','treinamento/genesis'):
    p=PROJECT/rel
    if p.resolve()!=p:raise SystemExit('Caminho redirecionado: '+str(p))
    confined(p,10);p.mkdir(parents=True,exist_ok=True)
PY
export TMPDIR="$ROOT/treinamento/tmp" TMP="$ROOT/treinamento/tmp" TEMP="$ROOT/treinamento/tmp"
export XDG_CACHE_HOME="$ROOT/treinamento/cache/xdg" TORCH_HOME="$ROOT/treinamento/cache/torch" HF_HOME="$ROOT/treinamento/cache/hf" PIP_CACHE_DIR="$ROOT/treinamento/cache/pip" PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=4 OMP_NUM_THREADS=4 PYTHONUNBUFFERED=1
if [[ "$GENESIS_DEVICE" == cuda ]]; then export CUDA_VISIBLE_DEVICES="${GENESIS_CUDA_INDEX:-0}" CUDA_CACHE_PATH="$ROOT/treinamento/cache/cuda"; else export CUDA_VISIBLE_DEVICES=""; fi
exec 9>treinamento/launcher.lock
flock -n 9 || { echo 'Outra execução R10 ativa. Encerre a prévia/treino.';exit 2; }
if (( $# )); then shift; fi
memcheck(){ awk '/^MemAvailable:/ {if ($2<5*1024*1024) {print "Menos de 5 GiB de RAM disponível; encerre outros programas." > "/dev/stderr";exit 2}}' /proc/meminfo; }
run(){ memcheck; "$PY" -B genesis_r102_cuda.py "$@"; }
joint(){ memcheck; "$PY" -B genesis_joint_cuda.py "$@"; }
case "$mode" in
 probe) memcheck; "$PY" -B genesis_cuda_runtime.py ;;
 all|meduza|daedalus|bench|joint|joint-bench|smoke)
    # Test kernels before accessing any training checkpoints. No silent CPU fallback.
    "$PY" -B - <<'PYPROBE'
import torch
import genesis_cuda_runtime as a
d=a.device(); x=torch.ones((8,8),device=d,requires_grad=True); (x@x).sum().backward()
print('Dispositivo:',d,'PyTorch:',torch.__version__,'CUDA:',torch.version.cuda,flush=True)
PYPROBE
    ;;
esac
case "$mode" in
 setup)
    [[ $# -eq 0 ]] || exit 2
    # User explicitly requests a separate CUDA environment. Never overwrite R6.
    [[ "$GENESIS_DEVICE" == cuda ]] || { echo 'setup exige GENESIS_DEVICE=cuda'; exit 2; }
    ENV_DIR="$ROOT/.venv-genesis-cuda"
    [[ ! -L "$ENV_DIR" && "$(realpath -m "$ENV_DIR")" == "$ENV_DIR" ]] || exit 2
    python3 -B - <<'PYSPACE'
from metis_storage import require_mount
require_mount(20)
PYSPACE
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    "$ORIGINAL_PY" -m venv "$ENV_DIR"
    mapfile -t DEPS < <("$ORIGINAL_PY" -c 'import importlib.metadata as m; print("\n".join(f"{x}=={m.version(x)}" for x in ("numpy","scipy","msgpack")))')
    [[ "${#DEPS[@]}" == 3 ]] || { echo 'Dependências R6 ausentes'; exit 2; }
    "$ENV_DIR/bin/python" -m pip install --index-url https://pypi.org/simple "${DEPS[@]}"
    "$ENV_DIR/bin/python" -m pip install --index-url https://download.pytorch.org/whl/cu126 torch==2.10.0
    "$ENV_DIR/bin/python" -B genesis_cuda_runtime.py
    ;;
 probe) : ;;
 check) "$PY" -B -m unittest -v test_daedalus16 test_genesis test_genesis_cuda; "$PY" -B genesis_r102_cuda.py info "$@" ;;
 all)
    [[ $# -eq 0 ]] || { echo 'all usa experimento full; não aceita parâmetros';exit 2; }
    run hermes --save-every 1000
    run meduza --save-every 100
    run daedalus --size 16m --save-every 100
    run daedalus --size 4m --save-every 100
    run bench
    joint train --save-every 100
    joint bench
    "$PY" -B genesis_r102_cuda.py export ;;
 smoke)
    [[ $# -eq 0 ]] || { echo 'smoke usa experimento smoke; não aceita parâmetros';exit 2; }
    run hermes --experiment smoke --hm-contexts 32 --hm-val 16 --epochs 1 --batch 8 --threads 2 --save-every 4
    run meduza --experiment smoke --hm-contexts 32 --hm-val 16 --epochs 1 --batch 8 --threads 2 --save-every 4
    for sz in 16m 4m; do run daedalus --experiment smoke --size "$sz" --d-contexts 32 --d-val 16 --bank 4 --epochs 1 --batch 4 --threads 2 --save-every 4; done
    run bench --experiment smoke --hm-cases 32 --cases 8 --budget 4 --threads 2
    joint train --experiment smoke --cases 8 --validation 8 --budget 4 --teacher-bank 4 --epochs 1 --threads 2 --save-every 4
    joint bench --experiment smoke --cases 8 --retention-cases 8 --budget 4 --threads 2
    "$PY" -B genesis_r102_cuda.py export --experiment smoke ;;
 hermes|meduza|daedalus|bench) run "$mode" "$@" ;;
 joint) joint train "$@" ;;
 joint-bench) joint bench "$@" ;;
 export) "$PY" -B genesis_r102_cuda.py export "$@" ;;
 *) echo 'Uso: bash executar_genesis_cuda.sh {setup|probe|check|smoke|all|hermes|meduza|daedalus|bench|joint|joint-bench|export}' >&2;exit 2;;
esac
