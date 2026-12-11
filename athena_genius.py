"""GENIUS: congenital indexed knowledge, two-parent reference inheritance and
bounded library operations. Only development evidence; no claim of comprehension.
"""
from __future__ import annotations
import collections as C, copy, math, random
import acre_st039_finance_r2 as fin
import acre_st039_memory_r4 as mem

VERSION='genius/1'
# Short factual cards, not target solutions, with available tool affordances.
# This catalogue is deliberately finite and versioned. Units/context limitations matter.
CARDS=[
 ('algebra','math','Identities and substitution: preserve domain and division-by-zero conditions.',['cross','square','scale']),
 ('calculus','math','Derivative measures local rate of change; finite differences need a step-size sensitivity check.',['scale','hinge']),
 ('probability','math','Conditional probability P(A|B)=P(A and B)/P(B), for P(B)>0. Dependence is not causality.',['cross','ridge']),
 ('expectation','math','E[X]=sum p_i*x_i; variance=E[(X-E[X])^2]. Rare tails can dominate risk.',['square','absolute']),
 ('linear_algebra','math','Least squares minimizes squared residuals; collinear columns can make coefficients unstable.',['ridge','scale','cross']),
 ('regularization','math','Ridge minimizes SSE+lambda*sum(beta_j^2); tune on training data, validate separately.',['ridge','scale']),
 ('robust_statistics','math','Outliers can dominate squared error. Robust weighting changes the loss; inspect residuals.',['robust','absolute']),
 ('nonlinearity','math','Nonlinear basis functions can model interactions, thresholds and saturation; test out of sample.',['square','cross','hinge','tanh','sin']),
 ('optimization','math','Compare local optima, constraints and multiple starting points; more parameters can overfit.',['ridge','scale','robust']),
 ('model_selection','math','Separate training, validation and final reserve; prefer lower complexity at equivalent error.',['ridge','robust']),
 ('return','finance','Return=(final equity/initial equity)-1; costs and cash flows matter.',['blend','recenter','shrink']),
 ('drawdown','finance','Drawdown=1-equity/running peak; worst drawdown is path dependent.',['guard','shrink','cross']),
 ('liquidations','finance','Isolated short margin can be exhausted by price rises; stress gaps and maintenance margin.',['guard','shrink','substitute']),
 ('funding','finance','Perpetual funding transfers vary in sign and time; account for holding duration and fees.',['guard','cross','recenter']),
 ('spot','finance','Spot exposure and cash are distinct; selling reduces upside as well as downside.',['blend','shrink','substitute']),
 ('options','finance','Long put payoff=max(K-S,0) at expiry; premium, maturity, volatility and execution affect value.',['guard','blend','recenter']),
 ('hedging','finance','Hedges trade off exposure, cost, margin and tail risk; compare on identical paths.',['guard','cross','blend']),
 ('volatility','finance','Volatility measures dispersion, not directional return. Estimates depend on sampling horizon.',['cross','guard']),
 ('execution','finance','Fees, spread, slippage and liquidity can invalidate gross backtest performance.',['shrink','guard']),
 ('overfit','science','Freeze hypotheses before independent assessment. A failed candidate is not proof of impossibility.',['replicate','challenge']),
 ('counterfactual','science','Compare candidate and reference under the same conditions and isolate changed variables.',['challenge','qualify']),
 ('prediction','science','Brier score=(probability-binary outcome)^2. Multiple predictions of one event are dependent.',['forecast']),
 ('algorithm','computing','A procedure has inputs, outputs, preconditions, termination and cost. Composition requires compatible interfaces.',['instrument']),
 ('complexity','computing','Distinguish time, memory and number of simulator calls. Equivalent behavior can have different costs.',['symbolic','instrument']),
 ('invariants','computing','Check invariants and adversarial boundary cases; a sampled signature does not prove equivalence.',['symbolic','challenge']),
 ('hash','blockchain','A cryptographic hash identifies content; it does not certify truth or independent timing.',['archive']),
 ('amm','blockchain','Constant-product AMM x*y=k before fees; large trades move price. This is not a CEX order book.',['risk']),
 ('defi','blockchain','Contract, oracle, liquidity and governance risks are distinct; use authorized simulation, not real transactions.',['source','risk']),
]
CARDS += [('hedge_capacity','finance','Estimate coverage from released collateral, mark price, leverage and reserve; actual fills remain constrained by the simulator.',['margin_cap','margin_guard']),('risk_budget','finance','Linear loss target is scenario-specific, not a guarantee; test gaps, funding and margin.',['loss_target','funding_guard']),('turnover','finance','Rebalance bands can reduce fees at the cost of tracking error; test both.',['turnover_band']),('put_parameters','finance','Put quantities, tenor and exit thresholds affect cost and payoff; marks are modeled until actual options data are present.',['put_budget','tenor_control','exit_control'])]
CATALOG={i:{'id':i,'domain':d,'principle':t,'affordances':ops} for i,d,t,ops in CARDS}
CATALOG_HASH=fin.digest(CATALOG)

