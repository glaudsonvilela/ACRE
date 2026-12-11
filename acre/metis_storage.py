"""Fail closed: persistent R6 data may only be created on the Sherlock mount."""
from pathlib import Path
import os, shutil, subprocess, sys
MOUNT=Path('/mnt/sherlock-ssd')
PROJECT=MOUNT/'ChainArtex-Cognition'/'ACRE-ST-040'/'R10-DISCOVERY'
STORE=PROJECT/'treinamento'

def require_mount(min_gib=0):
    if not MOUNT.is_dir() or MOUNT.resolve()!=MOUNT or not os.path.ismount(MOUNT):
        raise RuntimeError(f'SSD Sherlock NÃO montado em {MOUNT}; nenhum fallback para Ubuntu.')
    if MOUNT.stat().st_dev==Path('/').stat().st_dev:
        raise RuntimeError('Sherlock e / estão no mesmo sistema de arquivos.')
    if shutil.disk_usage(MOUNT).free<min_gib*1024**3:
        raise RuntimeError(f'SSD Sherlock precisa de pelo menos {min_gib} GiB livres.')
    return MOUNT.stat().st_dev

def confined(path, min_gib=0):
    dev=require_mount(min_gib);p=Path(path).resolve()
    base=PROJECT.parent
    allowed={base/'R8-COGNITION/treinamento/fundacao/foundation_r8.pt',base/'R8-MEDUZA/treinamento/full/foundation_meduza.pt',base/'R6/treinamento/fundacao/foundation.pt'}
    if not (p.is_relative_to(PROJECT.resolve()) or p in allowed) or not PROJECT.resolve().is_relative_to(MOUNT):
        raise RuntimeError(f'Caminho fora do R9 no Sherlock: {p}')
    q=p
    while not q.exists():q=q.parent
    if q.stat().st_dev!=dev:raise RuntimeError(f'Caminho em outro volume: {q}')
    return p

if __name__=='__main__':
    try:
        require_mount(10);p=confined(PROJECT);print(subprocess.check_output(['findmnt','-n','-o','SOURCE,FSTYPE,SIZE,AVAIL,TARGET','--target',str(MOUNT)],text=True).strip());print('METIS:',p)
    except (RuntimeError,OSError,subprocess.CalledProcessError) as e:sys.exit(str(e))
