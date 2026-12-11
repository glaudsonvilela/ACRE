"""Fail-closed local gate. No external API, network or fabricated foundation."""
import argparse,json,shutil,subprocess,importlib.metadata as md
from pathlib import Path
from metis_storage import PROJECT,confined,require_mount
from metis_neural import load_foundation,atomic_json
from olympus_runtime import HASHES,PARAMS,verify_weights,sha,load_daedalus
import atlas_r10,hermes,meduza

ROOT=Path(__file__).resolve().parent
BASE=PROJECT.parent
METIS=BASE/'R8-COGNITION/treinamento/fundacao/foundation_r8.pt'
PANEL_SHA='dc1dae7dfb3568b89cd72b189699627208ddd3840198258ef628da0b815add95'
VERSION='ACRE-ST040-ATHENA-R10.3-OLYMPUS'
R104_VERSION='ACRE-ST040-ATHENA-R10.4-EVOLUTION'
R105_VERSION='ACRE-ST040-ATHENA-R10.5-LOGOS-CHAOS'
R106_VERSION='ACRE-ST040-ATHENA-R10.6-PRAXIS-TELOS'
R107_VERSION='ACRE-ST040-ATHENA-R10.9-LOGISTIKOS-MODULAR'
def need(ok,msg):
    if not ok:raise RuntimeError('OLYMPUS BLOQUEADO: '+msg)
def memory():
    for l in Path('/proc/meminfo').read_text().splitlines():
        if l.startswith('MemAvailable:'):return int(l.split()[1])*1024
    return 0
def check(arm,load=False,r104=False,r105=False,r106=False,r107=False):
    need(not r107 or r106,'R10.7+ requires R10.6');need(not r106 or r105,'R10.6 requires R10.5');need(not r105 or r104,'R10.5 requires R10.4')
    require_mount(50 if r104 else 35);need(ROOT==PROJECT,'raiz incorreta')
    need(memory()>=6*1024**3,'RAM disponível abaixo de 6 GiB; feche aplicações')
    need(md.version('neat-python')=='1.1.0','NEAT-Python 1.1.0 necessário')
    subprocess.run(['sha256sum','--check','--quiet','R10_SHA256SUMS'],cwd=ROOT,check=True)
    need(METIS.is_file() and METIS.resolve()==METIS,'METIS treinado ausente/redirecionado')
    confined(METIS,35)
    if r106:
        from r109_metis_curriculum import verify_foundation
        verify_foundation(METIS)
    for v in HASHES:
        for p in verify_weights(v).values():confined(p,35)
    p=verify_weights(arm)
    need(sha(ROOT/'acre_st040_athena_cinematic.html')==PANEL_SHA,'Campus Vivo alterado')
    atlas=atlas_r10.inventory(ROOT/'data/btcusdt.csv',ROOT/'treinamento/atlas')
    if load:
        import torch
        torch.set_num_threads(2)
        net,b=load_foundation(METIS)
        need(net.parameters_count==9307239 and b.get('epoch',0)>=1 and not b.get('fixture_random'),'METIS real de 9.307.239 parâmetros exigido')
        del net,b
        for v in HASHES:
            pp=verify_weights(v);h=hermes.load(pp['hermes']);m,_=meduza.load(pp['meduza']);d=load_daedalus(pp['daedalus'])
            need(sum(x.numel() for x in h.parameters())==PARAMS['hermes'] and m.count()==PARAMS['meduza'] and d.count()==PARAMS['daedalus'],'arquitetura incompatível')
            del h,m,d
    if r106:
        from r106_chaos import bank_identity
        chaos=bank_identity()
    else:chaos={}
    return {'arm':arm,**({'chaos106':chaos} if r106 else {}),'distribution':sha(ROOT/'R10_SHA256SUMS'),'metis':sha(METIS),
            'hermes':sha(p['hermes']),'meduza':sha(p['meduza']),'daedalus':sha(p['daedalus']),
            'panel':PANEL_SHA,'data':atlas['base']['sha256']}
