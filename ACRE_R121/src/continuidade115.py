"""Assinatura de origem e continuidade somente entre campanhas PAPER completas."""
from pathlib import Path
import os,hashlib,json,torch
from r111_paper import need,digest
from r1115_execution import RULES,validate
from plasticidade import fingerprints
from fechamento import durable,sha
from mentes import BASE,ID
TTL=24*60*60*1000
def fresh(row,now):
    need(row['disponivel_ms']<now and row['vence_ms']==row['disponivel_ms']+TTL,'prazo inválido')
    return now<row['vence_ms']
def contract(e):
    return digest([ID,'115.0',e.variant,e.rules_hash,e.minds.ids,sha(BASE/'SHA256SUMS')])
def restore(e,s):
    ptr=e.out.parent/('memoria-121-'+e.variant+'.json')
    if not ptr.is_file():return
    if ptr.is_symlink():raise ValueError('ponteiro inválido')
    x=json.loads(ptr.read_text());src=e.out.parent/x['dir']
    need(src.resolve().parent==e.out.parent.resolve() and not src.is_symlink() and src.name.endswith('-60min'),'origem')
    f=src/'relatorio.json';need(sha(f)==x['report'],'relatório alterado')
    r=json.loads(f.read_text());meta=r['ciencia115']['continuidade']
    need(r['audit']['passed'] and r['mode']=='paper_nvidia' and r['tick']==149 and r['status']=='auditado' and
         r['session']!=e.session and r['variant']==e.variant and meta['versao']==contract(e),'estado incompatível')
    need(meta['ate']<e.frames[0]['available'],'memória posterior ao início da captura')
    file=src/'pesos115.pt';data=src/'memoria115.json'
    need(not file.is_symlink() and not data.is_symlink() and sha(file)==meta['pesos'] and sha(data)==meta['memoria'],'estado corrompido')
    if getattr(e,'cfg',{}).get('aprende117'):
        import shutil
        extra=meta['instrumentos117'];ckpt=src/'instrumentos117.pt'
        need(r['audit']['cerberos117']['validado'] and r['ciencia115']['cerberos']['fundacao']==s.cer.identity['fundacao'],'CERBEROS incompatível')
        s.learn117.restore(ckpt,extra,r['ciencia115']['cerberos']['treino117']['sha_final'])
        source=e.out/'inicio117.pt'
        with ckpt.open('rb') as inp,source.open('xb') as out:shutil.copyfileobj(inp,out)
        need(sha(source)==extra,'cópia inicial incorreta')
    weights=torch.load(file,weights_only=True,map_location='cpu')
    for n,model in e.minds.nets.items():model.load_state_dict(weights[n],strict=True)
    need(fingerprints(e.minds.nets)==r['ciencia115']['treino']['sha_final'],'pesos finais divergentes')
    all_rows=json.loads(data.read_text())
    need(len(all_rows)==meta['registros']<=8192,'contagem de memória')
    rows=[q for q in all_rows if fresh(q,e.frames[0]['available'])]
    for q in rows:
        need(digest(validate(q['policy']))==q['hash'] and q['direcao'] in (-1,1),'histórico corrompido')
        s.history[q['hash'],q['direcao']].append(q)
    s.ancestors=rows
    if getattr(e,'runtime119',None):e.initial119=dict(estado='continuidade',origem=x['report'])
    e.log('memoria115',dict(sessao=r['session'],ate=meta['ate'],origem=x['report'],quantidade=len(rows),vencidas=len(all_rows)-len(rows)))
def export(e,s):
    s.meta=None
    if e.live and not e.api_mock:
        f=e.out/'pesos115.pt';tmp=f.with_suffix('.pt.part')
        torch.save({n:{k:t.detach().cpu() for k,t in m.state_dict().items()} for n,m in e.minds.nets.items()},tmp);os.replace(tmp,f)
        d=e.out/'memoria115.json'
        # Últimos exemplos de cada direção. As provas importadas não autorizam alocação.
        rows=[q for group in s.history.values() for q in group[-4:]]
        def stamped(q):
            if 'disponivel_ms' in q:return q
            when=e.frames[q['publicado']]['available']
            return dict(q,disponivel_ms=when,vence_ms=when+TTL,sessao_origem=e.session)
        rows=sorted((stamped(q) for q in rows),key=lambda q:q['disponivel_ms'])[-8192:]
        durable(d,rows)
        s.meta=dict(versao=contract(e),ate=e.frames[e.k]['available'],pesos=sha(f),memoria=sha(d),registros=len(rows))
        if getattr(e,'cfg',{}).get('aprende117'):
            from treino117 import save_weights
            s.meta['instrumentos117']=save_weights(e.out/'instrumentos117.pt',s.learn117.nets)
def publish(path,r):
    if r.get('configuration',{}).get('aprende117'):
        from treino117 import NAMES
        attempts=r['ciencia115']['cerberos']['treino117']['tentativas']
        need(r['audit']['cerberos117']['validado'] and all(attempts.get(n,0)>0 for n in NAMES) and
             r['ciencia115']['continuidade']['instrumentos117']==sha(path/'instrumentos117.pt'),'CERBEROS não auditado')
    need(r['tick']==149 and r['mode']=='paper_nvidia' and r['audit']['passed'] and not r['orders_real'],'campanha incompleta')
    durable(path.parent/('memoria-121-'+r['variant']+'.json'),dict(dir=path.name,report=sha(path/'relatorio.json')))
