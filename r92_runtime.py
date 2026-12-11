"""Bounded resources for R9.2. No scientific rewards or labels are defined here."""
from pathlib import Path
import time
GIB=1024**3
MODEL_BYTES= (9307239+2230336)*4

def available_memory():
    d=dict(line.split(":",1) for line in Path('/proc/meminfo').read_text().splitlines())
    avail=int(d['MemAvailable'].split()[0])*1024
    try:
        cg=Path('/sys/fs/cgroup');lim=(cg/'memory.max').read_text().strip()
        if lim!='max':
            cur=int((cg/'memory.current').read_text());stat=dict(line.split() for line in (cg/'memory.stat').read_text().splitlines())
            # File cache is reclaimable; never credit anonymous RSS.
            head=max(0,int(lim)-cur+int(stat.get('inactive_file',0)))
            avail=min(avail,head)
    except (OSError,ValueError,KeyError):pass
    return avail

def cache_plan(pop,avail=None):
    # Both model banks share one conservative working-set budget.
    if avail is None:avail=available_memory()
    count=max(16,min(120,int(pop),int(max(0,min(5*GIB,avail-2*GIB))/MODEL_BYTES)))
    return max(4,count),max(4,min(120,max(32,count)))
