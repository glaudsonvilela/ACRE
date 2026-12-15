"""Formação dirigida com livro histórico fechado anterior às avaliações."""
from collections import Counter
from types import SimpleNamespace as Bag
from pathlib import Path
import json,os,tempfile,torch
from decimal import Decimal as D
import runtime119 as rt
from conjunto import Ensemble,technical,encode,GOALS
from olimpo import Grammar,IDS,NAMES,L
from plasticidade import step_checked,signature,objective
from verificar import tape_local
from r111_paper import digest,need,PRODUCTS,features,evaluate
from r1115_execution import RULES,GESTAO,replay
from r111_wallet import WalletBook
from funding import guarded,unsafe_horizon
from r111_chronos import MAX_GAP
from fechamento import durable,sha

TAPE='e4d2592f20d0447f1dc7da7331c6ad383c36d7de7f1cfc992c61a0fbcd91823e'
FIRST=1797112764653
SECOND='383d6255405b60f10a5e3f3a419b1ee950058d6a2e68afcbbbc4d3ec0d8dfcb6'
UNTIL=1797183334789
BASE=Path(__file__).resolve().parents[1]
def folder(root):
    return root/('formacao-r121-'+sha(BASE/'SHA256SUMS')[:16])
def templates(m):
    yield 'tendencia',['if',['gt',['mul','momentum5','momentum1'],'0'],'momentum5','0']
    yield 'reversao',['neg','momentum5']
    yield 'fluxo',['if',['gt',['mul','trade_imbalance','momentum5'],'0'],'trade_imbalance','0']
    yield 'custo',['if',['gt',['abs','momentum5'],['add','spread',['mul','2','0.001' if m=='spot' else '0.0006']]],'momentum5','0']
    yield 'confirmacao_de_fluxo',['if',['gt',['mul','trade_imbalance','momentum1'],'0'],'momentum1','0']
    yield 'reversao_extrema',['if',['gt',['abs','momentum5'],'volatility'],['neg','momentum5'],'0']
    yield 'tendencia_com_liquidez',['if',['gt','volatility','spread'],'momentum5','0']
    yield 'absorver_divergencia',['if',['lt',['mul','trade_imbalance','momentum5'],'0'],['neg','trade_imbalance'],'0']
    if m!='spot':yield 'funding',['neg','funding']
    if m=='um':yield 'base',['neg','basis']
def tokens(m,signal,hold=80):
    def flat(t):
        if isinstance(t,list):
            for v in t:yield from flat(v)
        else:yield t
    g=Grammar(m)
    for t in [*flat(signal),'0','h'+str(hold),'w3','b100','EOS']:g.push(t)
    seq=[IDS['BOS']]+[IDS[n] for n in g.seq]
    return g.policy(),seq+[IDS['PAD']]*(L-len(seq))
def cohort(t,ks):
    frames=t['frames'];spec=t['specs'];w=WalletBook('carry')
    e=Bag(cfg={'taxas121':True},frames=frames,specs=spec,w=w,agora=Bag(pending=None),team=lambda _:[],pending={},agents=range(100))
    out=[];rules_hash=digest([spec,RULES]);freq=Counter()
    for k in ks:
        if k<7 or k+81>=len(frames):continue
        e.k=k;at=frames[k]['available']
        for m in PRODUCTS:
            if unsafe_horizon(frames[k],m,81,at,MAX_GAP):continue
            obs=features(frames,k,m,spec)
            # Referência neutra de uma pesquisadora sem projetos anteriores.
            a=Bag(id=1,market=m,inbox=[],notes={},project=dict(start=k,stall=0,evidence=[],refuted=0,
                         qualified=False,last=None,objective=GOALS[0]))
            x=encode(e,a,technical(e,m))
            # Condições idênticas para o mesmo lado e horizonte. O resultado só fornece o alvo.
            cache={};cases=[];variants=list(templates(m))
            order=(k+PRODUCTS.index(m))%len(variants)
            for name,sig in variants[order:]+variants[:order]:
                v=evaluate(sig,obs)
                side=1 if v>0 else -1 if v<0 and m!='spot' else 0
                if not side:continue
                for hold in (45,80):
                    p,seq=tokens(m,sig,hold)
                    if (side,hold) not in cache:
                        job=dict(start=k,end=k+hold+1,policy=p,policy_hash=digest(p),decision_ms=at,decision_available=at,
                                 wallet_start=w.state(1,m),rules=RULES,rules_hash=rules_hash,gestao=GESTAO)
                        q=replay(spec,frames,job)
                        cache[side,hold]=q if q['valid'] and q['state']=='closed' and not guarded(q) else None
                    q=cache[side,hold]
                    if not q:continue
                    net=D(q['flat_delta_native']);fees=D(q['account']['fees'])
                    freq[name]+=1
                    cases.append((net,fees,name,seq,hold))
            if not cases:continue
            gain,fees,name,seq,hold=max(cases,key=lambda c:c[0]);positive=gain>0
            cost=not positive and gain+fees>0
            if not positive:seq=tokens(m,'0')[1]
            row=dict(inicio=k-7,fim=k+81,mercado=m,estrategia=name if positive else 'aguardar',prazo=hold,
                liquido=str(gain),taxas=str(fees),x=x,seq=seq,recompensa=1. if positive else .1,
                focus='replicacao' if positive else 'custo' if cost else 'regime',
                refute='outra_autora' if positive else 'taxas' if cost else 'inversao',
                route='local' if positive else 'aguardar',reason='evidencia_local' if positive else 'risco',
                action='qualify' if positive else 'risk' if cost else 'challenge',constraint='livre' if positive else 'custo')
            # A segunda tarefa começa DEPOIS do desfecho. Nenhum valor liquidado volta à entrada original.
            e.k=k+81
            a.project.update(last=dict(net=str(gain),fees=str(fees)),evidence=[1])
            row['revisao']=encode(e,a,technical(e,m))
            row['causa']='lucro' if positive else 'taxas' if cost else 'equilibrio' if gain==0 else 'perda'
            row['execucoes_distintas']=sum(q is not None for q in cache.values())
            e.k=k
            out.append(row)
    return out,dict(freq)

