"""Experimental R10.6: actual trained topic/project head; NO untrained pair scores.
Precompute a pinned SPECTER2 catalog before the campaign. No encoder or network
in this runtime. Topic names are public retrieval hints, not verified analogies.
"""
from __future__ import annotations
import hashlib,json,math
from pathlib import Path
import numpy as np
import torch
from torch import nn
ROOT=Path(__file__).resolve().parent
GOALS={
 'drawdown':'Financial risk: reduce peak-to-trough loss and expected shortfall in a BTC spot portfolio with dynamic hedging.',
 'return':'Financial portfolio protection: improve net risk-adjusted return and upside capture while retaining BTC.',
 'funding':'Financial derivatives: reduce funding, premium, trading and margin costs of portfolio insurance.',
 'spot':'Portfolio insurance: preserve the initial BTC inventory without selling; robust risk control.',
 'liquidations':'Derivatives risk management: prevent margin liquidation, gaps, collateral deficits and cascading failures.'}
BANK=ROOT/'treinamento'/'atlas'/'r106_catalog.npz'
VERSION='ACRE-ST040-ATHENA-R10.6-PRAXIS-TELOS'

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,msg):
    if not ok:raise ValueError('R106 CHAOS: '+msg)
def load_config(root=ROOT):
    root=Path(root);m=json.loads((root/'r106_encoder.json').read_text())
    need(sha(root/'r106_candidate.npz')==m['candidate_sha256'],'candidate hash')
    need(sha(root/'r106_topic_map.json')==m['topic_map_sha256'],'topic map hash')
    t=json.loads((root/'r106_topic_map.json').read_text())['topics'];t=sorted((x for x in t if x['class_index'] is not None and x['eligible']),key=lambda x:x['class_index'])
    need([x['class_index'] for x in t]==list(range(879)),'class ordering')
    names=[x['names'][0] for x in t];need(all(isinstance(n,str) and n.strip() and len(n)<=512 for n in names),'topic names')
    return m,t,names

def load_head(root=ROOT):
    m,t,names=load_config(root)
    # Exact trained architecture; omit pair entirely so its untrained weights cannot affect selection.
    project=nn.Sequential(nn.Linear(768,192),nn.GELU(),nn.LayerNorm(192),nn.Linear(192,96),nn.GELU())
    topic=nn.Linear(96,len(names))
    with np.load(Path(root)/'r106_candidate.npz',allow_pickle=False) as f:
        need(len(f.files)==12 and all(f[k].dtype==np.float32 and np.isfinite(f[k]).all() for k in f.files),'invalid weights')
        for name,module in (('project',project),('topic',topic)):
            module.load_state_dict({k[len(name)+1:]:torch.from_numpy(f[k].copy()) for k in f.files if k.startswith(name+'.')},strict=True)
            module.eval().requires_grad_(False)
    need(sum(p.numel() for mod in (project,topic) for p in mod.parameters())==251823,'trained parameter count')
    return project,topic

def normalize(x):
    x=np.asarray(x,dtype=np.float64);need(x.ndim==2 and np.isfinite(x).all(),'embedding shape/nonfinite')
    norm=np.linalg.norm(x,axis=1,keepdims=True);need(np.all(norm>1e-12) and np.isfinite(norm).all(),'zero embedding')
    return (x/norm).astype(np.float32)

def calibrated(scores,g,k=24,epsilon=.05):
    """Explicit exploration floor; rank-normalized scores avoid a flat softmax on 879 classes.
    Equal scores stay equal (no artificial information from tie ordering).
    Return distribution, normalized entropy, effective support and component TV.
    """
    r,d=(np.asarray(x,dtype=np.float64) for x in scores)
    need(r.ndim==d.ndim==1 and r.shape==d.shape and len(r)>0,'scores shape')
    need(np.isfinite(r).all() and np.isfinite(d).all() and math.isfinite(g) and 0<=g<=1,'nonfinite/gene')
    need(isinstance(k,int) and k>0 and 0<=epsilon<=1,'calibration settings')
    n=len(r)
    def component(v):
        vals,inv,counts=np.unique(v,return_inverse=True,return_counts=True)
        if len(vals)==1:return np.full(n,1/n)
        # Midranks with ties; shortlist includes all tied at boundary. Scale rank, not raw score magnitude.
        ranks=(np.cumsum(counts)-.5*counts)/n;rank=ranks[inv]
        cut=np.partition(v,max(0,n-min(k,n)))[max(0,n-min(k,n))];mask=v>=cut
        z=np.exp(8*(rank[mask]-1));out=np.zeros(n);out[mask]=z/z.sum();return out
    a,b=component(r),component(d);p=(1-epsilon)*((1-g)*a+g*b)+epsilon/n;p/=p.sum()
    raw_h=-float(np.sum(p[p>0]*np.log(p[p>0])));h=raw_h/math.log(n) if n>1 else 0.
    need(np.isfinite(p).all() and np.all(p>=0) and abs(float(p.sum())-1)<1e-12 and -1e-12<=h<=1+1e-12,'probability invariant')
    return p,{'entropy':max(0.,min(1.,h)),'effective_support':math.exp(raw_h),'component_tv':float(.5*np.abs(a-b).sum()),'shortlist':min(k,n),'epsilon':epsilon}

