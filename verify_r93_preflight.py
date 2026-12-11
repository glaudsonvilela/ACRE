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
    if not cond:raise SystemExit('R9 BLOQUEADO: '+msg)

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
    hashes={'metis':sha(METIS),'meduza':sha(MEDUZA),'hermes':sha(HERMES),'distribution':sha(ROOT/'R931_SHA256SUMS')}
    print('NEAT',md.version('neat-python'),' | torch',torch.__version__,' | METIS época',b['epoch'],'| MEDUZA época',d['epoch'],flush=True)
    print(json.dumps(hashes,ensure_ascii=False),flush=True)
    return hashes

def verify_report(path,hashes):
    r=json.loads(path.read_text());a=r.get('audit',{});s=r.get('stats',{});m=r.get('metis',{});z=r.get('meduza',{});g=r.get('agora_r7',{});c=z.get('counts',{})
    need(r['version']=='ACRE-ST040-ATHENA-R9.3.1-SCIENCE-CINEMATIC' and r.get('status') in ('complete','time_limit') and r.get('audit_status')=='passed','pré-validação não concluída/aprovada')
    need(r.get('neat_active') and s.get('neat_crossovers',0)>0 and s.get('neat_mutations',0)>0,'NEAT/crossover/mutação não exercitados')
    need(m.get('foundation_sha256')==hashes['metis'] and m.get('parameters_per_brain')==9307239 and m.get('counts',{}).get('online_steps',0)>0 and a.get('metis',{}).get('verified'),'METIS R8/treino/auditoria não demonstrados')
    need(z.get('foundation_sha256')==hashes['meduza'] and z.get('hermes_sha256')==hashes['hermes'] and z.get('parameters_per_brain')==2230336 and a.get('meduza',{}).get('passed'),'MEDUZA/HERMES ou auditoria incompatível')
    need(c.get('inferences',0)>0 and c.get('messages',0)>0 and c.get('deliveries',0)>0 and c.get('inheritance_attempts',0)>0,'decisão/comunicação/herança MEDUZA não exercitadas')
    need(r.get('api',{}).get('mode')=='mock' and r['api'].get('calls',0)>0 and g.get('stats',{}).get('settled',0)>0,'consulta artificial não liquidada')
    need(g.get('arm')=='E' and g.get('conserved') and g.get('escrow')==0 and a.get('agora_r7',{}).get('auction_replay') and a['agora_r7']['total_cents']==160000,'livro-caixa de 12 fundadoras inválido')
    need(a.get('genius',{}).get('valid') and a['genius'].get('dual_parent_births',0)>0 and a.get('holdout_binding') and r.get('finance',{}).get('blind'),'herança/avaliação reservada não concluídas')
    audit_campaign(path.parent,r)
    print('MEDUZA: tentativas de treino durante a vida',c.get('plasticity_attempts',0),'aceitas',c.get('plasticity_accepted',0),flush=True)
    return {'status':'passed','hashes':hashes,'report':str(path),'report_sha256':sha(path),'scope':'Fixture local com pesos reais, NEAT e API artificial. Não certifica ganho cognitivo nem capacidade de 100 agentes.'}

