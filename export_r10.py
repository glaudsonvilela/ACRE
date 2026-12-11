"""Small user feedback bundle: reports only, no private model weights or credentials."""
from pathlib import Path
from datetime import datetime
import zipfile
from metis_storage import PROJECT,confined
root=confined(PROJECT,1);t=root/'treinamento';out=confined(t/('r10_diagnostico_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.zip'))
paths=[root/'R10_SHA256SUMS',t/'atlas/inventory.json',t/'atlas/acquisition.json',t/'atlas/imports.json',t/'daedalus/training.json',t/'daedalus/benchmark/benchmark.json',t/'daedalus/benchmark/trials.json']
runs=sorted((root/'runs').glob('pilot-*'),key=lambda p:p.stat().st_mtime)
if runs:
    d=runs[-1];paths.extend([d/'manifest.json',d/'run_status.json']);paths.extend(p for p in d.glob('seed*/report.json'));paths.extend(p for p in d.glob('seed*/r10_ideas.jsonl'))
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for p in paths:
        if p.is_file():z.write(confined(p),p.relative_to(root))
print(out,flush=True)