class Catalog:
    def __init__(self,root=ROOT,bank=None,*,allow_fixture=False):
        self.root=Path(root);self.config,self.topics,self.names=load_config(root);self.bank=Path(bank) if bank else self.root/'treinamento'/'atlas'/'r106_catalog.npz'
        need(self.bank.is_file() and not self.bank.is_symlink(),'catálogo ausente; execute preparar_chaos primeiro')
        with np.load(self.bank,allow_pickle=False) as f:
            need(set(f.files)=={'embeddings','metadata'},'bank fields')
            self.meta=json.loads(str(f['metadata'].item()));self.E=f['embeddings'].copy()
        need(self.meta.get('fixture') is False or (allow_fixture and self.meta.get('fixture') is True),'diagnostic bank forbidden')
        need(self.meta.get('candidate_sha256')==self.config['candidate_sha256'] and self.meta.get('topic_map_sha256')==self.config['topic_map_sha256'],'bank provenance')
        need(self.meta.get('base_revision')==self.config['base_revision'] and self.meta.get('adapter_revision')==self.config['adapter_revision'] and self.meta.get('artifact_sha256')==self.config['artifact_sha256'],'encoder provenance')
        need(self.meta.get('goal_keys')==list(GOALS) and self.meta.get('goal_texts')==list(GOALS.values()) and self.meta.get('topic_names')==self.names,'bank ordering')
        need(self.E.shape==(len(GOALS)+len(self.names),768) and self.E.dtype==np.float32 and np.isfinite(self.E).all(),'bank embedding shape/nonfinite')
        need(np.max(np.abs(np.linalg.norm(self.E.astype(np.float64),axis=1)-1))<1e-4,'embedding norm')
        self.bank_sha256=sha(self.bank);self.project,self.topic=load_head(root)
        with torch.inference_mode():
            projected=self.project(torch.from_numpy(self.E));logits=self.topic(projected)
            need(torch.isfinite(projected).all().item() and torch.isfinite(logits).all().item(),'nonfinite inference')
            self.P=normalize(projected.numpy());self.logits=logits.numpy()
        self.n=len(GOALS);self.used=0;self.choices=[]
    def select(self,goal,g,rng,used=()):
        i=list(GOALS).index(goal) if goal in GOALS else 0
        keep=np.array([j for j,t in enumerate(self.names) if t not in used],dtype=int)
        if not len(keep):return None
        # Raw SPECTER2 remains a baseline, since learned projection had poorer geometry fidelity.
        # Actual trained logits for mission text and trained topic confidence of each topic label
        # help direct retrieval. A low score is not a negative analogy label.
        raw=np.clip(self.E[self.n+keep]@self.E[i],-1,1)
        proj=np.clip(self.P[self.n+keep]@self.P[i],-1,1)
        def rank(v):
            _,inv,c=np.unique(v,return_inverse=True,return_counts=True)
            return ((np.cumsum(c)-.5*c)/len(v))[inv]
        topic=rank(self.logits[i,keep]);raw_r=rank(raw);pr=rank(proj)
        relevance=.50*raw_r+.30*topic+.20*pr
        # Prefer middle-distance (not unrelated extremes), retaining a topic/semantic bridge.
        divergence=.60*(1-np.abs(raw_r-.35)/.65)+.25*topic+.15*pr
        p,m=calibrated((relevance,divergence),float(g));idx=rng.choices(range(len(keep)),weights=p.tolist(),k=1)[0];j=int(keep[idx]);self.used+=1
        rec={'topic_id':self.topics[j]['topic_id'],'topic_index':j,'topic_name':self.names[j],'goal':goal,'gene':float(g),'raw_cosine':float(raw[idx]),'projection_cosine':float(proj[idx]),'topic_logit':float(self.logits[i,j]),'selection_probability':float(p[idx]),'candidates':len(keep),**m,'status':'retrieval_hint_not_analogy','pair_head':'disabled'}
        self.choices.append(rec);return rec
    def summary(self):
        return {'candidate_sha256':self.config['candidate_sha256'],'bank_sha256':self.bank_sha256,'topic_map_sha256':self.config['topic_map_sha256'],'encoder_base_revision':self.config['base_revision'],'encoder_adapter_revision':self.config['adapter_revision'],'trained_parameters_used':251823,'pair_parameters_used':0,'catalog_topics':len(self.names),'selections':self.used,'fixture':self.meta['fixture'],'mean_entropy':sum(c['entropy'] for c in self.choices)/self.used if self.used else None,'choices':self.choices,'limits':'Topic/goal text retrieval, not full-text classification or validated analogy. No per-document encoding during campaign.'}

def bank_identity(root=ROOT):
    # Load and verify real embeddings and actual learned forward pass; no network.
    c=Catalog(root);return {k:v for k,v in c.summary().items() if k in ('candidate_sha256','bank_sha256','topic_map_sha256','encoder_base_revision','encoder_adapter_revision','trained_parameters_used','pair_parameters_used','catalog_topics','fixture')}

def audit106(folder,report):
    from r106_telos import CONTRACT,DIGEST
    r=report['r106'];c=r['chaos'];knowledge=json.loads((Path(folder)/'r105_knowledge.json').read_text());branches=[b['neural_topic'] for b in knowledge['branches'] if 'neural_topic' in b]
    need(r['telos']==CONTRACT and r['telos_sha256']==DIGEST,'mission contract')
    need(c['selections']==len(branches) and c['choices']==branches,'neural branch genealogy')
    need(c['trained_parameters_used']==251823 and c['pair_parameters_used']==0,'wrong head')
    need(all(0<=b['entropy']<=1 and 0<b['selection_probability']<=1 and b['pair_head']=='disabled' for b in branches),'branch numerics')
    need(c['candidate_sha256']==load_config()[0]['candidate_sha256'],'candidate mismatch')
    return {'passed':True,'neural_topic_branches':len(branches),'scope':'technical and provenance checks; not analogy validity or financial superiority'}
