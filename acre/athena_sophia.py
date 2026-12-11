"""Scientific base ported from verified R4. No legacy world imported."""
from __future__ import annotations
import collections as C, copy, hashlib, json, math, random
from pathlib import Path
import acre_st039_finance_r2 as fin
from athena_economy import category_for
import acre_st039_native as native
import acre_st039_market_r2 as market_tools
from athena_lab_r1 import build_lab
HERE=Path(__file__).resolve().parent

PDF_HASH='0ebd8dffc90113621b8ff002dcc0ad58528b4b95c58dc206390f482588b47898'

TIERS=((.5,0,512),(1.5,5,768),(3.,15,1024),(6.,30,1536),(10.,60,2048))

def sha(b):return hashlib.sha256(b).hexdigest()

def canonical(v):return fin.canonical(v).encode()

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def atomic(p,v):
    q=Path(p).with_suffix(Path(p).suffix+'.tmp');q.write_bytes(canonical(v));q.replace(p)

def library(path):
    data=json.loads(Path(path).read_text());need(data['sha256']==PDF_HASH and [x['page'] for x in data['pages']]==list(range(1,14)),'Biblioteca não corresponde ao PDF');return data

DOC_CHECKS={3:[('coverage_min',1-10000/(80000*.5),.75),('upside_cost',80000*.75*.25,15000)],4:[('short_vs_sale_down',80000*(-.5)*(1-.75),-10000)],5:[('margin_2x',60000/2,30000),('margin_3x',60000/3,20000),('cash_capacity_2x',20000*.8*2,32000),('cash_capacity_3x',20000*.8*3,48000)],7:[('put_floor',20000+40000+max(72000-40000,0)-4000,88000),('put_up',20000+120000+max(72000-120000,0)-4000,136000)]}

DOC_FACTS=[
 {'page':6,'subject':'hold_100','metric':'drawdown','scope':'2021-03-24/2026-09-03','value':.766},
 {'page':6,'subject':'hold_80_20','metric':'drawdown','scope':'2021-03-24/2026-09-03','value':.638},
 {'page':6,'subject':'put','metric':'drawdown','scope':'2021-03-24/2026-09-03','value':.761},
 {'page':6,'subject':'trend_3x','metric':'drawdown','scope':'2021-03-24/2026-09-03','value':.44},
 {'page':6,'subject':'put','metric':'terminal_usd','scope':'2021-03-24/2026-09-03','value':164537},
 {'page':6,'subject':'trend_3x','metric':'terminal_usd','scope':'2021-03-24/2026-09-03','value':165303},
 {'page':8,'subject':'permanent_3x','metric':'margin_defense_fraction','scope':'60 overlapping rolling windows','value':52/60},
 {'page':11,'subject':'momentum_3x','metric':'wins_fraction','scope':'60 rolling/base','value':35/60},
 {'page':11,'subject':'momentum_3x','metric':'wins_fraction','scope':'60 rolling/adverse joint assumptions','value':25/60},
 {'page':12,'subject':'sale_trend','metric':'drawdown','scope':'2021-03-24/2026-09-03','value':.448},
 {'page':12,'subject':'trend_3x','metric':'drawdown','scope':'2020-01/2026-11','value':.736},
 {'page':12,'subject':'hold_80_20','metric':'drawdown','scope':'2020-01/2026-11','value':.746},
 {'page':12,'subject':'sale_trend','metric':'drawdown','scope':'2020-01/2026-11','value':.533},
 {'page':12,'subject':'sale_trend','metric':'terminal_usd','scope':'2021-03-24/2026-09-03','value':163014},
]

PAGE_METHODS={2:['short_permanent'],4:['hold_80_20','sale_trend'],6:['hold_100_proxy','put_proxy'],8:['short_permanent','trend_3x','trend_momentum','fear_greed_proxy','stretched_proxy'],9:['trend_2x','trend_3x','trend_momentum'],12:['sale_trend','put_proxy']}