def partition(rows,n):
    a,b=int(n*.60),int(n*.80)
    groups=[[z for z in rows if z['inicio']>=start and z['fim']<stop] for start,stop in ((0,a),(a,b),(b,n))]
    need(all(groups) and all(max(z['fim'] for z in x)<min(z['inicio'] for z in y) for x,y in zip(groups,groups[1:])),
         'blocos temporais insuficientes')
    return groups

def assess(name,net,rows):
    with torch.no_grad():
        return sum(float(objective(name,net,rows[i:i+16]))*len(rows[i:i+16]) for i in range(0,len(rows),16))/len(rows)
def review(row):
    need(row['fim']>row['inicio'] and row['revisao'] is not row['x'],'revisão inválida')
    return dict(row,x=row['revisao'],route='local',reason='evidencia_local',
                constraint='custo' if row['causa']=='taxas' else 'livre')
def spread(group,n):
    return [group[i*len(group)//n] for i in range(n)]
def lessons(train,name):
    pos=[q for q in train if q['estrategia']!='aguardar']
    neg=[q for q in train if q['estrategia']=='aguardar']
    n=min(len(pos),len(neg));yes=spread(pos,n);no=spread(neg,n)
    # Uma decisão ativa por abstenção. Diagnósticos separados para as três redes classificadoras.
    rows=[x for pair in zip(yes,no) for x in pair]
    if name!='daedalus':
        for cause in ('taxas','perda','lucro','equilibrio'):
            group=[row for row in train if row['causa']==cause]
            rows.extend(review(q) for q in spread(group,min(48,len(group))))
    import random
    random.Random(121).shuffle(rows)
    return rows
def fit(minds,t,ks):
    need(t['commitment']==TAPE and t['frames'][-1]['available']==FIRST,'fita de formação alterada')
    from economia import tape
    u,other=tape()
    need(u['commitment']==SECOND and FIRST<u['frames'][0]['available'] and u['frames'][-1]['available']==UNTIL,'ordem das fitas')
    early,f1=cohort(t,ks);later,f2=cohort(u,other)
    offset=len(t['frames'])
    for row in later:
        row['inicio']+=offset;row['fim']+=offset
    raw=early+later;freq=dict(Counter(f1)+Counter(f2))
    a=offset+int(.6*len(u['frames']));b=offset+int(.8*len(u['frames']))
    train,guard,test=[[z for z in raw if z['inicio']>=start and z['fim']<stop] for start,stop in ((0,a),(a,b),(b,offset+len(u['frames'])))]
    need(min(sum(z['estrategia']!='aguardar' for z in g) for g in (train,guard))>=2,'sem diversidade suficiente para formar')
    need(max(z['fim'] for z in train)<min(z['inicio'] for z in guard) and max(z['fim'] for z in guard)<min(z['inicio'] for z in test),'invasão de período')
    info=dict(fita=TAPE,segunda=SECOND,ate=UNTIL,programas=freq,exemplos=len(raw),conjunto=digest(raw),
              blocos=[dict(inicio=min(z['inicio'] for z in g),fim=max(z['fim'] for z in g),n=len(g),
                           classes=dict(Counter(z['estrategia'] for z in g))) for g in (train,guard,test)],
              redes={},ordens_reais=False,api=0,criterio='duas validações temporais por rede, sem reajuste no último bloco')
    for name in NAMES:
        net=minds.nets[name];net.requires_grad_(True)
        initial=signature(net)
        teacher=lessons(train,name)
        reflective=name!='daedalus'
        guard2=[review(q) for q in guard] if reflective else []
        test2=[review(q) for q in test] if reflective else []
        before=assess(name,net,test);review_before=assess(name,net,test2) if test2 else None
        checks=guard+guard2
        steps=[]
        # Duas passagens sobre treino. As janelas de validação não recebem gradiente.
        for _ in range(2):
            for i in range(0,len(teacher),32):
                steps.append(step_checked(net,name,teacher[i:i+32],checks))
        after=assess(name,net,test);review_after=assess(name,net,test2) if test2 else None
        info['redes'][name]=dict(inicial=initial,final=signature(net),passos=len(steps),
             aceitos=sum(z['aceito'] for z in steps),treino=len(teacher),epocas=2,teste_antes=before,
             teste_depois=after,revisao_antes=review_before,revisao_depois=review_after,
             elegivel=bool(after<before and (not reflective or review_after<review_before)),validacoes=steps)
        net.requires_grad_(False)
        print(name,'ajustes',info['redes'][name]['aceitos'],'de',len(steps),flush=True)
    info['curso121']=dict(prazos=[45,80],execucoes=sum(q['execucoes_distintas'] for q in raw),
        causas_treino=dict(Counter(q['causa'] for q in train)),prazos_positivos=dict(Counter(str(q['prazo']) for q in train if q['causa']=='lucro')),
        tecnicas=list(sorted(freq)),tarefa='decisão antes da entrada e revisão posterior separadas')
    return info

def load(minds,path,at):
    meta=json.loads((path/'formacao.json').read_text())
    need(not path.is_symlink() and not (path/'redes.pt').is_symlink() and meta['fita']==TAPE and meta['segunda']==SECOND and meta['ate']==UNTIL<at and
         meta['pacote']==sha(BASE/'SHA256SUMS') and sha(path/'redes.pt')==meta['pesos'],'formação inválida ou posterior')
    data=torch.load(path/'redes.pt',weights_only=True,map_location='cpu')
    need(set(data)==set(NAMES)==set(meta['redes']),'redes da formação')
    used={};rejected=[]
    for name in NAMES:
        net=minds.nets[name];row=meta['redes'][name]
        need(signature(net)==row['inicial'] and all(torch.isfinite(x).all().item() for x in data[name].values()),'modelo de origem')
        if not row['elegivel'] or row['teste_depois']>=row['teste_antes'] or not row['aceitos']:
            rejected.append(name);used[name]=row['inicial'];continue
        net.load_state_dict(data[name],strict=True)
        used[name]=signature(net)
        need(signature(net)==row['final'],'cópia da formação divergente')
    return dict(estado='aplicada',ate=UNTIL,fontes=[TAPE,SECOND],pesos=meta['pesos'],redes=used,originais=rejected)

def prepare(minds,at):
    if at<=UNTIL:return dict(estado='bloqueada_por_data')
    if rt.ROOT is None or not folder(rt.ROOT).is_dir():return dict(estado='sem_formacao_local')
    return load(minds,folder(rt.ROOT),at)
def build(root):
    dest=folder(root);minds=Ensemble()
    if dest.exists():
        load(minds,dest,UNTIL+1)
        print('R121_FORMACAO_VERIFICADA',dest);return
    runtime=rt.Runtime(minds)
    try:
        t,ks=tape_local()
        info=fit(minds,t,ks);info.update(dispositivo=runtime.device,pacote=sha(BASE/'SHA256SUMS'))
        with tempfile.TemporaryDirectory(dir=root,prefix='estagio119-') as tmp:
            folder0=Path(tmp)/'curso';folder0.mkdir()
            torch.save({n:{k:v.detach().cpu() for k,v in minds.nets[n].state_dict().items()} for n in NAMES},folder0/'redes.pt')
            info['pesos']=sha(folder0/'redes.pt')
            durable(folder0/'formacao.json',info)
            load(Ensemble(),folder0,UNTIL+1)
            os.rename(folder0,dest)
        print('R121_FORMACAO_OK',dest)
    finally:runtime.stop()
