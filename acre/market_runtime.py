"""Voluntary market tools under existing symbolic/risk actions; no neural vocab change.
Development evidence only. Live/paper observations outside dev cutoff never enter prompts.
"""
import collections,datetime as dt,hashlib,json,math,statistics
from pathlib import Path
import acre_st039_finance_r2 as fin
import market_causal as causal
from atlas_market import Store,digest,verify_seal
from sophia_market import option_probe

VERSION='sophia-market/1'
def file_sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def cutoff_ms(s):return int((dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc)+dt.timedelta(days=1)).timestamp()*1000)-1

class MarketRuntime:
    def __init__(self,w):
        self.w=w;self.lab=w.finlab;self.count=collections.Counter();self.records=[];self.seen=set();self.by_node={};self.root=w.folder/'market_evidence';self.root.mkdir(exist_ok=True);self.cutoff=cutoff_ms(w.a.dev_until);self.store=None;self.identity=None;self.coverage=[]
        data=getattr(w.a,'market_data',None)
        if data is not None:
            if getattr(w.a,'synthetic',False):raise ValueError('market dataset cannot enter synthetic-only MOCK')
            data=Path(data).resolve();manifest=verify_seal(data,self.cutoff);self.store=Store(data,readonly=True);self.identity=manifest['database_sha256'];self.coverage=self.store.coverage();self.data_path=data
        self.summary_write()
    def pairs(self,s):
        lab=self.lab;p=s.fin_project or {};anchor=p.get('anchor',s.fin_active);known=set(s.fin_known)
        # Include actual candidate chosen by project and previously generated candidates, not reserved finalists.
        candidates=[p.get('solution'),*reversed(p.get('hypotheses',[])),s.fin_active];out=[]
        for i in dict.fromkeys(candidates):
            if i not in known or i not in lab.nodes:continue
            for j in dict.fromkeys([anchor,*lab.nodes[i].get('parents',[])]):
                if j==i or j not in known or j not in lab.nodes:continue
                x,y=lab.nodes[i]['policy'],lab.nodes[j]['policy'];key=(lab.scope_for(s),fin.digest(x),fin.digest(y))
                if x!=y and key not in self.seen:out.append((i,j,key))
        return out[:12]
    def can_audit(self,s,remaining):return self.count['causal']<96 and remaining>=8 and bool(self.pairs(s))
    def publish(self,s,node,tool,r):
        lab=self.lab;h=fin.digest(r);path=self.root/(h+'.json');path.write_text(fin.canonical(r));row={'node':node,'author':s.id,'tick':self.w.tick,'scope':lab.scope_for(s),'tool':tool,'sha256':h};self.records.append(row);self.by_node.setdefault((row['scope'],node),[]).append((row,r));self.count[tool]+=1
        if tool=='causal':
            compact={'split':'development','anchor':r['anchor_node'],'paths':r['paths'],'runs':r['runs'],'changed':r['changed'],'field_effects':{k:{'no_effect_on_observed_trajectory':v.get('remove_from_candidate',{}).get('same_economic_trajectory'),'delta_when_removed':v.get('remove_from_candidate',{}).get('delta_mean'),'delta_when_added_to_anchor':v.get('add_to_anchor',{}).get('delta_mean')} for k,v in r['tests'].items()},'unvisited_branches':{k:[b for b,v in vs.items() if 0 in v] for k,vs in r['branches_false_true'].items() if any(0 in v for v in vs.values())},'unmeasured':r['unmeasured'],'limitations':r['limitations']}
        else:compact=r
        self.lab.tool_record(self.w,s,'market_'+tool,node,{'evidence_sha256':h,**compact});lab._fact(s,'market_'+tool,{'node':node,'evidence_sha256':h,**compact});lab.registry.event('market_evidence',**row);self.w.event('market_evidence',**{k:v for k,v in row.items() if k!='tick'});self.summary_write()
    def causal(self,s):
        lab=self.lab;remaining=lab._remaining()
        if not self.can_audit(s,remaining):return None
        i,j,key=s.r.choice(self.pairs(s));self.seen.add(key);count=min(2,len(lab.paths));indices=s.r.sample(range(len(lab.paths)),count)
        # Never call _rows: rounded behavior or symbolic equality may conflate changed execution.
        def charge(path):
            if lab._remaining()<1:raise RuntimeError('causal simulation budget exceeded')
            lab.count['simulations']+=1;lab.count['simulated_days']+=len(path);lab.count['market_causal_simulations']+=1
        x,y=lab.nodes[i]['policy'],lab.nodes[j]['policy'];fields=[k for k in fin.FIELDS if x[k]!=y[k]];s.r.shuffle(fields)
        r=causal.audit(x,y,[lab.paths[k] for k in indices],max_runs=min(20,remaining),fields=fields,charge=charge);r.update(candidate_node=i,anchor_node=j,development_specs=[lab.dev_specs[k] for k in indices]);r.pop('evidence_sha256',None);self.publish(s,i,'causal',r)
        if s.fin_project:
            s.fin_project['evidence']+=1;s.fin_project['experiments']+=1;s.fin_project['evidence_refs'].append(fin.digest(r))
        return .0
    def can_query(self,s):return self.store is not None and self.count['data_query']<96 and bool(self.coverage)
    def query(self,s):
        if not self.can_query(s):return None
        # Select available type and source; hard cutoff and windows at development time.
        choices=[x for x in self.coverage if x['first']<=self.cutoff and x['kind'] in ('bar','trade','funding','book','mark','contract')]
        if not choices:return None
        choice=s.r.choice(choices);end=min(choice['last'],self.cutoff);start=max(choice['first'],end-30*86400000)
        rows=self.store.events(end,choice['kind'],choice['instrument'],start=start,limit=1024)
        if not rows:return None
        key=(self.lab.scope_for(s),s.id,choice['kind'],choice['instrument'],start,end)
        if key in self.seen:return None
        self.seen.add(key);k=choice['kind'];r={'dataset_sha256':self.identity,'asof':end,'start':start,'kind':k,'instrument':choice['instrument'],'rows':len(rows),'sample_limited':len(rows)==1024,'event_ids':[e['id'] for e in rows[:32]],'event_commitment':digest([e['id'] for e in rows]),'source_hashes':sorted(set(e['source'] for e in rows)),'split':'development','scope_note':'historical as-of observations, not executable prices unless a book exists'}
        values=[e['payload'].get({'bar':'close','trade':'price','funding':'rate','mark':'price'}.get(k,'')) for e in rows];v=[float(v) for v in values if isinstance(v,(float,int))]
        if v:r['observations']={'min':min(v),'max':max(v),'mean':statistics.mean(v),'first':v[0],'last':v[-1]}
        if k=='contract':r['contract_observation']=rows[-1]['payload']
        if k=='book':
            allbooks=self.store.events(end,'book',start=end-120000,limit=10000)
            try:r['put_execution_probe']=option_probe(allbooks,self.lab.nodes[s.fin_active]['policy'],end)
            except ValueError as e:r['probe_blocked']=str(e)
        self.publish(s,s.fin_active,'data_query',r);return 0.
    def context(self,s,node):
        scope=self.lab.scope_for(s);rows=self.by_node.get((scope,node),[])[-2:];out=[]
        for meta,r in rows:
            if r.get('split')!='development':continue
            if meta['tool']=='causal':out.append({'record':meta,'fields':{k:{'remove_delta':v.get('remove_from_candidate',{}).get('delta_mean'),'same_economic_trajectory':v.get('remove_from_candidate',{}).get('same_economic_trajectory')} for k,v in r['tests'].items()},'unmeasured':r['unmeasured'],'note':r['limitations']})
            else:out.append({'record':meta,'data':r})
        return out
    def summary_write(self):
        data={'version':VERSION,'counts':dict(self.count),'records':self.records,'data_identity':self.identity,'cutoff_ms':self.cutoff,'scope':'development only; historical simulator unchanged; quote probes diagnostic; no direct neural training or actual trading'};p=self.w.folder/'market_lab.json';tmp=p.with_suffix('.tmp');tmp.write_text(fin.canonical(data));tmp.replace(p);return data
    def close(self):
        if self.store is not None:
            self.store.close();self.store=None
            if file_sha(self.data_path/'market.sqlite')!=self.identity:raise ValueError('market database changed during campaign')
        return self.summary_write()

def verify(folder,summary):
    for row in summary['records']:
        p=folder/'market_evidence'/(row['sha256']+'.json');r=json.loads(p.read_text());assert fin.digest(r)==row['sha256'] and r['split']=='development'
        if row['tool']=='data_query':assert r['asof']<=summary['cutoff_ms']
    return {'passed':True,'records':len(summary['records']),'scope':'evidence file identity/split, not validation of economic model'}
