"""Ensaio sem rede. Um relógio por braço, mesma observação inicial e mesma semente."""
import json,sys,time
from pathlib import Path
from colonia import Colony,save
from verificar import tape_local, verify
from mentes import Minds
def run(out,arm,tape,ticks,minds,pop=100,frames_out=False):
    now=time.monotonic()
    out=Path(out)
    e=Colony(out,tape['specs'],tape['frames'],tape['chronos']['session_id'],arm=arm,pop=pop,minds=minds)
    for k in ticks:
        e.step(k,(e.frames[k]['available']-e.frames[ticks[0]]['available'])/1000)
        if frames_out:
            from painel import snapshot
            save(out/'quadro.json',snapshot(e,'running'))
    last=len(e.frames)-1 if len(ticks)==149 else ticks[-1]
    report=e.close(last)
    report['audit']=verify(out,tape,report);report['elapsed']=round(time.monotonic()-now,2)
    report['mode']='replay';report['source']='quadros públicos gravados, sem conexão, sem ATLAS externo e sem fork'
    save(out/'relatorio.json',report)
    if frames_out:save(out/'quadro.json',snapshot(e,'complete'))
    print(arm,report['elapsed'],report['audit'],report['counts'],report['api'],report['markets'],flush=True)
    return report
def batch(out,arms,snap=False):
    tape,ticks=tape_local();m=Minds()
    return [run(Path(out)/arm,arm,tape,ticks,m,frames_out=snap) for arm in arms]
if __name__=='__main__':batch(sys.argv[1],sys.argv[2:] or ['full'])