class BaseLab:
    def __init__(self,a,seed,folder,doc):
        self.a=a;self.seed=seed;self.folder=folder;self.doc=doc;self.r=random.Random(seed*13517+39);self.pages={x['page']:x['text'] for x in doc['pages']}
        self.dev_specs=[{'seed':seed*10009+100+i,'kind':kind,'days':a.market_days,'shock':1.,'cost':1.} for i,kind in enumerate(fin.REGIMES)]
        self.market=market_tools.Market(a.market_csv) if a.market_csv else None
        self.scope='historical_plus_synthetic_option_proxy' if self.market else 'synthetic_only'
        self.dev_specs=[dict(x,source='synthetic',execution='mark_high' if x['kind']=='gap' else 'threshold') for x in self.dev_specs]
        if self.market:
            historical=self.market.specs('1900-01-01',a.dev_until,a.market_days,limit=6);need(len(historical)>=2,'At least two non-overlapping historical development windows required')
            self.dev_specs+=historical
        self.paths=[market_tools.resolve(x,self.market) for x in self.dev_specs]
        # Independent precommitted test seeds, not exposed to agent context, prompts, training reward, or dashboard until freeze.
        self.test_specs=[{'seed':seed*7919+903701+i+1009*j,'kind':kind,'days':a.market_days,'shock':(.8,1.5)[j],'cost':(1.4,2.2)[j]} for j in range(a.test_sets) for i,kind in enumerate(fin.REGIMES)]
        self.test_specs=[dict(x,source='synthetic',execution='mark_high' if x['kind'] in ('gap','rally_crash','funding_squeeze') else 'threshold') for x in self.test_specs]
        if self.market:
            reserved=self.market.specs(a.test_from,'2099-12-31',a.market_days,limit=4);need(reserved,'Historical holdout unavailable');self.test_specs+=reserved
        self.test_commit=fin.digest(self.test_specs);self.nodes={};self.cache={};self.baselines={};self.archive={};self.rewarded_signatures=set();self.rewarded_failures=set();self.doc_comparisons={};self.challenges={};self.findings=[];self.count=C.Counter();self.history=[];self.research_log=C.deque(maxlen=80);self.seq=0;self.frozen=None;self.cultural=C.defaultdict(dict);self.question_cache={};self.pending_keys=set();self.doc_seen=set();self.best=None;self.native_count=C.Counter();self.local_remaining=0;self.research_evidence=[];self.verified_teach=set();self.peer_validated=set();self.math_records=[];self.known_adverts={};self.doc_excerpts=[]
        for k,v in fin.BASELINES.items():
            m=self.measure(v);i='B:'+k;self.baselines[k]=i;self.nodes[i]={'id':i,'author':0,'generation':0,'parents':[],'origin':'document_proxy','policy':v,'train':m,'ai_lineage':False,'pages':[],'hypothesis':'Referência baseada nas regras descritas; não reprodução do estudo original.'}
        self.reference=max((i for i in self.baselines.values() if self.feasible(self.nodes[i]['train'])),key=lambda i:self.nodes[i]['train']['quality']);self.best=self.reference
        atomic(folder/'financial_manifest.json',{'scope':self.scope,'dataset_sha256':self.market.digest if self.market else None,'min_retained':a.min_retained,'pdf_sha256':PDF_HASH,'development':self.dev_specs,'blind_commitment':self.test_commit,'score':'mean return -1.25 mean max drawdown -2 daily ES95 -0.08 mean liquidations -0.05 max(0,1-mean spot)','reference_dev':self.reference,'baseline_limit':'Puts and sentiment are proxies; historical daily execution/funding and normalization are approximations. Synthetic and historical paths are labelled. Not original Altside reproduction.'})
    def feasible(self,m):
        return m['spot_min']>=self.a.min_retained-1e-8 and (not self.a.no_liquidations or m['liquidations']==0)
    def rank(self,i):
        m=self.nodes[i]['train'];return (int(self.feasible(m)),m['quality'])
    def measure(self,p):
        h=fin.digest(p)
        if h not in self.cache:
            self.cache[h]=fin.evaluate(p,self.paths);self.count['simulations']+=len(self.paths);self.count['simulated_days']+=sum(map(len,self.paths))
        else:self.count['cache_hits']+=1
        return copy.deepcopy(self.cache[h])
    def remember(self,s,i,measure=None):
        s.fin_known.add(i)
        if measure is not None:s.fin_scores[i]=measure['quality'] if self.feasible(measure) else measure['quality']-10.
        if len(s.fin_known)>96:
            removable=sorted(s.fin_known-{s.fin_active,self.baselines['hold_80_20']},key=lambda k:s.fin_scores.get(k,-1e6));
            for k in removable[:len(s.fin_known)-96]:s.fin_known.discard(k);s.fin_scores.pop(k,None)
        if s.fin_scores:s.fin_active=max(s.fin_scores,key=lambda k:(s.fin_scores[k],k))
    def note(self,w,s,kind,**kw):
        row={'tick':w.tick,'ant':s.id,'generation':s.gen,'kind':kind,**kw};self.research_log.append(row);w.event('fin_'+kind,id=s.id,**kw);return row
    def add(self,w,s,p,parents,origin,hypothesis,question_ref=None):
        p=fin.normalize(p);need(all(x in s.fin_known and x in self.nodes for x in parents),'parent private knowledge')
        h=fin.digest(p);local=[i for i in s.fin_known if fin.digest(self.nodes[i]['policy'])==h]
        if local:self.count['duplicate_local']+=1;return -.035,None
        m=self.measure(p);case=next((x for x in reversed(s.fin_cases) if x['node'] in parents),None);repair=None
        if case:
            path=market_tools.resolve(case['spec'],self.market);actual=fin.aggregate([fin.simulate(p,path)]);self.count['simulations']+=1;self.count['simulated_days']+=len(path);repair=actual['quality']-case['quality'];self.count['repair_tests']+=1;self.count['repairs_positive']+=int(repair>.002 and actual['liquidations']<=case['liquidations'])
        parent_score=max((self.nodes[k]['train']['quality'] for k in parents),default=self.nodes[self.baselines['hold_80_20']]['train']['quality']);delta=m['quality']-parent_score
        self.seq+=1;i='S'+str(self.seq);node={'id':i,'author':s.id,'generation':s.gen,'parents':list(dict.fromkeys(parents)),'origin':origin,'policy':p,'train':m,'ai_lineage':origin=='prometheus' or any(self.nodes[k]['ai_lineage'] for k in parents),'pages':sorted(s.fin_pages),'hypothesis':str(hypothesis)[:900],'admissible':self.feasible(m),'question_ref':question_ref,'delta':delta,'tick':w.tick,'counterexample_repair':repair,'counterexample_parent':case['node'] if case else None};self.nodes[i]=node
        self.remember(s,i,m);self.count['proposals']+=1;self.count['origin_'+origin]+=1;self.count['positive']+=int(delta>1e-7);self.count['ai_positive']+=int(node['ai_lineage'] and delta>1e-7)
        desc=(round(m['coverage_mean']*4),round(m['put_mean']*4),round(m['spot_final_mean']*4),min(8,m['liquidations']),round(m['drawdown_worst']*5));old=self.archive.get(desc);elite=old is None or m['quality']>self.nodes[old]['train']['quality']
        if elite:self.archive[desc]=i;self.count['elite_updates']+=1
        novelty=m['signature'] not in self.rewarded_signatures
        # Archive can contain poor but different policies. Only measured gain over parent and a document baseline earns merit.
        ref=self.nodes[self.reference]['train'];relative=m['quality']-ref['quality'];reward=0.
        if self.feasible(m) and novelty and delta>.002 and relative>.002 and (repair is None or repair>=-1e-8):
            self.rewarded_signatures.add(m['signature']);self.count['novel_useful']+=1;reward=min(.15,2*min(delta,relative))
            if w.mode!='no_merit':w.reward(s,reward,'finance_verified_gain',fin.digest(p))
        if self.feasible(m) and m['quality']>self.nodes[self.best]['train']['quality']:self.best=i
        self.note(w,s,'proposal',node=i,parents=node['parents'],origin=origin,question_ref=question_ref,program_hash=h,signature=m['signature'],quality=m['quality'],delta=delta,reward=reward,elite=elite,counterexample_repair=repair)
        s.fin_last={'kind':'proposal','node':i,'delta':delta,'metrics':m,'hypothesis':node['hypothesis']};s.fin_stagnation=0 if delta>.002 else s.fin_stagnation+1
        return fin.clip(delta,-.5,.5),i
    def check_doc(self,w,s):
        choices=[pg for pg in s.fin_pages if pg in DOC_CHECKS and pg not in s.fin_checked]
        if not choices:return -.02
        pg=s.r.choice(sorted(choices));s.fin_checked.add(pg);checks=[{'name':k,'computed':a,'document':b,'ok':abs(a-b)<1e-6} for k,a,b in DOC_CHECKS[pg]];self.count['doc_checks']+=len(checks);self.count['doc_verified']+=sum(x['ok'] for x in checks);self.note(w,s,'doc_check',page=pg,checks=checks);s.fin_last={'kind':'doc_check','page':pg,'checks':checks};return .025
    def compare_document(self,w,s):
        pairs=[(i,j) for i,a in enumerate(DOC_FACTS) for j,b in enumerate(DOC_FACTS) if i<j and a['page'] in s.fin_pages and b['page'] in s.fin_pages and a['metric']==b['metric'] and (a['subject']==b['subject'] or a['scope']==b['scope']) and (i,j) not in s.fin_doc_pairs]
        if not pairs:return -.02
        i,j=s.r.choice(pairs);s.fin_doc_pairs.add((i,j));a,b=DOC_FACTS[i],DOC_FACTS[j];diff=b['value']-a['value'];first=(i,j) not in self.doc_comparisons
        record={'left':a,'right':b,'difference':diff,'same_scope':a['scope']==b['scope'],'same_subject':a['subject']==b['subject'],'interpretation':'Diferença reportada; comparação descritiva, não causal nem reprodução histórica.','author':s.id,'tick':w.tick}
        if first:self.doc_comparisons[i,j]=record;self.count['doc_unique_comparisons']+=1
        self.count['doc_comparisons']+=1;self.note(w,s,'doc_compare',comparison=record);s.fin_last={'kind':'doc_compare','comparison':record};return .05 if first else .012
    def challenge(self,w,s,target=None,proposal=None,question_ref=None):
        ids=sorted(s.fin_known)
        if not ids:return -.02
        i=target if target in s.fin_known else (s.r.choice(ids) if s.r.random()<.4 else s.fin_active);node=self.nodes[i];kind=proposal['kind'] if proposal else s.r.choice(fin.REGIMES);shock=proposal['shock'] if proposal else round(s.r.uniform(.7,2.4),1);cost=proposal['cost'] if proposal else round(s.r.uniform(1,3),1);seed=s.r.randrange(10**8);key=(node['train']['signature'],kind,round(shock),round(cost))
        if key in self.challenges:self.count['challenge_duplicate']+=1;return -.025
        spec={'seed':seed,'kind':kind,'days':self.a.market_days,'shock':shock,'cost':cost,'execution':'mark_high' if kind in ('gap','rally_crash','funding_squeeze') else 'threshold','source':'synthetic'};path=market_tools.resolve(spec,self.market);result=fin.aggregate([fin.simulate(node['policy'],path)]);ref=fin.aggregate([fin.simulate(self.nodes[self.baselines['hold_80_20']]['policy'],path)]);self.count['simulations']+=2;self.count['simulated_days']+=2*len(path);deficit=ref['quality']-result['quality'];counterexample=bool(result['liquidations']>0 or deficit>.10)
        record={'node':i,'spec':spec,'quality':result['quality'],'reference':ref['quality'],'liquidations':result['liquidations'],'deficit':deficit,'counterexample':counterexample,'author':s.id,'tick':w.tick,'generation':s.gen,'metrics':result,'question_ref':question_ref};self.challenges[key]=record;self.count['challenges']+=1;self.count['counterexamples']+=int(counterexample)
        failure_key=(node['train']['signature'],kind,bool(result['liquidations']))
        first_failure=counterexample and failure_key not in self.rewarded_failures
        if counterexample:
            self.findings.append(record);s.fin_cases.append(record)
            if first_failure:
                self.rewarded_failures.add(failure_key);self.count['unique_counterexamples']+=1
                if w.mode!='no_merit':w.reward(s,min(.35,.08+max(0,deficit)*.5),'finance_counterexample',fin.digest([i,spec]))
        # A failed method is evidence; no claim that this is an original flaw in PDF.
        self.note(w,s,'challenge',node=i,spec=spec,counterexample=counterexample,deficit=deficit,liquidations=result['liquidations']);s.fin_last={'kind':'challenge',**record};s.fin_stagnation+=int(counterexample);return .12 if counterexample else -.02
    def snapshot(self,w):
        best=self.nodes[self.best]['train'];c=self.count;point={'tick':w.tick,'fin_proposals':c['proposals'],'fin_positive':c['positive'],'fin_challenges':c['challenges'],'fin_counterexamples':c['counterexamples'],'fin_unique_useful':c['novel_useful'],'fin_diversity':len(self.archive),'fin_page_coverage':len(self.doc_seen),'fin_learning':c['learning_updates'],'fin_dialogs':c['dialogs'],'fin_initial_rate':c['initial_ack']/max(1,c['dialogs']),'fin_root_rate':c['root_correct']/max(1,c['root_total']),'fin_resolved_rate':c['resolved']/max(1,c['dialogs']),'fin_replications':c['replications'],'fin_teaching':c['transfers'],'fin_best_score':best['quality'],'fin_best_return':best['return_mean'],'fin_best_dd':best['drawdown_worst'],'fin_bargains':w.stats['sophia_paid'],'fin_energy_paid':w.stats['sophia_energy_paid']-w.stats['sophia_energy_refunded'],'fin_life_paid':w.stats['sophia_life_paid']-w.stats['sophia_life_refunded'],'fin_questions':c['questions_formed']};self.history.append(point);return point
    def report(self):
        return {'scope':self.scope,'pdf_hash':PDF_HASH,'baselines':self.baselines,'reference':self.reference,'best_development':self.best,'stats':dict(self.count),'pages_covered':sorted(self.doc_seen),'history':self.history,'nodes':self.nodes,'archive':list(self.archive.values()),'findings':self.findings,'document_comparisons':list(self.doc_comparisons.values()),'challenge_count':len(self.challenges),'blind':self.frozen,'cultural_archive_count':sum(map(len,self.cultural.values())),'question_cache_size':len(self.question_cache),'limitations':['Finite DSL, contextual action learning, not unrestricted science.','Novelty on sampled exposure traces; behavior differences are not proof of general intelligence.','Synthetic development/holdout regimes are not historical BTC or Deribit data.','Local challenge reward is bounded but is not a full causal contribution to group utility.','Roots are learned in an engineered typed conceptual grammar; packet ACK is not emergent language.']}

