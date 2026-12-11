"""Validate actual local foundations, resources, and report before a real campaign."""
import argparse, importlib.metadata as md, json, os, shutil
from pathlib import Path
from metis_storage import PROJECT,confined,require_mount
from metis_neural import load_foundation,sha,atomic_json
from athena_agora_r7 import audit_campaign
import meduza,hermes

ROOT=Path(__file__).resolve().parent
BASE=PROJECT.parent
METIS=BASE/'R8-COGNITION/treinamento/fundacao/foundation_r8.pt'
MEDUZA=BASE/'R8-MEDUZA/treinamento/full/foundation_meduza.pt'
HERMES=ROOT/'weights/hermes.pt'
MARKER=PROJECT/'treinamento/preflight_ok.json'
STRESS=PROJECT/'treinamento/stress50_ok.json'

def need(cond,msg):
    if not cond:raise SystemExit('R10 BLOQUEADO: '+msg)

def mem_available():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):return int(line.split()[1])*1024
    return 0

def foundations():
    import neat,torch,numpy,msgpack,scipy
    need(md.version('neat-python')=='1.1.0','use o ambiente NEAT 1.1.0 do R6')
    for p in (METIS,MEDUZA,HERMES):
        need(p.is_file() and p.resolve()==p,'peso ausente/redirecionado: '+str(p));confined(p,10)
    a,b=load_foundation(METIS);c,d=meduza.load(MEDUZA);h=hermes.load(HERMES)
    need(a.parameters_count==9307239 and int(b['epoch'])>=1 and not b.get('fixture_random'),'METIS R8 treinado exigido')
    need(c.count()==2230336 and int(d['epoch'])>=1 and d.get('settings',{}).get('examples',0)>=100000,'MEDUZA full de 100 mil exemplos exigida; sem fallback automático')
    need(sum(p.numel() for p in h.parameters())==12290,'HERMES incompatível')
    hashes={'metis':sha(METIS),'meduza':sha(MEDUZA),'hermes':sha(HERMES),'distribution':sha(ROOT/'R10_SHA256SUMS')}
    print('NEAT',md.version('neat-python'),' | torch',torch.__version__,' | METIS época',b['epoch'],'| MEDUZA época',d['epoch'],flush=True)
    print(json.dumps(hashes,ensure_ascii=False),flush=True)
    return hashes


if __name__=="__main__":
    require_mount(10)
    foundations()