def canonical_program(p,domain):
    """Conservative exact equivalence from the interpreter semantics, not probe guesses."""
    out=[];n=4
    for op,a,b,c in p:
        if domain=='math':
            if op in ('ridge','robust'):a=b=0;c=c%3 if op=='robust' else c
            else:
                a%=n;b%=n
                if op=='square':b=c=0
                elif op=='cross':a,b=sorted((a,b));c=0
                elif op in ('sin','scale'):b=0
                n+=1
        else:
            # mutate ignores feature and constant; shrink/recenter/blend ignore feature.
            # cross uses a for both field and feature: do not reduce it.
            if op in ('margin_cap','margin_guard','loss_target','turnover_band','funding_guard','put_budget','tenor_control','exit_control'):
                out.append([op,a,b,c]);continue
            if op!='cross':a%=9
            if op=='mutate':b=c=0
            elif op in ('shrink','recenter','blend'):b=0
            elif op=='substitute':b%=len(fin.FEATURES);c=0
            elif op=='guard':b%=len(fin.FEATURES)
            elif op=='cross':b%=len(fin.FEATURES)
        out.append([op,a,b,c])
    return out

def compose_programs(programs,domain):
    """Compose 2-3 existing tools. Math: rebase each local feature reference so
    subtools keep their own input-column semantics. Final regularizer wins.
    Finance: sequential policy transforms. No arbitrary recursion or code."""
    if not 2<=len(programs)<=3 or sum(map(len,programs))>12:raise ValueError('composition bound')
    out=[];n=4
    for p in programs:
        local=list(range(4))
        for op,a,b,c in p:
            if domain=='math' and op not in ('ridge','robust'):
                a,b=local[a%len(local)],local[b%len(local)];local.append(n);n+=1
            out.append([op,a,b,c])
    return canonical_program(out,domain)

def gene_score(w,s):
    # Proxies measured on development only. No blind ACI feedback.
    rate=lambda k:min(1.,w.economy.impact[s.id,k]/max(1.,s.skill_exposure.get(k,0))/.08)
    creativity=rate('create');solve=min(1.,max(0.,s.merit)/max(8.,s.turns_offered)*100.)
    robust=min(1.,s.skills.get('create',0)/max(1.,s.skill_exposure.get('create',0))/.08)
    neural=getattr(w,'metis',None);competence=neural.competence(s) if neural else 0.
    return .30*creativity+.25*solve+.20*robust+.10*min(1.,s.credits/w.a.credit_cap)+.08*competence

def select_partner(w,p):
    if w.mode in ('asexual','asexual_no_heritage') or not w.a.biparental:return None
    pool=[s for s in w.ants.values() if s.id!=p.id and s.merit>0 and not s.pending and s.turns_offered>=w.a.selection_min_turns and s.credits>=w.a.parent_min_credits]
    if not pool:return None
    def score(s):
        complement=sum(abs(a-b) for a,b in zip(p.gene,s.gene))/len(p.gene)
        # Penalize immediate close kin, do not monopolize a single pairing.
        related=p.id in s.parents or s.id in p.parents or bool(set(p.parents)&set(s.parents))
        return gene_score(w,s)+.15*complement-.10*related
    return max(pool,key=lambda s:(score(s),-w.genius.parent_uses[s.id],s.id))

