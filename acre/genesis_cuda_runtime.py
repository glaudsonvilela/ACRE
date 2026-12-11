"""Additive GENESIS R10.2 execution backend. Original curriculum/spec hashes unchanged."""
import os, time, json, gc
import torch
from pathlib import Path


def device():
    mode=os.getenv('GENESIS_DEVICE','cpu')
    if mode not in ('cpu','cuda'):raise RuntimeError('GENESIS_DEVICE deve ser cpu ou cuda')
    if mode=='cuda':
        if not torch.cuda.is_available():raise RuntimeError('CUDA indisponível no PyTorch deste ambiente. Rode o probe; não houve fallback automático.')
        # Pascal lacks FlashAttention/Tensor Cores. Keep FP32, use supported SDPA math.
        if torch.cuda.get_device_capability(0)[0]<8:
            for name in ('enable_flash_sdp','enable_mem_efficient_sdp','enable_cudnn_sdp'):
                f=getattr(torch.backends.cuda,name,None)
                if f:f(False)
            torch.backends.cuda.enable_math_sdp(True)
        return torch.device('cuda:0')
    return torch.device('cpu')

def model_device(net):return next(net.parameters()).device

def cpu_tree(x):
    if isinstance(x,torch.Tensor):return x.detach().cpu()
    if isinstance(x,dict):return {k:cpu_tree(v) for k,v in x.items()}
    if isinstance(x,list):return [cpu_tree(v) for v in x]
    if isinstance(x,tuple):return tuple(cpu_tree(v) for v in x)
    return x

def atomic_save(path,obj):
    import meduza
    meduza.atomic_save(path,cpu_tree(obj))

def runtime_record(folder,net,ep,step):
    info={'time_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'backend':str(model_device(net)),'torch':str(torch.__version__),'cuda_build':torch.version.cuda,'resume_epoch':ep,'resume_step':step,'precision':'float32','bitwise_equivalence_cpu_cuda':False}
    if model_device(net).type=='cuda':info.update(gpu=torch.cuda.get_device_name(0),capability=list(torch.cuda.get_device_capability(0)))
    with (Path(folder)/'runtime_backends.jsonl').open('a') as f:f.write(json.dumps(info)+'\n')
    print('BACKEND',json.dumps(info),flush=True)

@torch.inference_mode()
def finance_generate(net,ctx,seeds,temperatures):
    # Original candidate grammar and CPU RNG retained; only forward pass moves.
    import daedalus16 as d
    import daedalus_r10 as old
    if model_device(net).type=='cpu':return d.generate_batch(net,ctx,seeds,temperatures)
    net.eval();rng=[torch.Generator().manual_seed(s) for s in seeds];z=[list(ctx) for _ in seeds];p=[[] for _ in seeds];active=list(range(len(seeds)))
    def draw(indices,allowed):
        logits=net(torch.tensor([z[i] for i in indices],device=model_device(net)))[:,-1,allowed].cpu();picks=[]
        for row,i in enumerate(indices):
            t=allowed[int(torch.multinomial(torch.softmax(logits[row]/temperatures[i],0),1,generator=rng[i]))];z[i].append(t);picks.append(t)
        return picks
    for step in range(d.MAX_OPS):
        if not active:break
        allowed=[d.ID['OP:'+op] for op in old.OPS]+([d.EOS] if step else [])
        ops=draw(active,allowed);keep=[(i,t) for i,t in zip(active,ops) if t!=d.EOS];active=[i for i,t in keep]
        for i,t in keep:p[i].append([d.VOCAB[t][3:]])
        if not active:break
        for _ in range(3):
            for i,t in zip(active,draw(active,[d.ID['A:'+str(j)] for j in range(16)])):p[i][-1].append(int(d.VOCAB[t][2:]))
    return [d.validate_program(pr,'finance') for pr in p]

def probe(steps=3):
    import meduza as m, daedalus16 as d
    torch.set_num_threads(4)
    info={'torch':str(torch.__version__),'cuda_build':torch.version.cuda,'cuda_available':torch.cuda.is_available()}
    print(json.dumps(info),flush=True)
    gpu=device()
    if gpu.type=='cuda':
        free,total=torch.cuda.mem_get_info();print(json.dumps({'gpu':torch.cuda.get_device_name(0),'capability':torch.cuda.get_device_capability(0),'compiled_architectures':torch.cuda.get_arch_list(),'free_mib':round(free/2**20),'total_mib':round(total/2**20)}),flush=True)
    results={}
    for name,ctor,bs,length,vocab in [('MEDUZA',m.Meduza,16,m.CONTEXT-1,len(m.VOCAB)),('DAEDALUS-16M',lambda:d.Brain('16m'),8,d.CTX,len(d.VOCAB))]:
        results[name]={}
        for dev in ([torch.device('cpu'),gpu] if gpu.type=='cuda' else [gpu]):
            torch.manual_seed(10201);net=ctor().to(dev);net.train();opt=torch.optim.AdamW(net.parameters(),lr=1e-4,foreach=False);x=torch.randint(vocab,(bs,length),device=dev);y=torch.randint(vocab,(bs,length),device=dev)
            def step():
                opt.zero_grad(set_to_none=True);l=torch.nn.functional.cross_entropy(net(x).reshape(-1,vocab),y.reshape(-1));l.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();return float(l.detach())
            if dev.type=='cuda':torch.cuda.reset_peak_memory_stats()
            loss=step();t=time.perf_counter()
            for _ in range(steps):loss=step()
            if dev.type=='cuda':torch.cuda.synchronize()
            dt=time.perf_counter()-t
            if not __import__('math').isfinite(loss):raise RuntimeError('loss não finita')
            res={'batch':bs,'sequence_length':length,'seconds_per_step':dt/steps,'examples_per_second':bs*steps/dt,'peak_allocated_mib':round(torch.cuda.max_memory_allocated()/2**20) if dev.type=='cuda' else None}
            results[name][dev.type]=res;print(name,dev,json.dumps(res),flush=True)
            del net,opt,x,y;gc.collect()
            if dev.type=='cuda':torch.cuda.empty_cache()
        if 'cuda' in results[name]:print(name,'SPEEDUP_TREINO',round(results[name]['cuda']['examples_per_second']/results[name]['cpu']['examples_per_second'],2),flush=True)
    print('PROBE APROVADO',json.dumps(results),flush=True)
    return results

if __name__=='__main__':probe()
