"""Production gate: a local, actual-foundation NEAT+METIS smoke must pass."""
import argparse,hashlib,json
from pathlib import Path
from metis_neural import sha,load_foundation
from athena_agora_r7 import audit_campaign
from metis_storage import confined,PROJECT
ROOT=Path(__file__).resolve().parent

def require(b,msg):
    if not b:raise SystemExit('PRÉ-VALIDAÇÃO BLOQUEADA: '+msg)

def check_foundation(f):
    m,d=load_foundation(f);require(m.parameters_count==1065829,'fundação original METIS (1.065.829 parâmetros) necessária');return sha(f)

def verify_report(path,fhash):
    r=json.loads(path.read_text());a=r.get('audit',{});s=r.get('stats',{});m=r.get('metis',{});c=m.get('counts',{});g=r.get('agora_r7',{});gs=g.get('stats',{})
    require(r.get('status') in ('complete','time_limit'),'execução interrompida ou incompleta');require(r.get('audit_status')=='passed','auditoria global não aprovada')
    require(r.get('neat_active') and s.get('neat_crossovers',0)>0 and s.get('neat_mutations',0)>0,'NEAT/crossover/mutação não demonstrados')
    require(m.get('enabled') and m.get('online') and m.get('transfer') and m.get('guiding') and m.get('foundation_sha256')==fhash and m.get('parameters_per_brain')==1065829 and c.get('online_steps',0)>0 and c.get('two_teacher_births',0)>0 and a.get('metis',{}).get('verified'),'METIS original, treino privado e transmissão neural não demonstrados')
    require(a.get('genius',{}).get('valid') and a['genius'].get('dual_parent_births',0)>0,'herança biparental não demonstrada')
    require(r.get('api',{}).get('mode')=='mock' and r['api'].get('calls',0)>0 and gs.get('settled',0)>0,'leilão+consulta fixture não liquidados')
    require(g.get('arm')=='D' and a.get('agora_r7',{}).get('auction_replay') and a['agora_r7']['total_cents']==133333 and g.get('conserved') and g.get('escrow')==0,'economia fechada ou replay não aprovado')
    require(gs.get('proof_receipts',0)>0 and gs.get('push_refs',0)+gs.get('push_methods',0)>0,'recibos/propagação não exercitados')
    require(r.get('synergy',{}).get('counts',{}).get('accepted',0)>0,'SYNERGY não exercitado')
    require(r.get('finance',{}).get('blind') and a.get('hephaestus') and a.get('holdout_binding'),'avaliação independente não concluída')
    audit_campaign(path.parent,r)
    return {'status':'passed','foundation_sha256':fhash,'report_sha256':sha(path),'report':str(path),'manifest_sha256':sha(ROOT/'R7_SHA256SUMS'),'scope':'R6 completo + economia R7 + portes funcionais PAIDEIA; políticas neurais originais PAIDEIA não transferidas. UI 3D exige conferência local.'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['check','record','gate']);ap.add_argument('--foundation',required=True,type=Path);ap.add_argument('--report',type=Path);args=ap.parse_args();f=confined(args.foundation,10);h=check_foundation(f)
    import importlib.metadata as md
    import neat,torch,numpy,msgpack
    require(md.version('neat-python')=='1.1.0','versão NEAT esperada 1.1.0; preserve o venv R6')
    marker=confined(PROJECT/'treinamento/preflight_ok.json')
    if args.mode=='check':print('DEPENDÊNCIAS OK | NEAT',md.version('neat-python'),'| torch',torch.__version__,'| Fundação',h);return
    if args.mode=='record':
        path=confined(args.report);v=verify_report(path,h);temp=marker.with_suffix('.tmp');temp.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n');temp.replace(marker);print('PRÉ-VALIDAÇÃO LOCAL APROVADA:',marker);return
    require(marker.is_file(),'execute primeiro bash executar_r7.sh preflight');old=json.loads(marker.read_text());v=verify_report(confined(old['report']),h);require(v==old,'manifesto, relatório ou fundação mudou; repita a pré-validação');print('GATE LOCAL OK. A campanha é R6 completo com portes funcionais, não transferência literal das redes PAIDEIA.')
if __name__=='__main__':main()