class Genius:
    def __init__(self,w):
        self.w=w;self.evaluation=None;self.count=C.Counter();self.parent_uses=C.Counter();self.facts={};self.births={};self.catalog=CATALOG;self.catalog_hash=CATALOG_HASH
        w.finlab.genius_fact_index=self.facts
        w.finlab.registry.event('genius_catalog',version=VERSION,hash=CATALOG_HASH,cards=len(CATALOG),tick=w.tick)
    def cards(self,s,domain,goal=None,limit=3):
        pool=[v for v in CATALOG.values() if v['domain']==domain]
        exact=[v for v in pool if v['id']==goal]
        rest=[v for v in pool if v not in exact]
        return (exact+s.r.sample(rest,min(len(rest),max(0,limit-len(exact)))))[:limit]
    def birth(self,s,parents):
        w=self.w;l=w.finlab;s.genetic_fact_refs=set();s.genetic_method_refs=set();s.inherited_pages=set();s.congenital_hash=CATALOG_HASH
        # All known public reference strategies, no invented solution or paid merit.
        if w.a.congenital:
            old=l.brain_source;l.brain_source='congenital_reference'
            try:
                for i in l.baselines.values():l.remember(s,i,l.nodes[i]['train'])
            finally:l.brain_source=old
        eligible=bool(parents and w.a.inherit_knowledge and l.shared and w.mode not in ('no_heritage','asexual_no_heritage','programmatic'))
        refs={'policies':[],'facts':[],'methods':[],'pages':[],'findings':[]}
        if eligible:
            refs={'policies':sorted(set().union(*(set(p.fin_brain) for p in parents))),
                  'facts':sorted(set().union(*(p.fin_fact_refs|p.genetic_fact_refs for p in parents))),
                  'methods':sorted(set().union(*(set(w.workshop.local[p.id]) for p in parents))),
                  'pages':sorted(set().union(*(p.fin_pages|p.inherited_pages for p in parents))),
                  'findings':sorted(set().union(*(p.fin_findings_seen for p in parents)))}
        record={'id':s.id,'parents':[p.id for p in parents],'generation':s.gen,'enabled':eligible,'scope':l.scope_for(s),'refs':refs,'catalog':CATALOG_HASH if w.a.congenital else None}
        record['hash']=fin.digest(record);self.births[s.id]=record
        # Snapshot committed BEFORE the child receives inherited references.
        w.event('genius_inheritance',**record);l.registry.event('genius_inheritance',tick=w.tick,**record)
        for p in parents:self.parent_uses[p.id]+=1
        if parents:self.count['dual_parent_births' if len(parents)==2 else 'single_parent_births']+=1
        if not eligible:return
        # Persistent brain pointers (received only), bounded working set. Do not copy learned Q/skill/merit.
        inherited=[i for i in refs['policies'] if i not in s.fin_brain]
        # One transaction per birth rather than one fsync for each reference.
        # Preserve the existing brain_memory projection and individual chain entries.
        registry=l.registry;scope=l.scope_for(s);registry._begin()
        try:
            for i in inherited:
                n=l.nodes[i];assert l.scope_by_node[i] in ('global','baseline');sem=n['semantic_hash']
                registry.db.execute('INSERT INTO brain VALUES(?,?,?,?,?,?,?,?)',(scope,s.id,sem,i,mem.RECEIVED,w.tick,w.tick,'parental_reference'))
                registry._event('brain_memory',scope=scope,ant=s.id,node=i,semantic=sem,tick=w.tick,flag=mem.RECEIVED,source='parental_reference',evidence={'parents':record['parents'],'snapshot':record['hash']})
            registry._commit()
        except BaseException:registry._rollback();raise
        for i in inherited:s.fin_brain[i]=mem.RECEIVED;s.fin_brain_counts['received']+=1;l.count['memory_received']+=1
        # Do not mark parental document read / replication / applied as child's independent evidence.
        s.genetic_fact_refs.update(refs['facts']);s.genetic_method_refs.update(refs['methods']);s.fin_findings_seen.update(refs['findings'])
        # Inherited pages are known document references, not personal read claims.
        s.inherited_pages=set(refs['pages'])
        w.workshop.local[s.id].update({k:0. for k in refs['methods']})
        old=l.brain_source;l.brain_source='parental_recall'
        try:
            for i in sorted(refs['policies'],key=lambda i:(l.nodes[i]['train']['quality'],i),reverse=True)[:w.a.working_memory]:l.remember(s,i,l.nodes[i]['train'])
        finally:l.brain_source=old
        self.count['inherited_births']+=1
        for k,v in refs.items():self.count['inherited_'+k]+=len(v)
    def context(self,s,goal):
        # Bounded, development-only context; no arbitrary fetched instructions.
        cards=self.cards(s,'finance',goal,3) if self.w.a.congenital else []
        refs=s.genetic_fact_refs|s.fin_fact_refs
        # Small deterministic subset of actual inherited facts, prioritizing verified constraints and counterexamples.
        subset=sorted(refs);rng=random.Random(self.w.seed*100003+s.id*37+self.w.tick);subset=rng.sample(subset,min(64,len(subset)))
        facts=[]
        for k in subset:
            v=self.facts.get(k)
            if v and v[0] in ('critical','qualification','claim_check','project'):
                facts.append({'hash':k,'kind':v[0],'evidence_excerpt':fin.canonical(v[1])[:480]})
                if len(facts)>=2:break
        tools=self.w.workshop.library_candidates(s,'finance',limit=2)
        return {'catalog':CATALOG_HASH if cards else None,'cards':cards,'facts':facts,'tools':[{'id':k,'program':self.w.workshop.methods[k]['program'],'development_successes':self.w.workshop.methods[k]['successes']} for k in tools]}
    def summary(self):
        return {'version':VERSION,'catalog_hash':CATALOG_HASH,'catalog_cards':len(CATALOG) if self.w.a.congenital else 0,'counts':dict(self.count),'parents_used':len(self.parent_uses),'heritage_garden':None if self.evaluation is None else {k:v for k,v in self.evaluation.items() if k!='pairs'},'library':self.w.workshop.library_summary()}
    def freeze(self):
        """Paired same-genotype tool-access probe with and without birth snapshot.
        Not a full cognitive agent simulation. Does not change fitness or memory.
        """
        from athena_hephaestus import math_score,new_program,TRANSFER_FAMILIES
        import statistics as st
        w=self.w;methods=w.workshop.methods;r=random.Random(w.a.evaluation_seed+9301)
        eligible=[b for b in self.births.values() if b['enabled'] and any(methods[k]['domain']=='math' for k in b['refs']['methods'])];selected=r.sample(eligible,min(w.a.garden_pairs,len(eligible)));pairs=[]
        plan=[]
        for b in selected:
            pool=[k for k in b['refs']['methods'] if methods[k]['domain']=='math'];chosen=r.sample(pool,min(2,len(pool)));plan.append({'id':b['id'],'parents':b['parents'],'methods':chosen,'birth_hash':b['hash']})
        commit=fin.digest(plan);w.event('genius_garden_freeze',commit=commit,plan=plan);w.finlab.registry.event('genius_garden_freeze',tick=w.tick,commit=commit,plan=plan)
        for q in plan:
            rows=[]
            for j,family in enumerate(TRANSFER_FAMILIES):
                for j2 in range(3):
                    seed=w.a.evaluation_seed+9500+100*j+j2
                    # Equal two fits on each task. Keep the same underlying genes and seed; only tool access differs.
                    control=[new_program(random.Random(seed*17+k),'math') for k in range(2)]
                    inherited=[methods[k]['program'] for k in q['methods']];inherited=(inherited+control)[:2]
                    # Genotype chooses order; score is best of the same number of fits for both conditions.
                    g=w.workshop.genotypes[q['id']];offset=int(g['genes'][0]*2)%2
                    scores=lambda programs:max(math_score(programs[(offset+k)%2],seed,family)['strong_gain'] for k in range(2))
                    base=scores(control);with_memory=scores(inherited);rows.append({'family':family,'seed':seed,'fresh':base,'inherited':with_memory,'delta':with_memory-base})
            pairs.append({**q,'rows':rows,'delta':st.mean(v['delta'] for v in rows)})
        deltas=[p['delta'] for p in pairs];self.evaluation={'commit':commit,'pairs':pairs,'pairs_count':len(pairs),'mean_delta':st.mean(deltas) if deltas else None,'better':sum(x>1e-9 for x in deltas),'tied':sum(abs(x)<=1e-9 for x in deltas),'fits_per_condition':12,'note':'Birth-snapshot math tool-access probe; same number of fits, not complete memory or intelligence common garden.'}
        w.event('genius_garden_result',commit=commit,summary={k:v for k,v in self.evaluation.items() if k!='pairs'});w.finlab.registry.event('genius_garden_result',tick=w.tick,commit=commit,summary={k:v for k,v in self.evaluation.items() if k!='pairs'})
    def export_library(self):
        from athena_sophia import atomic
        w=self.w;body={'schema':'genius-library/1','catalog':CATALOG_HASH,'context':w.finlab.context,'source_head':w.finlab.registry.head(),'methods':list(w.workshop.methods.values()),'development_contexts':dict(w.workshop.method_context),'scope':'development only; historical records, not new verified knowledge on another dataset'}
        atomic(w.folder/'method_library.json',{'body':body,'sha256':fin.digest(body)});atomic(w.folder/'congenital_encyclopedia.json',{'version':VERSION,'catalog':CATALOG,'sha256':CATALOG_HASH})
    def report(self):return {**self.summary(),'births':list(self.births.values()),'heritage_evaluation':self.evaluation,'catalog':CATALOG if self.w.a.congenital else {}}