def marker(arm,r104=False,r105=False,r106=False,r107=False):return ROOT/'treinamento'/(('r109_preflight_' if r107 else 'r106_preflight_' if r106 else 'r105_preflight_' if r105 else 'r104_preflight_' if r104 else 'olympus_preflight_')+arm+'.json')
def validate_report(path,h,r104=False,r105=False,r106=False,r107=False):
    path=confined(path);r=json.loads(path.read_text());a=r.get('audit',{});d=r.get('daedalus',{});api=r.get('api',{});g=r.get('agora_r7',{})
    need(r.get('version')==(R107_VERSION if r107 else R106_VERSION if r106 else R105_VERSION if r105 else R104_VERSION if r104 else VERSION) and r.get('olympus_arm')==h['arm'] and r.get('status') in ('complete','time_limit') and r.get('audit_status')=='passed','relatório de pré-validação inválido')
    need(not r.get('stats',{}).get('resource_stop',0) and r.get('neat_active') and r.get('tick',0)>0,'recursos ou NEAT não confirmados')
    need(r.get('metis',{}).get('foundation_sha256')==h['metis'] and a.get('metis',{}).get('verified'),'METIS/auditoria')
    z=r.get('meduza',{})
    need(z.get('foundation_sha256')==h['meduza'] and z.get('hermes_sha256')==h['hermes'] and a.get('meduza',{}).get('passed'),'MEDUZA/HERMES/auditoria')
    need(d.get('model_sha256')==h['daedalus'] and d.get('counts',{}).get('new_measured',0)>0,'DAEDALUS não gerou experimento integralmente medido')
    need(api.get('mode')=='mock' and api.get('valid',0)>0 and api.get('calls',0)>0 and g.get('stats',{}).get('settled',0)>0,'Prometheus MOCK não completado')
    need(any(x.get('valid') and (x.get('olympus_context') or {}).get('rows',0)>0 for x in api.get('records',[])),'contexto ampliado não confirmado')
    need(g.get('arm')=='E' and g.get('conserved') and g.get('escrow')==0 and a.get('agora_r7',{}).get('auction_replay'),'AGORA/auditoria')
    need(a.get('genius',{}).get('valid') and a.get('hephaestus',{}).get('valid') and a.get('episteme',{}).get('passed') and a.get('discovery',{}).get('passed') and a.get('holdout_binding'),'mecanismos e reserva não auditados')
    manifest=json.loads((path.parent.parent/'manifest.json').read_text())
    settings=manifest['settings']
    need(settings.get('population')==(100 if r107 else 40) and settings.get('max_population')==(100 if r104 else 50) and bool(settings.get('r104'))==r104 and settings.get('mock_api') and settings.get('olympus_arm')==h['arm'],'configuração prévia incompatível')
    if r104:
        need(r.get('r104') and a.get('r104',{}).get('passed'),'auditoria EVOLUTION ausente')
        need((path.parent/'r104_research_continuity.json').is_file(),'dossiês de continuidade ausentes')
        need(any(t.get('transport',{}).get('mode')=='delimited' for t in r['episteme'].get('responses',[])),'transporte R10.4 não exercitado')
    if r105:
        need(settings.get('r105') and not settings.get('r105_literature') and a.get('r105',{}).get('passed'),'R10.5 MOCK audit missing')
        need(r.get('r105',{}).get('branches',0)>0 and r.get('r105',{}).get('documents',0)>0,'CHAOS/ATLAS MOCK not exercised')
    if r106:
        c=r.get('r106',{}).get('chaos',{});expected=h['chaos106']
        need(settings.get('r106') and a.get('r106',{}).get('passed') and c.get('selections',0)>0,'R10.6 neural branches not exercised')
        need(all(c.get(k)==v for k,v in expected.items()) and not c.get('fixture'),'R10.6 neural weights/catalog mismatch')
    if r107:
        need(settings.get('r107') and a.get('r107',{}).get('passed') and a['r107'].get('trials',0)>0,'SOPHIA Universal not exercised')
        need(a['r107'].get('metis_interface',{}).get('decisions',0)>0,'METIS interface not exercised')
        stats=r.get('finance',{}).get('stats',{})
        need(stats.get('logistikos_bridge_composed',0)>0 and stats.get('logistikos_bridge_measured',0)>0,'LOGISTIKOS bridge not measured in MOCK')
    need(manifest['source_hashes']=={p.name:sha(p) for p in ROOT.glob('*.py')},'código alterado desde a pré-validação')
    return {'status':'passed','hashes':h,'report':str(path),'report_sha256':sha(path),'manifest_sha256':sha(path.parent.parent/'manifest.json'),
            'scope':f'{100 if r107 else 40} fundadoras, máximo {100 if r104 else 50}, MOCK. Integridade técnica, não superioridade científica.'}
def gate(arm,r104=False,r105=False,r106=False,r107=False):
    h=check(arm,r104=r104,r105=r105,r106=r106,r107=r107)
    p=marker(arm,r104,r105,r106,r107);need(p.is_file(),'execute primeiro o preflight '+arm)
    old=json.loads(p.read_text());need(old==validate_report(Path(old['report']),h,r104,r105,r106,r107),'pré-validação alterada ou incompatível')
    print('GATE OLYMPUS OK |',arm,flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['check','record','gate']);p.add_argument('arm',choices=['candidate','baseline']);p.add_argument('--report',type=Path);p.add_argument('--r104',action='store_true');p.add_argument('--r105',action='store_true');p.add_argument('--r106',action='store_true');p.add_argument('--r107',action='store_true')
    a=p.parse_args()
    if a.r107 and not a.r106:raise ValueError('R10.7 requires R10.6 flag')
    if a.r106 and not a.r105:raise ValueError('R10.6 requires R10.5 flag')
    if a.r105 and not a.r104:raise ValueError('R10.5 requires R10.4 flag')
    if a.mode=='gate':gate(a.arm,a.r104,a.r105,a.r106,a.r107);return
    h=check(a.arm,load=a.mode=='check',r104=a.r104,r105=a.r105,r106=a.r106,r107=a.r107)
    if a.mode=='record':
        need(a.report is not None,'relatório necessário')
        atomic_json(confined(marker(a.arm,a.r104,a.r105,a.r106,a.r107)),validate_report(a.report,h,a.r104,a.r105,a.r106,a.r107));print('PRE-VALIDACAO OLYMPUS APROVADA',flush=True)
    else:print(json.dumps(h,indent=2),flush=True)
if __name__=='__main__':main()
