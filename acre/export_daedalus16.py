"""Export only reports, no checkpoints or credentials."""
from pathlib import Path
from datetime import datetime
import argparse, zipfile
from metis_storage import confined, PROJECT,require_mount

def main():
    p=argparse.ArgumentParser();p.add_argument('--experiment',default='full');a=p.parse_args();name=a.experiment
    if not name.isascii() or not name.replace('-','').replace('_','').isalnum() or len(name)>40:raise SystemExit('experiment name invalid')
    require_mount(1); root=confined(PROJECT/'treinamento/daedalus16'/name); out=confined(root.parent/f'daedalus16_{name}_{datetime.now():%Y%m%d_%H%M%S}.zip')
    rel=['curriculum/curriculum_config.json','curriculum/curriculum_report.json','16m/training.json','4m/training.json','benchmark/benchmark.json','benchmark/trials.json']
    paths=[root/x for x in rel]; paths=[p for p in paths if p.is_file()]
    if not paths:raise SystemExit('Nenhum resultado neste experimento')
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in paths:z.write(confined(p),str(p.relative_to(root)))
        for fn in ('R10_SHA256SUMS','DAEDALUS16_SHA256SUMS'):z.write(confined(PROJECT/fn),fn)
    print('ENVIE:',out,flush=True)
if __name__=='__main__':main()
