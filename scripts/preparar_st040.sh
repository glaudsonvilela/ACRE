#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
source ambiente_metis.sh
sha256sum -c SHA256SUMS --quiet
if [[ ! -x "$METIS_PYTHON" ]]; then /usr/bin/python3 -m venv --copies "$R6/.venv-metis"; fi
"$METIS_PYTHON" -m pip install --disable-pip-version-check 'numpy<3' scipy sympy msgpack 'neat-python==1.1.0'
# CPU is the supported default. No CUDA assumption for older GPUs.
"$METIS_PYTHON" -c 'import torch; assert hasattr(torch, "load")' || "$METIS_PYTHON" -m pip install --disable-pip-version-check --index-url https://download.pytorch.org/whl/cpu 'torch>=2.5,<3'
"$METIS_PYTHON" -m unittest -v test_athena_core test_athena_r1 test_athena_r2 test_athena_r3 test_athena_r31 test_athena_r4 test_athena_r5 test_metis
"$METIS_PYTHON" -c 'from importlib.metadata import version; assert version("neat-python")=="1.1.0"'
echo 'METIS pronto. Rode bash treinar_metis.sh.'
