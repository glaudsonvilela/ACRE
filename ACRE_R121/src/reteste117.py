"""Reavalia apenas a aprendizagem dos instrumentos sobre eventos originais, em ordem.
A carteira, as respostas e os checkpoints da campanha permanecem intocados.
"""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import json
from r111_paper import need,digest,PRODUCTS,load_tape
from verificar import verify,lines
from fechamento import durable,sha
from ciencia115 import evidence,INVEST,Science
from cerberos117 import Adaptive
from treino117 import NAMES

BUILD='614f731e32814ec80eb4cad999821f784636c25cf5f65ab2c64119d1cf5aa452'

def source_dir(root,explicit=None):
    root=Path(root).resolve()
    if explicit:
        d=Path(explicit).absolute()
        need(d.parent==root and d==d.resolve() and d.is_dir() and d.name.endswith('-60min'),'Indique a pasta original da hora dentro de R112-DADOS')
        return d
    dirs=[d for d in root.glob('R117-1-*-60min') if d.is_dir() and not d.is_symlink() and (d/'relatorio.json').is_file()]
    need(dirs,'Sem sessão R117.1 com relatório em '+str(root))
    return max(dirs,key=lambda d:d.name)

def read(p):
    with p.open() as f:return json.load(f)

def coverage(t):
    return dict(grupos=t['grupos'],tentativas={n:t['tentativas'].get(n,0) for n in NAMES},
                aceitos={n:t['aceitos'].get(n,0) for n in NAMES},recusas=t['recusas'],
                completos=all(t['tentativas'].get(n,0)>0 for n in NAMES),
                pesos_alterados=[n for n in NAMES if t['sha_inicial'][n]!=t['sha_final'][n]],
                erro_original=t['mae'].get('original/mistura'),erro_adaptado=t['mae'].get('adaptado/mistura'))

def differences(financial):
    sums=defaultdict(Counter)
    for market,group in financial['mercados'].items():
        for name,row in group.items():
            sums[name].update({key:row.get(key,0) for key in ('pares','instrumento_diferente','diferentes','superior','inferior')})
    return {n:dict(v) for n,v in sums.items()}

