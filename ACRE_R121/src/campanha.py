"""R117. Reexecução causal com um único relógio por braço e auditoria completa."""
from decimal import Decimal as D
from pathlib import Path
from collections import Counter,defaultdict
import time,json,shutil,statistics,contextlib,resource
from r111_paper import PRODUCTS,digest,need,load_tape
from r111_chronos import verify_session,now_ms
from fechamento import closed,finalize,durable,stage,sha,bundle
from economia import tape
from verificar import lines
from referencia import CommonAPI
from colonia import Colony,save
from pesquisa import Research,MODES,config
from painel import snapshot,Campus
from mentes import BASE
ARMS=('hf2','hf2_comum',*MODES)
def compact(r):
    return {k:v for k,v in r.items() if k not in ('wallet',)}|dict(frozen=r['wallet']['frozen'])
def record(source,reference=False):
    if reference:
        need(source is None,'Escolha uma única gravação')
        from verificar import tape_local
        t,ks=tape_local()
        return t,ks,len(t['frames'])-1,'referencia3610'
    if source is None:
        t,ks=tape()
        return t,ks,3607,'b4c0720'
    src=Path(source).resolve(strict=True)
    report=json.loads((src/'relatorio.json').read_text())
    need(report['mode'] in ('paper_nvidia','pilot') and report['audit']['passed'],'escolha uma captura R113, R114, R115, R116, R117, R118, R119 ou R121 auditada')
    t=load_tape(src/'CHRONOS/tape.json')
    need(t['commitment']==report['tape'] and report['audit']['tape']==report['tape'],'selo')
    ks=json.loads((src/'instantes.json').read_text())
    need(ks==sorted(set(ks)) and ks[0]>=7 and len(ks)==report['tick'] and ks[-1]<=report['frame']<len(t['frames']),'grade')
    events=[v['frame'] for v in lines(src/'oracle.jsonl') if v['kind']=='clock']
    need(events==ks,'ciclos da captura')
    return t,ks,report['frame'],'sessao_selada'
def run_one(dest,variant,t,ks,last,seed=42,pop=100,ui=None,source='b4c0720',nvidia=None,hook=lambda n:None,pack=True,
            scope=None,frames_out=True,src=None):
    need(variant in ARMS and nvidia is None and not dest.exists(),'replay isolado')
    args=dest,t['specs'],t['frames'],t['chronos']['session_id']
    opts=dict(pop=pop,seed=seed,seconds=3600,limit=96)
    if variant in MODES and config(variant)['adaptive']:opts['limit']=None
    if scope:opts.update(scope)
    if variant.startswith(('r116','r117','r118','r119','r121')) and src and (Path(src)/'insumos116.json').is_file() and 'contexto116' not in opts:
        context=Path(src)/'insumos116.json'
        original=json.loads((Path(src)/'relatorio.json').read_text())
        need(sha(context)==original['financeiro116']['insumos'],'insumos adulterados')
        opts['contexto116']=json.loads(context.read_text())['contexto']
    if variant=='hf2':e=Colony(*args,**opts)
    elif variant=='hf2_comum':e=CommonAPI(*args,**opts)
    else:e=Research(*args,variant=variant,**opts)
    e.planned_ticks=len(ks)
    if source=='sessao_selada':
        (dest/'CHRONOS').mkdir()
        shutil.copy2(Path(src)/'CHRONOS/tape.json',dest/'CHRONOS/tape.json')
    start=time.monotonic();begin=now_ms();metrics=[]
    try:
        hook('antes_selo')
        for k in ks:
            wall=time.monotonic()
            e.step(k,(e.frames[k]['available']-e.frames[ks[0]]['available'])/1000)
            at=time.monotonic()
            if frames_out:
                q=snapshot(e,'running')
                if ui:ui.show(q)
                save(dest/'quadro.json',q)
            metrics.append([e.tick,round(at-wall,6),round(time.monotonic()-at,6),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss])
            if e.tick%10==0:print(variant,e.tick,'/',len(ks),' | agendadas',e.c['scheduled'],flush=True)
        stage(dest,'fita_conferida',ui);hook('depois_selo')
        if not hasattr(e,'timeline'):save(dest/'instantes.json',list(ks))
        save(dest/'desempenho.json',metrics)
        extra=dict(mode='replay',source=source,started_ms=begin,elapsed=round(time.monotonic()-start,5),decision_latency='zero comum',
              clock_ms=e.frames[last]['available']-e.frames[ks[0]]['available'],branch=variant,simulated_api=True,atlas=False,fork=None)
        closed(e,last,t,extra,ui,hook)
        if frames_out:durable(dest/'quadro.json',snapshot(e,'aguarda_auditoria'))
        r=finalize(dest,t,ui,hook=hook,pack=False)
        if frames_out:
            final=snapshot(e,'complete')
            durable(dest/'quadro.json',final)
            if ui:ui.show(final)
        if pack:bundle(dest,hook)
        return r
    finally:
        if getattr(e,'runtime119',None):e.runtime119.stop()
        for f in (e.journal,e.ledger,e.proposals):
            if not f.closed:f.close()
