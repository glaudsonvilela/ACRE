"""MNEMOSYNE: persistent individual reference memory, bound to the Oracle ledger.
Flags certify observable events, not human-like understanding. SQLite remains local.
"""
from __future__ import annotations
import json, sqlite3
from pathlib import Path
import acre_st039_finance_r2 as fin
import acre_st039_oracle as old

RECEIVED=1
REPRODUCED=2
APPLIED=4
TRANSFERRED=8
FLAGS=(RECEIVED,REPRODUCED,APPLIED,TRANSFERRED)
NAMES=('received','reproduced','applied','transferred')
VERSION='mnemosyne/1'

class Registry(old.Registry):
    def __init__(self,path,context):
        super().__init__(path,context)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS brain(
            scope TEXT NOT NULL, ant INTEGER NOT NULL, semantic TEXT NOT NULL,
            node TEXT NOT NULL, flags INTEGER NOT NULL, first_tick INTEGER NOT NULL,
            last_tick INTEGER NOT NULL, source TEXT NOT NULL,
            PRIMARY KEY(scope,ant,semantic));
            CREATE INDEX IF NOT EXISTS brain_ant ON brain(ant);
            CREATE TABLE IF NOT EXISTS brain_fact(scope TEXT NOT NULL, ant INTEGER NOT NULL,
            fact TEXT NOT NULL, kind TEXT NOT NULL, tick INTEGER NOT NULL,
            PRIMARY KEY(scope,ant,fact));''')
    def learn(self,scope,ant,node,semantic,tick,flag,source,evidence):
        if flag not in FLAGS:raise ValueError('invalid memory flag')
        self._begin()
        try:
            r=self.db.execute('SELECT node,flags FROM brain WHERE scope=? AND ant=? AND semantic=?',(scope,ant,semantic)).fetchone()
            if r is None:
                if flag!=RECEIVED:raise ValueError('knowledge must be acquired first')
                self.db.execute('INSERT INTO brain VALUES(?,?,?,?,?,?,?,?)',(scope,ant,semantic,node,flag,tick,tick,source))
            else:
                if r[0]!=node:raise ValueError('memory alias mismatch')
                if r[1]&flag:self._rollback();return False
                self.db.execute('UPDATE brain SET flags=?,last_tick=? WHERE scope=? AND ant=? AND semantic=?',(r[1]|flag,tick,scope,ant,semantic))
            self._event('brain_memory',scope=scope,ant=ant,node=node,semantic=semantic,tick=tick,flag=flag,source=source,evidence=evidence)
            self._commit();return True
        except BaseException:self._rollback();raise
    def fact(self,scope,ant,kind,evidence,tick):
        key=fin.digest([kind,evidence]);self._begin()
        try:
            r=self.db.execute('INSERT OR IGNORE INTO brain_fact VALUES(?,?,?,?,?)',(scope,ant,key,kind,tick))
            if not r.rowcount:self._rollback();return key,False
            self._event('brain_fact',scope=scope,ant=ant,fact=key,fact_kind=kind,evidence=evidence,tick=tick);self._commit();return key,True
        except BaseException:self._rollback();raise

def audit(path,nodes,head):
    """Replay memory projection on top of the R3 ledger audit. No holdout data imported."""
    base=old.audit(path,nodes,head);db=sqlite3.connect(path);memory={};facts={};fetch=set();closed=set();opened=set();counts={k:0 for k in NAMES};project_counts={};prompts=0;visible={};findings={};qualification={}
    for (raw,) in db.execute('SELECT event FROM chain ORDER BY seq'):
        e=json.loads(raw);k=e['kind']
        if k=='finish' and e['status']=='validated':visible[e['node']]=e['scope']
        elif k=='challenge' and e.get('finding_id'):findings[e['finding_id']]=(e['scope'],e['evidence_hash'],e['node'])
        elif k=='qualification':
            key=(e['scope'],e['node'],e['anchor'],e['goal']);bank=qualification.setdefault(key,[]);assert e['node'] in visible and e['anchor'] in visible and e['index']==len(bank),'qualification provenance';m=e['metrics'];r=e['reference'];metric={'liquidations':'liquidations','drawdown':'drawdown_worst','funding':'funding_mean','return':'return_mean','spot':'spot_min'}[e['goal']];sign=-1 if e['goal'] in ('drawdown','liquidations') else 1;assert abs(e['goal_delta']-sign*(m[metric]-r[metric]))<1e-8,'qualification delta';assert not e['passed'] or (m['liquidations']==0 and e['goal_delta']>=-1e-8 and __import__('r108_logistikos').qualifies_tradeoff(m,r)),'qualification predicate';bank.append(e)
        elif k=='brain_memory':
            key=(e['scope'],e['ant'],e['semantic']);flag=e['flag'];node=e['node'];assert node in nodes and old.identity(nodes[node]['policy'])[1]==e['semantic'] and flag in FLAGS,'brain artifact identity';prev=memory.get(key)
            if prev is None:
                assert flag==RECEIVED,'first memory event';memory[key]=[node,flag,e['tick'],e['tick'],e['source']]
            else:
                assert prev[0]==node and not prev[1]&flag and e['tick']>=prev[3],'duplicate/out of order brain event';prev[1]|=flag;prev[3]=e['tick']
            counts[NAMES[FLAGS.index(flag)]]+=1
            if flag==REPRODUCED:assert e['evidence'].get('match') is True,'replication evidence'
            if flag==APPLIED:assert e['evidence'].get('experiment') in ('candidate','challenge','qualification'),'application evidence'
            if flag==TRANSFERRED:assert e['evidence'].get('passed') is True and e['evidence'].get('candidate') in nodes,'transfer evidence'
        elif k=='brain_fact':
            key=(e['scope'],e['ant'],e['fact']);assert key not in facts and e['fact']==fin.digest([e['fact_kind'],e['evidence']]),'brain fact integrity';facts[key]=(e['fact_kind'],e['tick'])
        elif k=='fetch':
            key=(e['scope'],e['recipient'],e['semantic']);assert key not in fetch,'duplicate charged acquisition';assert key in memory,'fetch missing brain memory';fetch.add(key)
        elif k=='project_start':
            assert e['id'] not in opened,'project ID repeated';opened.add(e['id'])
        elif k=='project_end':
            i=e['id'];assert i in opened and i not in closed,'project closure';closed.add(i);st=e['outcome'];project_counts[st]=project_counts.get(st,0)+1
            if st=='validated_development':assert e['evidence']>0 and e['proposals']>0 and e['qualification_passed'] is True and e['solution'] in nodes,'premature project validation'
            if st=='refuted':assert e['experiments']>0 and e['evidence']>0,'refutation without experiment'
        elif k=='prometheus_context':
            ctx=e['retrieved'];assert e['digest']==fin.digest(ctx) and e['nodes']==[v['id'] for v in ctx['nodes']],'context provenance'
            for v in ctx['nodes']:
                i=v['id'];assert visible.get(i) in ('baseline',e['scope']) and v['hash']==nodes[i]['semantic_hash'],'read-only scoped RAG';assert all(k in nodes[i]['train'] and nodes[i]['train'][k]==value for k,value in v['metrics'].items()),'RAG metric provenance'
                if 'policy' in v:assert v['policy']==nodes[i]['policy'],'RAG policy provenance'
            for f in ctx['counterexamples']:assert findings[f['finding_id']]==(e['scope'],f['evidence_hash'],f['node']),'RAG finding provenance'
            prompts+=1
    actual={(s,a,h):[n,f,t,u,x] for s,a,h,n,f,t,u,x in db.execute('SELECT * FROM brain')};assert actual==memory,'brain projection mismatch'
    actual_facts={(s,a,f):(k,t) for s,a,f,k,t in db.execute('SELECT * FROM brain_fact')};assert actual_facts==facts,'brain fact projection mismatch';db.close()
    base['mnemosyne']={'valid':True,'memory_records':len(memory),'fact_records':len(facts),'flags':counts,'unique_charged_fetches':len(fetch),'project_outcomes':project_counts,'open_projects':len(opened-closed),'prometheus_contexts':prompts,'qualification_records':sum(map(len,qualification.values()))};return base
