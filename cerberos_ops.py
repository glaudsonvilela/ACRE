"""Operational guards for CERBEROS/2. No new scientific objectives or API calls."""
from pathlib import Path
import json, os, time, shutil, traceback, resource


def contribution_payload(evidence, scope, tick, key, raw_share, credits):
    """Separate the lab namespace from the scientific scope of the attribution.
    Never overwrite one with the other, or forward tick twice to the journal."""
    if not isinstance(evidence, dict) or 'scope' not in evidence:
        raise ValueError('retro contribution evidence scope required')
    reserved={'tick','credit_key','raw_share','credits','kind','event','context','evidence_scope'}
    if reserved.intersection(evidence):raise ValueError('retro contribution reserved evidence key')
    out=dict(evidence);out['evidence_scope']=out.pop('scope')
    return dict(out,scope=scope,tick=tick,credit_key=key,raw_share=raw_share,credits=credits)


def cache_bounds(old):
    # Resident models only. All identities, states, snapshots and training remain available.
    # Caps intentionally leave headroom on the user's ~14 GiB machine.
    return min(old[0],24),min(old[1],32)


def resources(folder):
    mem={};vm={};proc={}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            k,v=line.split(':',1);mem[k]=int(v.split()[0])*1024
    except (OSError,ValueError,IndexError):pass
    try:
        for line in Path('/proc/vmstat').read_text().splitlines():
            k,v=line.split();vm[k]=int(v)
    except (OSError,ValueError):pass
    try:
        for line in Path('/proc/self/status').read_text().splitlines():
            k,v=line.split(':',1)
            if k in ('VmRSS','VmHWM','VmSwap'):proc[k]=int(v.split()[0])*1024
    except (OSError,ValueError,IndexError):pass
    return {'ram_available':mem.get('MemAvailable',0),'ram_total':mem.get('MemTotal',0),
            'swap_total':mem.get('SwapTotal',0),'swap_used':max(0,mem.get('SwapTotal',0)-mem.get('SwapFree',0)),
            'swap_in_pages':vm.get('pswpin',0),'swap_out_pages':vm.get('pswpout',0),
            'process_rss':proc.get('VmRSS',0),'process_peak_rss':proc.get('VmHWM',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),
            'process_swap':proc.get('VmSwap',0),'disk_free':shutil.disk_usage(folder).free}


def durable_json(path,obj):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,allow_nan=False,separators=(',',':'));f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)


def recovery_snapshot(w,stage,force=False):
    """A bounded, honest diagnostic snapshot, not a resumable world or a final report."""
    if not getattr(w,'metis_g2',None):return
    now=time.monotonic()
    if not force and now-w._last_recovery<60:return
    w._last_recovery=now
    folder=w.folder
    # Flush durable logs while the registry and journals are still open.
    w.flush_runtime()
    row={'schema':'cerberos-recovery/2','stage':stage,'partial':True,'tick':w.tick,'population':len(w.ants),
         'elapsed_s':max(0.,now-w.api_started_at),'resources':resources(folder),'stats':dict(w.stats),
         'finance':dict(w.finlab.count),'api':{'calls':w.api_attempts,'valid':w.api_valid,'tokens':w.api_tokens,
         'errors':dict(w.api_error_counts),'active':w.oracle_active,'quota':list(w.api_quota()),'pending':len(w.pending_jobs),'queued':len(w.api_queue)},
         'budget':w.budget.json(),'cerberos_counts':dict(w.metis_g2.social_counts),
         'agora':dict(w.r7.stats) if w.r7 else {},'journal_seq':w.journal.seq,'journal_head':w.journal.tail,
         'registry_head':w.finlab.registry.head(),'timings':dict(w.profile)}
    durable_json(folder/'recovery_latest.json',row)
    with (folder/'cerberos_resources.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n');f.flush()


def cleanup_error(w):
    """Run each cleanup at most once; never mask the primary exception.
    Keep already recorded evidence, do not certify incomplete work as completed."""
    if w._closed or w._cleanup_done:return
    w._cleanup_done=True
    def attempt(name,fn):
        try:fn()
        except BaseException:
            try:
                with (w.folder/'cleanup_errors.txt').open('a',encoding='utf-8') as f:f.write(name+'\n'+traceback.format_exc()+'\n')
            except OSError:pass
    attempt('snapshot_error',lambda:w.recovery_snapshot('error',True))
    attempt('finish_api',w.finish_api)
    if w.metis_g2:attempt('cerberos_checkpoint',w.metis_g2.checkpoint)
    attempt('flush_runtime',w.flush_runtime)
    attempt('close_banks',w.close_banks)
    if w.r7:attempt('agora_close',w.r7.close)
    if w.logos:attempt('logos_close',w.logos.close)
    attempt('journal_close',w.journal.close)
    attempt('registry_close',w.finlab.registry.close)
    w._closed=True