def bridge(d,r,t,mode,relative=False,*,recomendacoes=None):
    """Um grupo por mercado em observação. Todas as ações vêm da sessão antiga."""
    ce=r['ciencia115']['cerberos']
    before=ce['treino117']
    advisor=Adaptive(mode,relative)
    learn=advisor.learning
    if before['restaurado']:
        learn.restore(d/'inicio117.pt',before['restaurado'],before['sha_inicial'])
    need(learn.initial==before['sha_inicial'],'pesos iniciais divergentes')
    jobs={j['id']:j for j in lines(d/'agendados.jsonl')}
    done={v['id']:v for v in lines(d/'episodios.jsonl')}
    contrasts=d/'contrastes117.json'
    need(sha(contrasts)==r['contribuicao117']['sha256'],'contrastes alterados')
    comparable=read(contrasts)
    recommendations={};shifts={}
    e=SimpleNamespace(tick=0,k=0)
    groups={};steps=[];samples=defaultdict(list);targets=set()
    old={};rounds=[];reported=[];used=set();clocks=0;first=None
    def log(tag,z):
        nonlocal first
        if tag=='bloco117':
            ids=z['alvos']
            need(not (targets & set(ids)) and len(set(ids))==4,'prova repetida')
            targets.update(ids)
            need(len({jobs[n]['start'] for n in ids})==4 and all(z['ate']<jobs[n]['start'] and
                done[n]['frame']<=e.k for n in ids),'alvos fora de ordem')
            groups[z['contexto']]=dict(mercado=z['mercado'],previsao=z['ate'],publicacao=e.k,alvos=ids)
        elif tag=='ajuste117':
            a,b=z['treino'],z['validacao']
            need(len(a)>=2 and b and not set(a)&set(b) and not used&set(b),'separação inválida')
            need(max(groups[c]['publicacao'] for c in a)<min(groups[c]['previsao'] for c in b)
                 and max(groups[c]['publicacao'] for c in b)<=e.k,'vazamento temporal')
            need(set(z['passos'])==set(NAMES),'especialista ausente')
            used.update(b)
            if first is None:first=e.tick
            steps.append(dict(ciclo=e.tick,quadro=e.k,treino=a,validacao=b,
                       motivos={n:v['motivo'] for n,v in z['passos'].items()}))
    e.log=log
    for row in lines(d/'oracle.jsonl'):
        tag=row['kind'];z=row['data'];e.k=row['frame'];e.tick=row['tick']
        if tag=='mercado116':
            clocks+=1
            need(e.tick==clocks and z['k']==e.k,'relógio divergente')
            if e.tick%6==0:
                learn.step(e)
                for m in PRODUCTS:advisor.refresh(e,m,samples[m])
        elif tag=='cerberos115':
            m=z['mercado']
            need(advisor.pools[m]['context']==digest(z['ids']) and z['ate']==e.k,'contexto divergente')
            old[m]=dict(m=m,ate=e.k,inicios={})
            rounds.append(old[m])
        elif tag=='bloco117':
            reported.append(tuple(z['alvos']))
        elif tag=='result':
            idx=z['id'];q=done[idx];j=jobs[idx];res=q['result']
            if not q['proof'] or not res['valid'] or res['state']!='closed':continue
            need(res['settled_at']<=e.k==q['frame'] and q['proof']==z['proof'],'tempo ou revisão divergente')
            v=evidence(j,res,q['proof'],e.k,t['frames'][j['start']])
            m=v['mercado'];obs=j['research']['observation']
            samples[m].append((v,obs))
            if m in old and v['inicio']>old[m]['ate'] and len(old[m]['inicios'])<4:
                old[m]['inicios'].setdefault(v['inicio'],idx)
            numeric={k:Decimal(x) for k,x in obs.items()}
            advisor.observe117(e,m,v,numeric)
            if Decimal(v['liquido'])<0 and j['origin'] not in INVEST:
                edit='custo' if v['causa']=='taxas' else 'lado' if m!='spot' and v['causa']!='protecao' else 'prazo'
                advisor.advise(m,numeric,v['direcao'],j['policy'],edit,j['author'])
                if advisor.comparison:
                    recommendations[idx]=advisor.comparison
                    pool=advisor.pools[m]
                    # O resíduo privado é idêntico nas duas alternativas.
                    shifts[idx]=max(abs(float(x)-float(y)) for x,y in zip(pool['mix'],pool['original']['mistura']))
    need(clocks==e.tick==r['tick'] and e.k==r['frame'],'fecho ausente')
    expected=[tuple(z['inicios'].values()) for z in rounds if len(z['inicios'])==4]
    need(len(rounds)==ce['rodadas']==advisor.stats['rodadas'] and len(reported)==before['grupos'] and
         sorted(expected)==sorted(reported),'não foi possível reproduzir os grupos da R117.1')
    learn.step(e);learn.check()
    need(len(groups)==learn.samples and len(targets)==4*len(groups),'cobertura divergente')
    totals=Counter(v['mercado'] for v in groups.values())
    data=learn.summary()
    changes=Counter(pares=0,instrumento_diferente=0,sugestao_diferente=0,estrategia_diferente=0)
    # Só agora consultar a seleção retrospectiva de pares comparáveis.
    # Não usar o resultado para aceitar pesos nem substituir as ações antigas.
    for row in comparable:
        choice=recommendations[row['fonte']]
        decision=jobs[row['teste']]
        p=decision['alternative']
        need(row['mercado']==p['market'] and decision['parents'][0]==done[row['fonte']]['proof'],
             'origem do contraste')
        def policy(k):
            return Science.mutate(p,choice['mudancas'][k]) or Science.mutate(p,'prazo')
        changes['pares']+=1
        changes['instrumento_diferente']+=int(choice['escolhas']['adaptado']!=choice['escolhas']['original'])
        changes['sugestao_diferente']+=int(choice['mudancas']['adaptado']!=choice['mudancas']['original'])
        changes['estrategia_diferente']+=int(policy('adaptado')!=policy('original'))
        families=['sem_G1','sem_G2','sem_G3']
        removed=[k for k in choice['mudancas'] if k.startswith('sem_')]
        changes['qualquer_retirada_muda_estrategia']+=int(any(policy(k)!=policy('adaptado') for k in removed))
        changes['qualquer_retirada_muda_instrumento']+=int(any(choice['escolhas'][k]!=choice['escolhas']['adaptado'] for k in removed))
        changes['pontuacao_alterada']+=int(shifts[row['fonte']]>1e-8)
        changes['estrategia_sem_familia']+=int(any(policy(k)!=policy('adaptado') for k in families))
        changes['instrumento_sem_familia']+=int(any(choice['escolhas'][k]!=choice['escolhas']['adaptado'] for k in families))
    changes['maior_mudanca_pontuacao']=max((shifts[z['fonte']] for z in comparable),default=0.)
    if recomendacoes is not None:recomendacoes.update(recommendations)
    need(len(recommendations)==ce['consultas'] and changes['pares']==r['contribuicao117']['pares'],
         'quantidade divergente de sugestões ou de pares')
    return dict(perfil=mode,modo='retrospectivo',publicado=False,api_nova=0,ordens_reais=False,
        sessao=r['session'],fita=r['tape'],origem=sha(d/'relatorio.json'),ciclos=clocks,
        escopo='Mesmos episódios e decisões. Mede elegibilidade e ajustes. Não estima o lucro de uma carteira nova.',
        anterior=coverage(before),rodadas=len(rounds),grupos_antigos_por_tamanho=dict(Counter(len(z['inicios']) for z in rounds)),
        novo=coverage(data),por_mercado=dict(totals),alvos_distintos=len(targets),
        primeira_tentativa=first,esperas=data['esperas'],em_avaliacao=advisor.progress(),
        grupos=groups,etapas=steps,sha_final=data['sha_final'],retencao=data['retencao'],
        comparacao_na_nova_janela=dict(changes),contrastes_originais=differences(r['contribuicao117']))