class Lab(BaseLab):

    def transport(self,w,s,b,packet,decode,category,body_json,recipient_check):
        # A real encoded request, ACK and retry. Model packet corruption, not real network latency.
        cost=lambda n:.006+.00012*n
        if s.credits<cost(len(packet))+.5:return None
        self.native_count[category+'_dialogs']+=1
        original=packet;actual=packet
        if s.r.random()<.025:actual=native.corrupt(original)
        first_wire=actual
        try:decoded=decode(actual);first=True
        except (ValueError,TypeError,OverflowError):decoded=None;first=False
        attempts=1;wire_bytes=len(actual);s.credits-=cost(len(actual))
        if decoded is None and s.credits>cost(len(original))+.5:
            attempts+=1;self.native_count[category+'_retries']+=1;wire_bytes+=len(original);s.credits-=cost(len(original));actual=original
            try:decoded=decode(actual)
            except (ValueError,TypeError,OverflowError):decoded=None
        accepted=decoded is not None and recipient_check(decoded)
        # ACK binds the exact payload digest and original act, not factual truth or efficacy.
        ack=native.wire([native.VERSION,native.ACTS['ack' if accepted else 'reject'],hashlib.sha256(original).digest()]);wire_bytes+=len(ack);b.credits-=min(b.credits,cost(len(ack)))
        self.native_count[category+'_first_decoded']+=int(first);self.native_count[category+'_accepted']+=int(accepted);self.native_count[category+'_bytes']+=wire_bytes;self.native_count[category+'_json_bytes']+=len(body_json.encode('utf-8'))*attempts+len(fin.canonical({'ack':accepted,'hash':hashlib.sha256(original).hexdigest()}).encode())+4*(attempts+1)
        w.event('native_packet',sender=s.id,receiver=b.id,category=category,first=first,attempts=attempts,accepted=bool(accepted),original=original.hex(),first_wire=first_wire.hex(),delivered=actual.hex(),ack=ack.hex(),bytes=wire_bytes)
        return decoded if accepted else None

    def read(self,w,s):
        # Actual excerpts from PDF-derived text, matched to the individual's recorded query/lens.
        unread=sorted(set(self.pages)-s.fin_pages)
        if not unread:return -.02
        last=s.fin_last or {};keywords={'liquidations':('margem','liquidação','alavancagem'),'drawdown':('queda','risco','proteção'),'funding':('funding','taxa','custos'),'spot':('btc','caixa','venda'),'return':('retorno','alta','patrimônio')}
        lens=(s.fin_question or {}).get('lens') or s.fin_focus;terms=keywords.get(lens,('estratégia','proteção','risco'))
        scores={p:sum(self.pages[p].lower().count(t) for t in terms) for p in unread};pg=s.r.choice(unread) if s.r.random()<.3 else max(unread,key=lambda j:(scores[j],-j));text=self.pages[pg]
        lines=[x.strip() for x in text.splitlines() if x.strip()];offset=0;chunks=[]
        for start in range(0,len(lines),4):
            chunk=' '.join(lines[start:start+6])[:900];score=sum(chunk.lower().count(t) for t in terms);chunks.append((score,start,chunk))
        _,offset,excerpt=max(chunks,key=lambda z:(z[0],-z[1])) if chunks else (0,0,text[:900]);digest=sha(excerpt.encode())
        s.fin_pages.add(pg);self.doc_seen.add(pg);self.count['page_reads']+=1
        evidence={'page':pg,'excerpt':excerpt,'hash':digest,'offset_line':offset,'query':list(terms)};s.fin_evidence.append(evidence)
        if digest not in self.known_adverts:self.known_adverts[digest]=True;self.doc_excerpts.append(evidence)
        # Reference rules are an engineered interpretation of the document, not spontaneous text comprehension.
        for name in PAGE_METHODS.get(pg,[]):self.remember(s,self.baselines[name],self.nodes[self.baselines[name]]['train'])
        self.note(w,s,'read',page=pg,excerpt_hash=digest,excerpt=excerpt,query=list(terms));s.fin_last={'kind':'read','page':pg,'excerpt':excerpt};return .03

    def rows(self,p,paths=None):
        paths=self.paths if paths is None else paths
        rows=[fin.simulate(p,x) for x in paths];self.count['simulations']+=len(paths);self.count['simulated_days']+=sum(map(len,paths));return rows

    def tool_record(self,w,s,tool,node,result):
        r={'tool':tool,'node':node,'author':s.id,'generation':s.gen,'tick':w.tick,'result':result};self.math_records.append(r);self.count['tool_'+tool]+=1;self.count['native_math_calls']+=1;s.fin_math=r;s.fin_last={'kind':tool,'node':node,'result':result};self.note(w,s,'math',tool=tool,node=node,result=result);return r

    def risk(self,w,s):
        i=s.fin_active;node=self.nodes[i];rows=self.rows(node['policy']);result=native.statistics_report(rows);x=self.paths[0][0];result['example_put_greeks']=native.greeks(x.open,x.open*.9,90,x.iv);self.tool_record(w,s,'risk',i,result)
        s.fin_focus='liquidations' if result['liquidations'] else 'drawdown' if result['worst_dd']>.25 else 'return';return .025

    def optimize(self,w,s):
        i=s.fin_active;p=self.nodes[i]['policy'];lev=s.r.choice((1.5,2.,3.));reserve=s.r.choice((.1,.2,.35));r=native.hedge_lp(self.paths,lev,reserve,self.a.min_retained);self.tool_record(w,s,'linear_opt',i,r)
        # Apply the mathematical proposal to executable policy; full replay, not proxy reward.
        policy=copy.deepcopy(p);policy.update(short=round(r['short'],5),sale=round(r['sale'],5),leverage=lev,reserve=reserve,trade=1)
        return self.add(w,s,policy,[i],'native_lp','Minimização de perda terminal linear nas trajetórias de desenvolvimento; validar custos, trajetória e margem.')[0]

    def sensitivity(self,w,s):
        i=s.fin_active;node=self.nodes[i];p=node['policy'];field=s.r.choice(('short','sale','put','leverage','reserve','defense','trade'));q=copy.deepcopy(p)
        if field in ('short','sale','put'):q[field]=0.;tool='ablation'
        else:
            lo,hi=fin.BOUNDS[field];q[field]=round(s.r.uniform(lo,hi),3);tool='sensitivity'
        m=self.measure(q);diff=m['quality']-node['train']['quality'];result={'field':field,'replacement':q[field],'paired_delta':diff,'reference_quality':node['train']['quality'],'alternative_quality':m['quality'],'drawdown_change':m['drawdown_worst']-node['train']['drawdown_worst'],'liquidations_change':m['liquidations']-node['train']['liquidations'],'retention_min':m['spot_min']};self.tool_record(w,s,tool,i,result)
        # Reuse measured result through cache; new artifact retains ancestry.
        gain,j=self.add(w,s,q,[i],'native_'+tool,f'Contrafactual pareado: trocar {field}; efeito Q={diff:.6f}, DD={result["drawdown_change"]:.6f}.')
        return gain

    def reformulate(self,w,s):
        i=s.fin_active;node=self.nodes[i];p=node['policy'];m=node['train'];r=s.r
        if s.fin_cases and s.fin_cases[-1]['node'] in s.fin_known:i=s.fin_cases[-1]['node'];node=self.nodes[i];p=node['policy'];m=node['train']
        # Target a measured failure; derive threshold from observed development covariates.
        feature,field=('vol','short') if m['liquidations'] else ('funding','short') if m['funding_mean']<0 else ('momentum20','sale') if m['spot_min']<self.a.min_retained else r.choice((('trend','short'),('vol','put'),('basis','short'),('momentum20','sale'),('funding','reserve')))
        observed=sorted(x.f[feature] for path in self.paths for x in path);threshold=round(observed[min(len(observed)-1,int(r.choice((.25,.5,.75))*len(observed)))],6);old=p[field];lo,hi=fin.BOUNDS[field];replacement=r.choice((lo,hi,round((lo+hi)/2,4)))
        test=['gt' if feature!='funding' else 'lt',feature,threshold];q=copy.deepcopy(p);q[field]=['if',test,replacement,copy.deepcopy(old)]
        try:q=fin.normalize(q)
        except ValueError:return -.01
        result={'feature':feature,'threshold':threshold,'field':field,'new_value':replacement,'reason':'observed risk or behavior; empirical threshold; no future data'};self.tool_record(w,s,'reformulate',i,result)
        gain,j=self.add(w,s,q,[i],'causal_reformulation',f'Hipótese: mudar {field} condicionalmente a {feature} e reavaliar; limiar derivado apenas do desenvolvimento.')
        return gain

    def replicate(self,w,s):
        intent,i,teacher=s.fin_inbox.popleft()
        if i not in s.fin_known:return -.02
        m=fin.aggregate(self.rows(self.nodes[i]['policy']));match=m==self.nodes[i]['train'];self.remember(s,i,m);self.count['replications']+=1;self.count['replication_match']+=int(match);self.note(w,s,'replicate',node=i,teacher=teacher,match=match,intent=intent);s.fin_last={'kind':'replicate','node':i,'match':match,'teacher':teacher};node=self.nodes[i]
        # Independent reproduction on development is not out-of-sample proof. Pay once per artifact and distinct peer.
        if match and node['author']!=s.id and i.startswith('S') and self.feasible(m) and m['quality']>self.nodes[self.reference]['train']['quality']+.002:
            first=i not in self.peer_validated;self.peer_validated.add(i);self.count['peer_verified_new']+=int(first)
            if first and w.mode!='no_merit':
                author=w.ants.get(node['author']);
                if author:w.reward(author,min(1.2,4*max(0,node['delta'])),'finance_peer_verified',i,category_for(node.get('originator',{}).get('origin',node['origin'])))
                w.reward(s,.12,'finance_independent_replication',i)
            key=(teacher,i,s.id)
            if key not in self.verified_teach and key in w.synergy.teach_proven and teacher in w.ants and teacher!=s.id:
                self.verified_teach.add(key)
                # Explicit teacher is paid only by the R3.1 validated mentor path; no automatic author=teacher award.
        if intent=='challenge':return self.challenge(w,s,i)
        return .08 if match else -.10

    def formulate(self,w,s):
        available_pages=s.fin_pages|getattr(s,'inherited_pages',set())
        if w.a.congenital:available_pages=set(self.pages)
        if s.fin_question or not available_pages or w.mode=='no_prometheus' or not w.api_can_request() or not w.api_key:return -.015
        i=s.fin_active;node=self.nodes[i];m=node['train'];lens=s.fin_focus;ev=list(s.fin_evidence)[-2:];terms={'liquidations':('liquida','margem'),'drawdown':('queda','drawdown'),'funding':('funding','taxa'),'spot':('btc','caixa'),'return':('retorno','patrimônio')}.get(lens,('risco',));pg=ev[-1]['page'] if ev else max(available_pages,key=lambda j:(sum(self.pages[j].lower().count(t) for t in terms),-j));recent=s.fin_math or {};case=s.fin_cases[-1] if s.fin_cases else None
        diag={k:m[k] for k in ('quality','return_mean','drawdown_worst','liquidations','costs_mean','funding_mean','spot_min')};q={'question':f'Investigue {lens} a partir das evidências e teste uma reformulação ou uma hipótese falsificável; diferencie teoria, execução e limitações.','node':i,'lens':lens,'page':pg,'diagnostics':diag,'policy':node['policy'],'evidence':ev,'math':recent,'counterexample':case}
        q['key']=fin.digest([node['train']['signature'],lens,pg,self.market.digest if self.market else 'synthetic',fin.digest(recent.get('result',{}))[:12]])[:24];q['formed_tick']=w.tick;q['expected_value']=round(.5+2*s.gene[0]+.6*min(4,s.fin_stagnation)+bool(m['liquidations'])+min(2.,m['drawdown_worst']),4);s.fin_question=q;self.count['questions_formed']+=1;self.note(w,s,'question_formed',node=i,lens=lens,page=pg,key=q['key']);return .01

    def snapshot(self,w):
        p=super().snapshot(w);p.update(fin_math_calls=self.count['native_math_calls'],fin_peer_verified=len(self.peer_validated),fin_native_bytes=self.native_count['finance_bytes'],fin_native_json_bytes=self.native_count['finance_json_bytes'],fin_native_first=self.native_count['finance_first_decoded'],fin_native_attempted=self.native_count['finance_dialogs'],fin_native_delivered=self.native_count['finance_accepted'],fin_research_share=self.count['deliberations']/max(1,self.count['deliberations']+w.stats['unproductive_turns']),fin_active_invented=sum(s.fin_active.startswith('S') for s in w.ants.values()),fin_mean_known=sum(len(s.fin_known) for s in w.ants.values())/max(1,len(w.ants)));return p

    def report(self):
        r=super().report();r.update(native_protocol={'version':native.VERSION,'concepts':native.CONCEPTS,'acts':native.ACTS,'counts':dict(self.native_count)},native_capabilities=native.CAPABILITIES,math_records=self.math_records,document_excerpts=self.doc_excerpts,peer_verified=sorted(self.peer_validated),dataset_sha256=self.market.digest if self.market else None,dev_specs=self.dev_specs,min_retained=self.a.min_retained,require_no_liquidations=self.a.no_liquidations)
        r['limitations']=['Finite typed DSL and local heuristic/contextual learning; no unrestricted source-code generation or proof of AGI.','Native shared ontology, not emergent language; decoding, artifact verification, replication and usefulness distinct.','Historical CSV paths, if supplied, use normalized price levels, daily execution and funding proxies; synthetic options and sentiment, no Deribit quotes. Synthetic paths separately reported.','No full causal attribution, no original backtest package, no live orders or chain transactions.','LP and Greeks are simplified mathematical models, not a guarantee of feasible hedge or real market outcomes.','Development scenarios can be overfit. Independent replication on same data verifies execution, not generalization.'];return r

    def freeze(self,w):
        if self.frozen is not None:return
        ranked=sorted(set(self.archive.values())|{self.best},key=lambda k:(self.rank(k),k),reverse=True);chosen=list(dict.fromkeys([*self.baselines.values(),self.best,*ranked[:self.a.finalists]]));commit=fin.digest([(k,self.nodes[k]['policy']) for k in chosen]);w.event('fin_freeze',finalists=chosen,commit=commit,blind_commit=self.test_commit)
        paths=[market_tools.resolve(x,self.market) for x in self.test_specs];rows={};groups={}
        for k in chosen:
            rs=[fin.simulate(self.nodes[k]['policy'],x) for x in paths];rows[k]=fin.aggregate(rs);groups[k]={source:fin.aggregate([r for r,spec in zip(rs,self.test_specs) if spec['source']==source]) for source in sorted({x['source'] for x in self.test_specs})}
        ref=rows[self.reference];best=rows[self.best];self.frozen={'commitment':commit,'scenario_commitment':self.test_commit,'revealed_specs':self.test_specs,'finalists':chosen,'rows':rows,'by_source':groups,'dev_selected':self.best,'reference':self.reference,'delta_quality':best['quality']-ref['quality'],'pareto_vs_reference':fin.dominates(best,ref),'admissible_holdout':self.feasible(best),'note':'Frozen before evaluation; historical holdout is a chronological reserve, not unknown history. No learning feedback; sources separated.'};self.count['holdout_simulations']+=len(paths)*len(chosen);w.event('fin_blind',commit=commit,delta=self.frozen['delta_quality'],n=len(paths))

