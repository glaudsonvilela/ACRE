"""Correct joint-information curriculum preparation. Never overwrites METIS weights."""
import hashlib,json,sys
from pathlib import Path
import hermes,meduza
FOUNDATION_SHA256='2edcc73ea8530573304c60e88d2552a71f13e711a0723ea2bc47d54574ec4c56'
def verify_foundation(path):
    p=Path(path)
    if not p.is_file():raise ValueError('METIS_REAL_FOUNDATION_MISSING')
    with p.open('rb') as fh:
        h=hashlib.sha256()
        for chunk in iter(lambda:fh.read(1024*1024),b''):h.update(chunk)
    if h.hexdigest()!=FOUNDATION_SHA256:raise ValueError('METIS_FOUNDATION_SHA_MISMATCH')
    return h.hexdigest()
def example(snapshot):
    meduza.validate(snapshot);x=[];y=[]
    for c in snapshot['candidates']:
        features=hermes.features(c['rows'],c['cost'],snapshot['budget']).tolist()
        total,ig,decision=hermes.stats(c['rows']);util=hermes.utility(c['rows'],c['cost'])
        x.append(features);y.append({'goal_ig_bits':ig,'marginal_entropy_bits':total,'decision_gain':decision,'utility':util})
    return {'joint_features':x,'labels':y,'stop_label':meduza.label(snapshot)==meduza.STOP,'action_label':meduza.label(snapshot),'snapshot_sha256':meduza.digest(snapshot)}
def export(log,out):
    rows=[];seen=set();n=0
    for line in Path(log).read_text().splitlines():
        raw=json.loads(line);snapshot=raw['snapshot'];n+=1;e=example(snapshot)
        if e['snapshot_sha256'] in seen:continue
        seen.add(e['snapshot_sha256']);rows.append(e)
    obj={'schema':'metis-joint-curriculum/1','scope':'R10.8 development replay, not held-out or independent test; no training performed','source_rows':n,'unique_snapshots':len(rows),'stop':sum(x['stop_label'] for x in rows),'rows':rows}
    Path(out).write_text(json.dumps(obj,allow_nan=False));print({k:v for k,v in obj.items() if k!='rows'})
if __name__=='__main__':export(sys.argv[1],sys.argv[2])