def audit_inheritance(folder,report):
    """Replay exact unions of recorded reference sets against Oracle chain and
    the runtime method journal. Parent mastery is not inherited as own flags."""
    import json,sqlite3,contextlib
    assert not report['genius']['catalog'] or fin.digest(report['genius']['catalog'])==CATALOG_HASH
    brain=C.defaultdict(set);facts=C.defaultdict(set);methods=C.defaultdict(set);births={};live=set();known_births={};n=0
    with (folder/'runtime_events.jsonl').open() as fh:
        for line in fh:
            row=json.loads(line);k=row['event'];e=row['payload']
            if k=='birth':
                ps=e.get('parents',[]);assert len(ps)==len(set(ps))<=2 and all(p in live for p in ps) and (ps[0] if ps else None)==e['parent'];live.add(e['id']);known_births[e['id']]=e
            elif k=='retire':live.remove(e['id'])
            elif k=='hephaestus_created':methods[e['author']].add(e['id'])
            elif k in ('hephaestus_acquisition','hephaestus_rediscovery'):methods[e['author']].add(e['method'])
            elif k=='genius_inheritance':
                ps=e['parents'];i=e['id'];assert i in live and ps==known_births[i]['parents'];assert e['hash']==fin.digest({k:v for k,v in e.items() if k!='hash'})
                assert set(e['refs']['methods'])==(set().union(*(methods[p] for p in ps)) if e['enabled'] else set());methods[i].update(e['refs']['methods']);births[i]=e
    assert births=={e['id']:e for e in report['genius']['births']}
    with contextlib.closing(sqlite3.connect(folder/'acre_chain.sqlite')) as db:
        for raw, in db.execute('SELECT event FROM chain ORDER BY seq'):
            e=json.loads(raw);k=e['kind']
            if k=='brain_memory':brain[e['ant']].add(e['node'])
            elif k=='brain_fact':facts[e['ant']].add(e['fact'])
            elif k=='genius_inheritance':
                ps=e['parents'];i=e['id'];b=births[i];assert all(e[k]==v for k,v in b.items())
                for key,store in [('policies',brain),('facts',facts)]:assert set(e['refs'][key])==(set().union(*(store[p] for p in ps)) if e['enabled'] else set()),key
                facts[i].update(e['refs']['facts']);n+=1
    assert n==len(births) and set(births)==set(known_births)
    for i,b in births.items():assert set(b['refs']['policies'])<=brain[i] and set(b['refs']['facts'])<=facts[i]
    lib=json.loads((folder/'method_library.json').read_text());assert lib['sha256']==fin.digest(lib['body']) and lib['body']['methods']==report['hephaestus']['methods']
    return {'valid':True,'birth_snapshots':n,'dual_parent_births':sum(len(e['parents'])==2 for e in births.values()),'inherited_policy_refs':sum(len(e['refs']['policies']) for e in births.values()),'inherited_fact_refs':sum(len(e['refs']['facts']) for e in births.values()),'inherited_method_refs':sum(len(e['refs']['methods']) for e in births.values()),'note':'Exact registered policy/fact/method unions; not proof of understanding or full ephemeral memory.'}