def parse_answer(raw,base_policy=None):
    """Recover JSON objects even when fenced or surrounded by prose; semantic validation separate."""
    if not isinstance(raw,str):return None
    dec=json.JSONDecoder();raw=raw[:30000]
    for j,ch in enumerate(raw):
        if ch!='{':continue
        try:o,_=dec.raw_decode(raw[j:])
        except ValueError:continue
        if not isinstance(o,dict) or not ({'policy','patch','challenge'} & set(o)):continue
        p=None;challenge=None
        if 'patch' in o and base_policy is not None and isinstance(o['patch'],dict) and o['patch']:
            try:p=fin.normalize({**base_policy,**o['patch']})
            except (ValueError,TypeError,OverflowError):pass
        elif 'policy' in o:
            try:p=fin.normalize(o['policy'])
            except (ValueError,TypeError,OverflowError):pass
        if isinstance(o.get('challenge'),dict):
            c=o['challenge']
            try:
                if c['kind'] in fin.REGIMES and type(c['shock']) in (int,float) and type(c['cost']) in (int,float) and .3<=c['shock']<=3 and .5<=c['cost']<=5:challenge={'kind':c['kind'],'shock':round(c['shock'],2),'cost':round(c['cost'],2)}
            except (KeyError,TypeError):pass
        if p is None and challenge is None:continue
        text=str(o.get('hypothesis',o.get('principle','')))[:900]
        claims=[]
        if isinstance(o.get('claims'),list):
            for c in o['claims'][:6]:
                if isinstance(c,dict) and c.get('metric') in ('liquidations','drawdown_worst','spot_min','coverage_mean','put_mean','funding_mean','return_mean') and c.get('op') in ('le','ge','eq') and type(c.get('value')) in (int,float) and math.isfinite(c['value']):claims.append({'metric':c['metric'],'op':c['op'],'value':float(c['value'])})
        return {'policy':p,'challenge':challenge,'hypothesis':text,'claims':claims}
    return None

Lab=build_lab(Lab,DOC_CHECKS,DOC_FACTS)
