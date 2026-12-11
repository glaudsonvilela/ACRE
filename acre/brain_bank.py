"""Private FP32 model state, file-backed, immutable snapshots and copy-on-write.
The foundation is shared on disk only until an individual's first accepted update.
Never mutate a checkpoint file in place; MAP_PRIVATE prevents write-through.
"""
from collections.abc import MutableMapping
from collections import OrderedDict
from pathlib import Path
import hashlib, mmap, os, json, time
from concurrent.futures import ThreadPoolExecutor
import torch


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def load_mapped(path, factory):
    with torch.serialization.set_default_mmap_options(mmap.MAP_PRIVATE):
        d=torch.load(path,map_location='cpu',weights_only=True,mmap=True)
    with torch.device('meta'):
        model=factory(d['config'])
    model.load_state_dict(d['state'],assign=True)
    return model.eval()


def atomic_link(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() and os.path.samefile(src,dest):return
    tmp=dest.with_suffix(dest.suffix+'.linktmp')
    if tmp.exists():tmp.unlink()
    os.link(src,tmp,follow_symlinks=False)
    os.replace(tmp,dest)


def audit_files(root,folder,hashes,meta_hashes):
    actual={str(p.relative_to(root)) for p in folder.rglob('*.pt')}
    if actual!=set(hashes):raise RuntimeError('Weight inventory mismatch')
    actual_meta={str(p.relative_to(root)) for p in folder.rglob('*.meta.json')}
    if actual_meta!=set(meta_hashes):raise RuntimeError('Metadata inventory mismatch')
    cache={}
    for rel,expected in {**hashes,**meta_hashes}.items():
        p=root/rel;st=p.stat();key=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        if key not in cache:cache[key]=sha(p)
        if cache[key]!=expected:raise RuntimeError('Checkpoint integrity: '+rel)
    return len(actual),len(cache)


class BrainBank(MutableMapping):
    """Only the caller thread mutates models and index; writer receives detached clones.
    Backpressure is explicit. Snapshot/eviction/close are durability barriers.
    """
    def __init__(self,root,folder,foundation,factory,config,hashes,meta_hashes,guard,save,save_json,cache_limit=16,async_write=False,max_pending=2):
        self.root=Path(root);self.folder=Path(folder);self.foundation=Path(foundation);self.factory=factory;self.config=config;self.hashes=hashes;self.meta_hashes=meta_hashes;self.guard=guard;self.save_file=save;self.save_json=save_json
        self.paths={};self.resident=OrderedDict();self.cache_limit=int(cache_limit);self.commits=0;self.loads=0;self.evictions=0;self.written_bytes=0
        self.async_write=bool(async_write);self.max_pending=int(max_pending);self.pending=OrderedDict();self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='acre-weight-writer') if async_write else None
        self.submitted=0;self.queue_peak=0;self.clone_seconds=0.;self.persist_seconds=0.;self.hash_seconds=0.;self.wait_seconds=0.;self.load_seconds=0.;self.backpressure=0;self.closed=False
        if self.cache_limit<4 or self.max_pending<1:raise ValueError('invalid bank bounds')
    def rel(self,p):return str(Path(p).relative_to(self.root))
    def register(self,i):
        if i in self.paths:raise ValueError('duplicate identity')
        self.paths[i]=self.foundation
    def __contains__(self,i):return i in self.paths
    def __len__(self):return len(self.paths)
    def __iter__(self):return iter(self.paths)
    def _write(self,p,obj):
        t=time.monotonic();self.save_file(p,obj);write=time.monotonic()-t;t=time.monotonic();digest=sha(p);hash_time=time.monotonic()-t
        return digest,p.stat().st_size,write,hash_time
    def _finish(self,i,wait=True):
        item=self.pending.get(i)
        if item is None:return True
        p,f=item
        if not wait and not f.done():return False
        t=time.monotonic();digest,n,write,hash_time=f.result();self.wait_seconds+=time.monotonic()-t
        self.hashes[self.rel(p)]=digest;self.paths[i]=p;self.commits+=1;self.written_bytes+=n;self.persist_seconds+=write;self.hash_seconds+=hash_time;del self.pending[i]
        return True
    def poll(self):
        for i in list(self.pending):self._finish(i,False)
    def ready(self,i=None):
        self.poll();return (i is None or i not in self.pending) and len(self.pending)<self.max_pending
    def flush(self):
        for i in list(self.pending):self._finish(i)
    def close(self):
        if self.closed:return
        try:self.flush()
        finally:
            if self.pool is not None:self.pool.shutdown(wait=True)
            self.closed=True
    def _trim(self):
        while len(self.resident)>self.cache_limit:
            i=next(iter(self.resident));self._finish(i);self.resident.pop(i);self.evictions+=1
    def resize(self,n):
        self.cache_limit=max(4,int(n));self.poll();self._trim()
    def __getitem__(self,i):
        if i not in self.paths:raise KeyError(i)
        if i not in self.resident:
            self._finish(i);t=time.monotonic();self.resident[i]=load_mapped(self.paths[i],self.factory);self.load_seconds+=time.monotonic()-t;self.loads+=1
        self.resident.move_to_end(i);self._trim();return self.resident[i]
    def __setitem__(self,i,model):
        if i not in self.paths:raise KeyError(i)
        if self.closed:raise RuntimeError('closed bank')
        self.guard();p=self.folder/f'ant_{i:05d}'/'current.pt'
        self._finish(i);self.poll();self.submitted+=1
        if not self.async_write:
            digest,n,write,hash_time=self._write(p,{'config':self.config,'state':model.state_dict(),'epoch':0,'identity':i});self.hashes[self.rel(p)]=digest;self.paths[i]=p;self.commits+=1;self.written_bytes+=n;self.persist_seconds+=write;self.hash_seconds+=hash_time;self.resident.pop(i,None);return
        while len(self.pending)>=self.max_pending:
            self.backpressure+=1;self._finish(next(iter(self.pending)))
        # No mutable model storage may cross the thread boundary.
        t=time.monotonic();state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()};self.clone_seconds+=time.monotonic()-t
        obj={'config':dict(self.config),'state':state,'epoch':0,'identity':i};future=self.pool.submit(self._write,p,obj);self.pending[i]=(p,future);self.queue_peak=max(self.queue_peak,len(self.pending))
        self.resident[i]=model;self.resident.move_to_end(i);self._trim()
    def __delitem__(self,i):
        self._finish(i);del self.paths[i];self.resident.pop(i,None)
    def commit(self,i,model):self[i]=model
    def digest(self,i):
        self._finish(i);return self.hashes[self.rel(self.paths[i])]
    def snapshot(self,i,kind,meta):
        self.guard();self._finish(i);src=self.paths[i];dest=self.folder/f'ant_{i:05d}'/(kind+'.pt')
        atomic_link(src,dest);rel=self.rel(dest);self.hashes[rel]=self.digest(i)
        side=dest.with_suffix('.meta.json');self.save_json(side,{**meta,'weights':rel,'sha256':self.hashes[rel],'storage':'immutable_hardlink_private_mmap'})
        self.meta_hashes[self.rel(side)]=sha(side);return rel
    def summary(self):
        # A frame must never wait for every pending write. Last durable versions only.
        return {'mode':'private_mmap_async' if self.async_write else 'private_mmap_copy_on_write','identities':len(self.paths),'mapped_objects':len(self.resident),'cache_limit':self.cache_limit,'evictions':self.evictions,'individual_commits':self.commits,'submitted_commits':self.submitted,'pending_writes':len(self.pending),'pending_limit':self.max_pending,'queue_peak':self.queue_peak,'mapping_loads':self.loads,'weight_bytes_written':self.written_bytes,'distinct_weight_states':len(set(self.hashes[self.rel(p)] for p in self.paths.values() if self.rel(p) in self.hashes)),'clone_seconds':self.clone_seconds,'persist_seconds':self.persist_seconds,'hash_seconds':self.hash_seconds,'wait_seconds':self.wait_seconds,'load_seconds':self.load_seconds,'backpressure':self.backpressure}