def retest(root,explicit,output):
    d=source_dir(root,explicit)
    print('Sessão de origem',d,flush=True)
    need(not any(x.is_symlink() for x in d.rglob('*')),'link inesperado na origem')
    r=read(d/'relatorio.json')
    need(r['build']==BUILD==r['audit_build'] and r['mode']=='paper_nvidia' and r['variant']=='r117_cerberos'
        and r['audit']['passed'] and r['audit']['cerberos117']['validado'] and r['status']=='auditado'
        and r['tick']==149 and not r['orders_real'],'Escolha uma campanha auditada da R117.1 com CERBEROS')
    from cerberos115 import HASH,available
    need(available() and r['ciencia115']['cerberos']['fundacao']==HASH,'fundação R8 ausente ou diferente')
    receipt=read(d/'fecho.json')
    need(receipt==dict(sha256=sha(d/'provisorio.json'),head=r['oracle']['head'],tape=r['tape'],session=r['session']),'selo alterado')
    p=read(d/'provisorio.json')
    need(all(p[k]==r[k] for k in ('ciencia115','api','markets','configuration','oracle','frame','tick')),'relatório divergente')
    print('Conferindo a fita e as provas do Oráculo. Sem chamada à NVIDIA.',flush=True)
    from r111_chronos import verify_public_origin
    from auditoria116 import validate116
    t=load_tape(d/'CHRONOS/tape.json')
    need(verify_public_origin(t) and t['commitment']==r['tape']==r['audit']['tape'],'fita divergente')
    t,fin=validate116(d,r,t)
    need(fin==r['audit']['financeiro116'],'indicadores divergentes')
    proof=verify(d,t,r)
    need(proof['passed'] and all(r['audit'][k]==v for k,v in proof.items()),'Oráculo divergente')
    print('Reavaliando G1, G2 e os três G3 com a R8 local.',flush=True)
    from comparacao118 import compare
    a=compare(d,r,t,'completo');n=a['novo']
    need(not output.exists(),'destino já existente')
    durable(output,a)
    print('Grupos concluídos',a['anterior']['grupos'],'→',n['grupos'],'| por mercado',a['por_mercado'])
    print('Tentativas',n['tentativas'],'| aceitos',n['aceitos'],'| recusas',n['recusas'])
    print('Erro médio da mistura original e adaptada nas novas janelas',n['erro_original'],n['erro_adaptado'])
    print('Nos pares originais, comparando cópias e referências com os novos grupos',a['comparacao_na_nova_janela'])
    print('Controle R117.2',a['controle117_2']['decisoes'])
    print('Sondas e carteira PAPER',a['triagem118']['transicoes'])
    for m in PRODUCTS:
        print('Sondas',m,'| originais',a['triagem118']['anterior']['sonda'][m],'| nova triagem',a['triagem118']['nova']['sonda'][m])
    print('Sinais de saída',a['saidas118']['contagens'],'| teste com proteção mantida',a['saidas118']['mercados'])
    lab=a['laboratorio118']
    print('Contraprovas em laboratório',lab['pares'],'| exclusões',lab['excluidas'])
    for market,row in lab['mercados'].items():
        print(market,lab['moedas'][market],'| variação líquida contra R117.2',row['delta_vs_controle117_2'],'| melhores',row['melhor_vs_controle117_2'],'| piores',row['pior_vs_controle117_2'])
    print('RETESTE_OFFLINE_OK' if n['completos'] else 'RETESTE_SEM_COBERTURA',output,flush=True)
    print('O OK indica cobertura e conclusão técnica do reteste. Examine os resultados por mercado.')
    print('O saldo e os pesos da campanha original foram preservados. Nenhuma promoção automática.')
    return a
