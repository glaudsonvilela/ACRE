"""Reprodução por episódio. Mantém capital inicial, decisão e incerteza terminal."""
from collections import Counter,defaultdict
import json,gzip,math
from decimal import Decimal as D
from pathlib import Path
from r111_paper import digest,need,features,FEE,PRODUCTS,dec,text,validate_tape,canonical,floorq
from r1115_execution import Order,validate,atraso
from r111_chronos import verify_public_origin
BASE=Path(__file__).resolve().parents[1]/'experimento'

def tape():
    with gzip.open(BASE/'b4.gz','rt') as f:t=validate_tape(json.load(f,parse_float=D))
    verify_public_origin(t)
    p=json.loads((BASE/'b4.json').read_text())
    ticks=p['ticks']
    need(t['commitment']==p['tape']=='383d6255405b60f10a5e3f3a419b1ee950058d6a2e68afcbbbc4d3ec0d8dfcb6'
         and len(t['frames'])==3608 and p['end']==3607 and ticks==sorted(set(ticks)) and len(ticks)==149
         and ticks[0]==7 and ticks[-1]==3582,'relógio b4c0720')
    return t,ticks

def screen(m,obs,hold):
    cost=2*FEE[m]+obs['spread']
    amplitude=abs(obs['momentum5'])+obs['volatility']*D(str(round(math.sqrt(hold),4)))
    return dict(cost=text(cost),amplitude=text(amplitude),passes=bool(amplitude>=cost),hold=hold)

def change(j,**edits):
    p=validate(dict(j['policy'],**edits))
    return dict(j,policy=p,policy_hash=digest(p),end=j['start']+1+p['hold']+atraso(j))

class Shock:
    def __init__(self,frames,m,spec,scenario):
        self.src,self.m,self.spec,self.scenario=frames,m,spec,scenario
    def __len__(self):return len(self.src)
    def __getitem__(self,i):
        f=self.src[i];m=self.m;q=dict(f['quotes'][m]);tick=dec(self.spec['tick']);step=dec(self.spec['step'])
        for k,s in [('bids',-1),('asks',1)]:
            if self.scenario=='spread':q[k]=[[text(dec(p)+tick*s),n] for p,n in q[k]]
            else:q[k]=[[p,text(floorq(dec(n)/2,step))] for p,n in q[k]]
        return dict(f,quotes=dict(f['quotes'],**{m:q}))

def simulate(t,j,scenario):
    frames=t['frames'];spec=t['specs'];m=j['policy']['market']
    if scenario in ('taxas','latencia'):
        rules=dict(j['rules'])
        if scenario=='taxas':rules['fee']={k:text(dec(v)*D('1.5')) for k,v in rules['fee'].items()}
        else:rules['latency_ms']=1200
        j=dict(j,rules=rules,rules_hash=digest([spec,rules]))
    # Mantém a informação usada para decidir e altera apenas as cotações de execução futuras.
    order=Order(spec,frames,j)
    if scenario in ('profundidade','spread'):frames=Shock(frames,m,spec[m],scenario)
    if scenario=='arredondamento':
        import r111_paper as pp
        # Ensaio isolado, um processo, sem serviço concorrente. Mesmo passo, taxa com teto de 1e-7.
        default=pp.ceilq
        try:
            pp.ceilq=lambda v,step=D('0.0000001'):default(v,step)
            return order.advance(frames,min(j['end'],len(frames)-1))
        finally:pp.ceilq=default
    return order.advance(frames,min(j['end'],len(frames)-1))

def fromzip(name):
    with gzip.open(BASE/(name+'.gz'),'rt') as f:
        for row in f:yield json.loads(row)
def line(r):
    if r is None:return dict(state='pending',net=None)
    a=r.get('account',r.get('unresolved',{}))
    return dict(state=r['state'],net=r.get('flat_delta_native'),fees=a.get('fees'),residual=a.get('qty'),
                partial=any(D(u['unfilled'])>0 for u in r['fills']),duration=r['settled_at']-r['start'],
                decline=r.get('max_equity_decline'),fills=len(r['fills']),reason=r.get('reason'))
def audit(dst,t=None,jobs=None,results=None,stride=1):
    archived=t is None
    if archived:t,_=tape();jobs=list(fromzip('propostas'));results={r['id']:r for r in fromzip('resultados')}
    dst=Path(dst);dst.mkdir(exist_ok=False)
    sums=defaultdict(lambda:defaultdict(Counter)); special=None
    with gzip.open(dst/'episodios.jsonl.gz','xt') as w:
        for j in jobs:
            i=j['id'];p=j['policy'];m=p['market'];k=j['start']
            obs=features(t['frames'],k,m,t['specs']);info=screen(m,obs,p['hold'])
            original=results.get(i,{}).get('result')
            base=line(original)
            if archived and i==6357:
                replay=simulate(t,j,'original')
                need(replay==original and not replay['valid'] and D(base['residual'])!=0,'caso 6357')
                special=base
            # Cada operação mantém sua própria janela. Nunca preenche pendência com retorno zero.
            pairs={'filtro':base if info['passes'] else line(simulate(t,change(j,signal='0'),'neutro'))}
            if (i-1)%stride==0 or (archived and i==6357):
                variants={'neutro':dict(signal='0'),'local':dict(signal='momentum1'),
                     'prazo20':dict(hold=max(20,p['wait'])),'prazo80':dict(hold=max(80,p['wait'])),
                     'saida_prazo':dict(exit='0'),'inverso':dict(signal=['neg',p['signal']])}
                for s,edits in variants.items():
                    try:job=change(j,**edits)
                    except ValueError:pairs[s]=dict(state='incompatible',net=None);continue
                    pairs[s]=line(simulate(t,job,s))
                for s in ('taxas','latencia','spread','profundidade','arredondamento'):
                    pairs[s]=line(simulate(t,j,s))
            for name,z in pairs.items():
                q=sums[m][name];q['n']+=1;q[z['state']]+=1;q['original_'+base['state']]+=1
                if z.get('partial'):q['partial']+=1
                if z.get('decline'):q['max_decline']=max(q['max_decline'],D(z['decline']))
                if z.get('duration') is not None:q['frames']+=z['duration']
                if z.get('net') is None or base.get('net') is None:continue
                a,b=D(base['net']),D(z['net'])
                q['comparable']+=1;q['base']+=a;q['candidate']+=b;q['delta']+=b-a
                q['fees']+=D(z['fees']);q['base_fees']+=D(base['fees'])
                q['better' if b>a else 'worse' if a>b else 'equal']+=1
                if a>0:q['retained' if b>0 else 'lost']+=1
                if a<0 and b==0:q['avoided']+=1
                if a<0 and 0>b>a:q['smaller_loss']+=1
                if b>0:q['positive']+=1
            w.write(canonical(dict(id=i,start=k,decision_ms=j['decision_ms'],market=m,screen=info,base=base,variants=pairs))+'\n')
    r=dict(tape=t['commitment'],stride=stride,n=len(jobs),case6357=special,markets=sums,
           units={'spot':'USDT','um':'USDT','cm':'BTC'},paired='por oportunidade, sem reinvestimento, não somar os mercados')
    (dst/'execucao.json').write_text(json.dumps(r,default=str,indent=2,ensure_ascii=False))
    return r
if __name__=='__main__':
    import sys
    print(audit(sys.argv[1])['case6357'])
