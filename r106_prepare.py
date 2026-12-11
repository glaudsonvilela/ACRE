"""One-time CPU preparation from the exact SPECTER2 snapshots; no training or GPU rent."""
import argparse,os,json,tempfile
from pathlib import Path
import numpy as np,torch
from r106_chaos import ROOT,BANK,GOALS,load_config,normalize,sha,need,Catalog

def prepare(download=False):
    from importlib.metadata import version
    from transformers import AutoTokenizer
    from adapters import AutoAdapterModel
    from huggingface_hub import snapshot_download
    conf,topics,names=load_config();torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    for pkg in ('transformers','adapters','tokenizers'):need(version(pkg)==conf[pkg],f'{pkg} must be {conf[pkg]}')
    need(tuple(int(x) for x in torch.__version__.split('+')[0].split('.')[:2])>=(2,6),'torch >=2.6 required for trusted pinned .bin')
    paths=[]
    for i,(repo,rev) in enumerate(((conf['base'],conf['base_revision']),(conf['adapter'],conf['adapter_revision']))):
        expected={k.split('/',1)[1]:h for k,h in conf['artifact_sha256'].items() if k.startswith(str(i)+'/')}
        folder=Path(snapshot_download(repo,revision=rev,local_files_only=not download,allow_patterns=list(expected)))
        for rel,h in expected.items():need((folder/rel).is_file() and sha(folder/rel)==h,'encoder hash mismatch: '+rel)
        paths.append(folder)
    tokenizer=AutoTokenizer.from_pretrained(str(paths[0]),local_files_only=True,trust_remote_code=False)
    model=AutoAdapterModel.from_pretrained(str(paths[0]),local_files_only=True,trust_remote_code=False)
    model.load_adapter(str(paths[1]),load_as='proximity',set_active=True);model.eval().requires_grad_(False)
    need(sum(p.numel() for p in model.parameters())==conf['parameters'],'encoder parameter count')
    texts=list(GOALS.values())+names;emb=[]
    # Each entry here is short; use exactly CLS with L2 normalization as trained; no long document claim.
    with torch.inference_mode():
        for start in range(0,len(texts),16):
            batch=texts[start:start+16];inputs=tokenizer(batch,add_special_tokens=True,padding=True,truncation=True,max_length=512,return_tensors='pt',return_token_type_ids=False)
            out=model(**inputs).last_hidden_state[:,0,:].float().numpy();emb.append(normalize(out))
            if start%128==0:print('CATALOGO',min(start+16,len(texts)),'/',len(texts),flush=True)
    arr=np.concatenate(emb);meta={k:conf[k] for k in ('candidate_sha256','topic_map_sha256','base_revision','adapter_revision','artifact_sha256')};meta.update(fixture=False,goal_keys=list(GOALS),goal_texts=list(GOALS.values()),topic_names=names,precision='cpu-fp32',model_parameters=conf['parameters'],torch=str(torch.__version__),transformers=version('transformers'),adapters=version('adapters'))
    need(BANK.resolve()==BANK,'catalog path redirected');BANK.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.r106-bank-',suffix='.npz',dir=BANK.parent);os.close(fd)
    try:
        np.savez_compressed(tmp,embeddings=arr,metadata=np.asarray(json.dumps(meta,ensure_ascii=False)))
        Catalog(bank=tmp);os.replace(tmp,BANK)
    finally:Path(tmp).unlink(missing_ok=True)
    print('CATALOGO PRONTO:',BANK,'sha256',sha(BANK),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--download',action='store_true');a=p.parse_args();prepare(a.download)