def verify_stress(path,hashes):
    r=json.loads(path.read_text());p=json.loads((path.parent/'runtime_profile.json').read_text());m=r.get('metis',{});z=r.get('meduza',{});a=r.get('audit',{});g=r.get('agora_r7',{});stats=r.get('stats',{});c=z.get('counts',{})
    need(r.get('version')=='ACRE-ST040-ATHENA-R9.3.1-SCIENCE-CINEMATIC' and r.get('status')=='complete' and r.get('tick')==150 and r.get('audit_status')=='passed','stress50 precisa concluir os 150 ciclos e a auditoria')
    need(r.get('neat_active') and stats.get('neat_crossovers',0)>0 and stats.get('neat_mutations',0)>0 and a.get('metis',{}).get('verified') and a.get('meduza',{}).get('passed') and r.get('api',{}).get('mode')=='mock','NEAT ou auditoria ausente')
    need(c.get('inferences',0)>0 and c.get('messages',0)>0 and c.get('deliveries',0)>0 and c.get('inheritance_attempts',0)>0,'decisão, comunicação ou herança MEDUZA não exercitada')
    need(r.get('api',{}).get('calls',0)>0 and g.get('stats',{}).get('settled',0)>0,'consulta MOCK não liquidada')
    need(a.get('genius',{}).get('valid') and a['genius'].get('dual_parent_births',0)>0 and a.get('holdout_binding') and r.get('finance',{}).get('blind'),'herança ou reserva não concluída')
    need(m.get('foundation_sha256')==hashes['metis'] and z.get('foundation_sha256')==hashes['meduza'] and z.get('hermes_sha256')==hashes['hermes'],'fundação alterada')
    need(a.get('agora_r7',{}).get('total_cents')==533333 and g.get('arm')=='E' and g.get('conserved') and g.get('escrow')==0 and a.get('agora_r7',{}).get('auction_replay'),'conservação em 40 fundadoras')
    rows=p['per_cycle'];need(len(rows)==150 and [x['tick'] for x in rows]==list(range(1,151)) and rows[0]['population']==40 and all(x['population']<=50 for x in rows),'perfil incompleto')
    need(m.get('counts',{}).get('online_steps',0)>0 and 0<m['scheduler']['max_online_per_tick']<=2 and m['storage']['queue_peak']<=2 and z['storage']['queue_peak']<=2 and not m['storage']['pending_writes'] and not z['storage']['pending_writes'],'fila neural não demonstrada')
    need(any(s['record']['tick']==120 for s in r.get('seals',[])),'checkpoint 120 ausente')
    ep=r.get('episteme',{});need(a.get('episteme',{}).get('passed') and ep.get('mission',{}).get('id')=='BTC-HEDGE-ALTSIDE-01' and ep.get('counts',{}).get('graduations',0)>0 and ep.get('counts',{}).get('observations',0)>0 and ep.get('counts',{}).get('responses',0)>0,'missão, berçário ou interpretador não exercitados')
    for line in (path.parent/'runtime_events.jsonl').open():
        event=json.loads(line)
        if event['event']=='retire':need(event['payload']['reason']=='insufficient_energy_persistent','aposentadoria proibida')
    files=('runtime_profile.json','runtime_events.jsonl','r7_ledger.jsonl','acre_chain.sqlite','meduza_decisions.jsonl','meduza_messages.jsonl','metis_manifest.json','meduza_manifest.json')
    return {'status':'passed','hashes':hashes,'report':str(path),'report_sha256':sha(path),'evidence_sha256':{f:sha(path.parent/f) for f in files},'scope':'40 fundadoras, 150 ciclos, diagnóstico com API MOCK e dados sintéticos.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['check','record-stress','gate']);p.add_argument('--report',type=Path);a=p.parse_args();h=foundations()
    if a.mode=='check':return
    if a.mode=='record':
        need(a.report is not None,'relatório necessário');report=confined(a.report);v=verify_report(report,h);atomic_json(confined(MARKER),v);print('PRÉ-VALIDAÇÃO LOCAL APROVADA. Nenhuma API real usada.',flush=True);return
    if a.mode=='record-stress':
        need(a.report is not None,'relatório necessário');v=verify_stress(confined(a.report),h);atomic_json(confined(STRESS),v);print('PRÉ-VALIDAÇÃO LOCAL APROVADA | STRESS50 | 150 ciclos | checkpoint 120.',flush=True);return
    need(STRESS.is_file(),'execute primeiro bash executar_r931.sh preflight (stress50)');stress=json.loads(confined(STRESS).read_text());need(stress==verify_stress(confined(stress['report']),h),'stress50 alterado: repita a validação')
    require_mount(35);available=mem_available();need(available>=6*1024**3,f'MemAvailable {available/1024**3:.2f} GiB; necessários 6 GiB disponíveis. Feche LM Studio e outros programas; não faça swap em Ubuntu.')
    print('GATE OK | RAM disponível',round(available/1024**3,2),'GiB | SSD livre',round(shutil.disk_usage(PROJECT).free/1024**3,2),'GiB',flush=True)
if __name__=='__main__':main()
