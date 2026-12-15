"""Ensaio curto com 100 cientistas, fluxo e cotações artificiais. Sem rede."""
from pathlib import Path
import os,tempfile,sys,json
os.environ.pop('NVIDIA_API_KEY',None)
for name in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[name]='1'
sys.dont_write_bytecode=True
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent/'src'))
from principal import fingerprint
fingerprint(folder.parent)
from r111_paper import fixture,digest,validate_tape
from pesquisa import Research
from fechamento import verify_lab
from verificar import verify
n=15
t=fixture(20*n+60)
for i,frame in enumerate(t['frames']):
    for q in frame['quotes'].values():
        q.update(trade_count=3*i,buy_volume=str(i*2),sell_volume=str(i))
t['commitment']=digest({k:v for k,v in t.items() if k!='commitment'})
validate_tape(t)
historico=json.loads((folder/'ensaio.json').read_text())['conjunto']
for mode in ('g84_controle','conjunto'):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        e=Research(d,t['specs'],t['frames'],t['commitment'],pop=100,seconds=20*n,limit=12,variant=mode)
        e.planned_ticks=n
        for i in range(n):e.step(8+20*i,20*i)
        r=e.close(len(t['frames'])-1)
        audit=verify(d,t,r)
        lab=verify_lab(d,r,t)
        print(mode,'auditado',audit['passed'],lab['cycles'],'ciclos',r['biblioteca']['fontes_distintas'],'fontes distintas',
              'chamadas simuladas',r['api'].get('calls',0),'operações encerradas',r['counts']['complete_trades'],flush=True)
        if mode=='g84_controle':
            print('Campos diferentes do controle histórico', [k for k in ('markets','novelty','studies','biblioteca') if historico[k]!=r[k]])
        else:
            print('Economia',json.dumps({k:v for k,v in r['economia'].items() if k!='ativos'},ensure_ascii=False))
