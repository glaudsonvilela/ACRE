"""Dispositivo validado, métricas e gradientes isolados entre ciclos."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from time import perf_counter,process_time
from collections import Counter
import os,resource,subprocess,shutil
import torch
from r111_paper import need

MODE='auto'
ROOT=None
def configure(root,mode='auto'):
    global ROOT,MODE
    ROOT=Path(root);MODE=mode

def choose(mode):
    need(mode in ('cpu','cuda','auto'),'dispositivo')
    if mode=='cpu':return 'cpu','seleção manual'
    try:
        need(torch.cuda.is_available(),'CUDA indisponível nesta instalação')
        # Testa kernels e gradiente, inclusive em placas de gerações anteriores.
        with torch.enable_grad():
            q=torch.ones(2,4,8,32,device='cuda',requires_grad=True)
            y=torch.nn.functional.scaled_dot_product_attention(q,q,q)
            torch.nn.functional.layer_norm(y,(32,)).square().mean().backward()
            need(torch.isfinite(q.grad).all().item(),'gradiente CUDA')
        torch.cuda.synchronize()
        return 'cuda',torch.cuda.get_device_name()
    except (ValueError,RuntimeError,AssertionError,OSError) as exc:
        if mode=='cuda':raise ValueError('CUDA solicitada e indisponível. '+str(exc)) from exc
        return 'cpu',str(exc).splitlines()[0][:225]

def bench(nets,device):
    """Execução real das cinco redes, com backward, antes de usar o dispositivo."""
    from conjunto import rollout
    import g3
    out={}
    for name,net in nets.items():
        net.to(device)
        x=torch.zeros(8,8,43,device=device)
        x[:,:,0]=1;x[:,:,32]=1
        cards=torch.zeros(8,6,23,device=device);cards[:,:,0]=1;cards[:,:,9]=1;cards[:,:,17]=1
        seq=torch.ones(8,8,dtype=torch.long,device=device)
        def run():
            if name=='chaos':return net(x,cards)[0]
            if name=='daedalus':return net(x,seq)['program']
            return next(iter(net(x).values()))
        flag=next(net.parameters()).requires_grad
        try:
            net.requires_grad_(True)
            run().sum().backward()
            need(all(p.grad is None or torch.isfinite(p.grad).all().item() for p in net.parameters()),'gradientes inválidos')
            with torch.no_grad():
                if name=='chaos':g3.shadow(net,x,cards)
                if name=='daedalus':rollout(net,x,['spot']*len(x))
                if device=='cuda':torch.cuda.synchronize()
                start=perf_counter()
                for _ in range(3):y=run()
                if device=='cuda':torch.cuda.synchronize()
                out[name]=round(1000*(perf_counter()-start)/3,3)
                need(torch.isfinite(y).all().item(),'falha no teste da rede '+name)
        finally:net.zero_grad(set_to_none=True);net.requires_grad_(flag)
    return out

def gpu_load():
    try:
        if not shutil.which('nvidia-smi'):return None
        x=subprocess.run(['nvidia-smi','--query-gpu=utilization.gpu','--format=csv,noheader,nounits'],
                         capture_output=True,text=True,timeout=1.5,check=True,env={k:v for k,v in os.environ.items() if k in ('PATH','LANG')})
        return [int(v) for v in x.stdout.splitlines()]
    except (OSError,subprocess.SubprocessError,ValueError):return None

def candidate(net,name,train,guard):
    from plasticidade import step_checked,signature
    begin=perf_counter()
    trial=deepcopy(net)
    info=step_checked(trial,name,train,guard)
    state=trial.state_dict() if info['aceito'] else None
    return info,state,signature(trial),round((perf_counter()-begin)*1000,2)

class Runtime:
    def __init__(self,minds):
        self.device,self.reason=choose(MODE)
        if self.device=='cuda':
            try:
                bench(minds.nets,self.device)
                torch.cuda.reset_peak_memory_stats()
            except (RuntimeError,ValueError,AssertionError) as exc:
                if MODE=='cuda':raise
                self.device='cpu';self.reason='teste das redes falhou '+str(exc)[:150]
        for net in minds.nets.values():net.to(self.device)
        self.times={};self.count=Counter();self.jobs=[];self.training={};self.load=None
        self.cpu=process_time();self.wall=perf_counter()
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='acre119')
        self.aux=None;self.wait_ms=0.;self.load_future=None
        minds.runtime119=self
    def stamp(self,name,t):
        if self.device=='cuda':torch.cuda.synchronize()
        self.times[name]=round(1000*(perf_counter()-t),2)
    def submit(self,trainer,name,train,guard):
        net=trainer.e.minds.nets[name]
        self.jobs.append((name,trainer.current[name],[q['id'] for q in train],[q['id'] for q in guard],
                          self.pool.submit(candidate,net,name,train,guard)))
    def apply(self,e):
        # Ponto único de troca, antes de avançar o relógio. O trabalhador nunca escreve no Oráculo.
        start=perf_counter()
        if self.load_future and self.load_future.done():self.load=self.load_future.result();self.load_future=None
        for name,prev,ids,guard,fut in self.jobs:
            row,state,h,ms=fut.result()
            tr=e.science.learn
            need(tr.current[name]==prev,'gradiente obsoleto')
            if state is not None:
                e.minds.nets[name].load_state_dict(state,strict=True)
                tr.accept[name]+=1;tr.current[name]=h
            need(h==tr.current[name],'cópia divergente')
            row.update(sha_antes=prev,sha_depois=h,ajuste=ids,guarda=guard)
            self.training[name]=ms;self.count[name]+=1
            e.log('gradiente',row)
        self.jobs.clear()
        self.wait_ms=round(1000*(perf_counter()-start),2)
    def sample(self):
        if self.device=='cuda' and self.load_future is None:self.load_future=self.pool.submit(gpu_load)
    def stats(self):
        cuda=self.device=='cuda'
        return dict(dispositivo=self.device,motivo=self.reason,torch=str(torch.__version__),
            redes_ms=dict(self.times),treino_ms=dict(self.training),passos=dict(self.count),espera_ms=self.wait_ms,
            cpu_processo_pct=round(100*(process_time()-self.cpu)/max(.001,perf_counter()-self.wall),1),
            rss_pico_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),
            gpu_pct=self.load,vram_mib=round(torch.cuda.memory_allocated()/1048576,1) if cuda else None,
            pico_vram_mib=round(torch.cuda.max_memory_allocated()/1048576,1) if cuda else None)
    def stop(self):
        self.pool.shutdown(wait=True,cancel_futures=True)
