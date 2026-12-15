"""Reconstrói sinais de entrada, genética, escolhas, créditos de aprendizagem e cadernos de posição."""
from types import SimpleNamespace
from collections import Counter
from copy import deepcopy
from verificar import lines
from genetica116 import Frames,Finance,CAT116,Portfolio,genotype,GENES,branch,read,extract,horizon,CAT
from r111_paper import digest,need
from fechamento import sha
def validate116(d,r,t):
    data=r['financeiro116'];cfg=r['configuration'];raw=read(d/'insumos116.json')
    need(data['insumos']==sha(d/'insumos116.json') and data['estado']==sha(d/'linhagens116.json'),'insumos ou cadernos alterados')
    old=raw['anterior'];feed=Frames(t['frames'])
    for slot,item in raw['contexto']:
        need(type(slot)==int and 0<=slot<=r['frame'] and item['disponivel_ms']<=data['ate'],'ciclo da fonte')
        feed.add([item],slot)
    if r['mode']!='paper_nvidia':need(not old,'memória indevida no controle')
    long=Portfolio(old.get('livros'));people={};seat={};s=SimpleNamespace(skill=deepcopy(old.get('resumo',{})),pairs=Counter())
    archive=None;themes=Counter();types=Counter();history_proofs=0;expected_proof=None
    s.stats119={};s.school=None
    if cfg.get('disciplina121'):
        from disciplina121 import School
        s.school=School(r['seed'],old.get('disciplina121'))
    if cfg.get('curso119'):
        from historico119 import Archive
        from estrategias119 import plan
        archive=Archive();feed.institucional119=cfg['fluxos119']
        if cfg['historico119']:long.archive119=archive
    jobs={j['id']:j for j in lines(d/'agendados.jsonl')};done={j['id']:j for j in lines(d/'episodios.jsonl')}
    charts=set();last=None;initial=None;count=Counter();stats=Counter();tested=0;events=[]
    for ev in lines(d/'oracle.jsonl'):
        v=ev['data'];tag=ev['kind'];k=ev['frame'];turn=ev['tick']
        if tag=='birth':
            i=v['id'];parents=[people[x].genes for x in v['parents']]
            expect=old['genes'][str(i)] if not parents and old else genotype(r['seed'],i,parents,cfg['genetica'])
            need({n:v['genes'][n] for n in GENES}==expect,'herança financeira inválida')
            people[i]=SimpleNamespace(id=i,market=v['market'],genes=v['genes'])
            if s.school:s.school.start(i)
            if not parents:seat[i]=i
        elif tag=='inicio116':initial=v
        elif tag=='selection':seat[v['child']]=seat.pop(v['retired'])
        elif tag=='mercado116':
            h=feed.refresh(k,t['specs'])
            need(k==v['k'] and v['sha']==h and v['campos']=={m:len(z) for m,z in feed.latest.items()},'indicadores divergentes')
            charts.add(k)
            if archive and cfg['historico119']:
                need(expected_proof is None,'ciclo histórico ausente')
                expected_proof=dict(ate=k,sha=archive.step(feed,k))
            if cfg['horizontes']:
                for i in sorted(seat):
                    if people[i].market=='spot':
                        long.step(seat[i],i,people[i].genes,feed[k],feed.latest['spot'],t['specs']['spot'])
        elif tag=='historico119':
            need(v==expected_proof and k==v['ate'],'reprodução do histórico')
            history_proofs+=1;expected_proof=None
        elif tag=='prazo116':events.append(v)
        elif tag=='schedule':
            j=jobs[v['id']];a=people[j['author']];fields=extract(j['policy'])|extract(j['alternative']);values=feed.latest[a.market]
            need(k==feed.at and fields<=set(values),'fonte ausente')
            if s.school:
                need(j['research'].get('disciplina121')==s.school.plan(j),'decisão econômica alterada')
            study=j['research'].get('financeiro116')
            if fields:
                need(study==dict(quadros=k,campos={key:values[key] for key in fields},perfil=horizon(a.genes)[0]),'proveniência financeira')
                count.update(fields);stats.update(key.split('_',2)[2] for key in fields)
            else:need(not study,'registro financeiro sem uso')
            if j['origin']=='financeiro116':
                if archive and cfg['estrategias119']:
                    decision=plan(a,turn,r['seed'],values,s.skill,archive,s.stats119,s.school)
                    need(decision and decision[2]==j['research'].get('curso119'),'currículo divergente')
                    expected_pair=decision[:2];themes[decision[2]['tema']]+=1;types[decision[2]['tipo']]+=1
                else:expected_pair=branch(a,turn,r['seed'],values,s.skill)
                need(cfg['instrumentos'] and expected_pair==(j['policy'],j['alternative']),'escolha da estratégia')
                need(j['parents']==[digest([key,values[key]]) for key in sorted(fields)],'fontes das ferramentas')
                tested+=1
        elif tag=='result':
            q=done[v['id']];Finance.learn(s,jobs[v['id']],q['result'],q['other'])
        elif tag=='fim116':last=v
    if archive:
        archive.sync()
        need(history_proofs==(len(charts) if cfg['historico119'] else 0) and expected_proof is None,'histórico incompleto')
        need(data['curso119']==dict(historico=archive.report(),temas=dict(themes),orcamento=dict(types),aprendizado=s.stats119),
             'balanço do curso')
    expected=dict(livros=long.finish(),genes={str(slot):{n:people[i].genes[n] for n in GENES} for i,slot in seat.items()},resumo=s.skill)
    if s.school:
        expected['disciplina121']=s.school.state()
        need(s.school.report()==data['disciplina121'] and s.school.trace==read(d/'revisoes121.json'),
             'memória econômica alterada')
    need(expected==read(d/'linhagens116.json') and len(seat)==r['population'],'estado final das linhagens')
    need(events==long.records==read(d/'posicoes116.json') and long.summary()==data['horizontes'],'compromissos de longo prazo')
    need(initial==dict(versao=1,anterior=digest(old),catalogo=digest(CAT if archive else CAT116)) and last==data and stats==Counter(data['ferramentas'])
         and count==Counter(data['expressoes']) and s.pairs==Counter(data['pares']) and len(charts)==r['tick'],'balanço dos instrumentos')
    need(data['ate']==feed[r['frame']]['available'] and data['externos']==len(raw['contexto']) and data['disponiveis']==sorted(feed.facts)
        and Counter(data['perfis'])==Counter(horizon(people[i].genes)[0] for i in seat),'perfil, origem ou relógio')
    return dict(t,frames=feed),dict(validado=True,quadros=len(charts),genes=len(people),propostas=tested,campos=len(count),prazos=len(events))