def evolution(d):
    if not (d/'cientistas.json').exists():return {}
    hist=json.loads((d/'cientistas.json').read_text());sel=json.loads((d/'selecao.json').read_text())
    market=Counter();parents=Counter();pairs=[]
    for v in sel:
        a=hist[str(v['child'])];m=a['market'];market[m]+=1;parents.update(v['parents'])
        b=Counter(a['account'])
        peers=[x for x in hist.values() if x['market']==m and x['id']!=a['id'] and x['account'].get('turns',0)==b['turns'] and x['account'].get('scheduled',0)==b['scheduled']]
        # O grupo pode ser vazio. Não afrouxar pareamento a posteriori.
        pairs.append(dict(child=a['id'],market=m,turns=b['turns'],scheduled=b['scheduled'],peers=[x['id'] for x in peers],
                  return_delta=(b.get('return_sum',0)-statistics.mean(x['account'].get('return_sum',0) for x in peers)) if peers else None))
    return dict(replacements=market,parent_slots={str(k):v for k,v in parents.items()},matches=pairs)
def compare_dirs(arms,t,ks,last):
    # Comparação por período e mercado. Não há união por id de episódio entre trajetórias.
    by={};sets={};evo={};data={}
    for name,d in arms.items():
        r=json.loads((d/'relatorio.json').read_text());need(r['audit']['passed'] and r['audit']['tape']==t['commitment'] and r['frame']==last,'fita incompatível')
        if 'seed' in data:need(data['seed']==r['seed'] and data['population']==r['population'],'estado inicial desigual')
        else:data.update(seed=r['seed'],population=r['population'])
        need(r['api']['simulated'],'não misturar API real e simulada')
        jobs={j['id']:j for j in lines(d/'agendados.jsonl')};results={z['id']:z['result'] for z in lines(d/'episodios.jsonl')}
        need(all(j['start'] in ks and j['decision_ms']==j['decision_available'] for j in jobs.values()),'latência ou relógio')
        need(r['tick']==len(ks) and r['branch']==name and r['tape']==t['commitment'],'identidade do braço')
        need(json.loads((d/'instantes.json').read_text())==ks,'instantes divergentes')
        dates=defaultdict(set);counts=defaultdict(Counter)
        for i,j in jobs.items():
            m=j['policy']['market'];k=j['start'];dates[m].add(k)
            bucket=(t['frames'][k]['available']-t['frames'][ks[0]]['available'])//600000
            lane='laboratorio-' if j.get('destino',{}).get('via')=='laboratorio' else ''
            c=counts[lane+m+'-'+str(bucket)];q=results.get(i)
            c['scheduled']+=1;c[q['state'] if q else 'pending']+=1
            if q and q['valid']:
                v=D(q['flat_delta_native']);c['net']+=v;c['positive']+=int(v>0);c['fees']+=D(q['account']['fees'])
        if 'indicadores' not in r:
            from indicadores import collect
            r['indicadores']=collect(d,t,r)
        by[name]={'summary':compact(r),'periods':json.loads(json.dumps(counts,default=str)),'evolution':evolution(d)}
        sets[name]=dates
    all_dates={m:sorted(set.intersection(*(s[m] for s in sets.values()))) for m in PRODUCTS}
    return dict(**data,tape=t['commitment'],first=ks[0],last=last,cycle_sha=digest(ks),cycles=len(ks),common_frames=all_dates,
        arms=by,flat_control={'spot':'0 USDT','um':'0 USDT','cm':'0 BTC'},
        explanation='Por sessão e blocos de 10 min. Não há pareamento individual entre trajetórias. API simulada. HF2 nativo usa o simulador original.')
def experiment(dst,names,seed,src=None,ui=None,cycles=None,frames_out=True,reference=False,context=None):
    t,ks,last,source=record(src,reference)
    pilot=source=='sessao_selada' and len(ks)==12
    if cycles is not None:
        need(1<=cycles<=len(ks),'ciclos')
        if cycles<len(ks):ks=ks[:cycles];last=ks[-1]
    dst.mkdir(exist_ok=False)
    durable(dst/'plano.json',dict(arms=names,tape=t['commitment'],ticks=ks,last=last,seed=seed,population=100,zero_latency=True,
            manifest=sha(BASE/'SHA256SUMS'),scope='regressão',promote=False,api='simulada',phase='pre'))
    from fontes116 import local
    if context:need(context.is_file() and not (src and (src/'insumos116.json').is_file()),'fonte ausente ou já incluída na sessão')
    custom=local(context) if context else []
    paths={}
    for name in names:
        p=paths[name]=dst/name
        extra=dict(seconds=240,limit=4) if pilot else {}
        if custom and name.startswith(('r116','r117','r118','r119','r121')):extra['contexto116']=[[0,row] for row in custom]
        result=run_one(p,name,t,ks,last,seed,ui=ui,source=source,frames_out=frames_out,src=src,scope=extra)
        print(name,result['markets'],flush=True)
        if result.get('financeiro116',{}).get('disciplina121'):
            print('R121_APRENDIZADO',result['financeiro116']['disciplina121'],flush=True)
    r=compare_dirs(paths,t,ks,last)
    durable(dst/'comparacao.json',r)
    if any(n.startswith(('r119','r121')) for n in names) and all(n.startswith(('r118','r119','r121')) for n in names):
        from resultado119 import write
        import runtime119 as rt
        from formacao119 import folder
        if len({bool((v['summary']['ciencia115'].get('cerberos') or {}).get('fundacao')) for v in r['arms'].values()})==1:
            write(dst.parent/('VALIDACAO_'+dst.name+'.json'),paths,folder(rt.ROOT)/'formacao.json' if rt.ROOT else None)
    print('R121_REPLAY_AUDITADO',dst,flush=True)
