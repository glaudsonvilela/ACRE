#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
unset NVIDIA_API_KEY
if (( $# > 1 )); then echo "Use sem argumentos ou indique apenas a pasta da sessão." >&2; exit 2; fi
if (( $# )); then
  sessao="$1"
else
  sessao="$(python3 -I -B - <<'PY'
from pathlib import Path
import json
root=Path('/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040/R112-DADOS')
candidates=[]
for d in root.glob('R1[12][0-9]-*-60min'):
    try:
        r=json.loads((d/'relatorio.json').read_text())
        if (r['mode']=='paper_nvidia' and r['tick']==149 and r['audit']['passed']
            and all((d/path).is_file() for path in ('CHRONOS/tape.json','instantes.json','oracle.jsonl'))):
            candidates.append((int(r['started_ms']),d))
    except (OSError,KeyError,TypeError,ValueError):continue
if not candidates:raise SystemExit('Sem sessão de uma hora auditada. Use bash executar_r121.sh comparar --cerberos sim --sem-quadro para comparar na gravação incluída.')
print(max(candidates)[1])
PY
)"
fi
echo "Gravação pareada $sessao"
exec bash executar_r121.sh comparar --cerberos sim --sem-quadro --sessao "$sessao"
