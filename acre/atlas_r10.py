"""ATLAS R10: public-data provenance and bounded local acquisition. No trades or invented prices."""
from pathlib import Path
import argparse,csv,datetime as dt,hashlib,json,math,os
import acre_st039_market_r2 as market
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'data/btcusdt.csv'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def write(p,obj):
    p=Path(p);t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n');os.replace(t,p)

def checked(path):
    path=Path(path);m=json.loads(path.with_suffix('.manifest.json').read_text());h=sha(path)
    if h!=m['csv_sha256']:raise ValueError('CSV hash mismatch: '+str(path))
    rows=market.read_csv(path)
    return rows,{'sha256':h,'rows':len(rows),'start':str(rows[0][0]),'end':str(rows[-1][0]),'manifest_sha256':sha(path.with_suffix('.manifest.json')),'source':m.get('source'),'archive_records':len(m.get('archives',[]))}

def inventory(base=BASE,atlas=None):
    _,rec=checked(base);r={'version':'atlas/1','base':rec,'data_status':{'spot_daily':'available','mark_daily':'available','funding_daily_sum':'available','options_quotes':'missing','spot_hourly':'not_acquired','perpetual_hourly':'not_acquired','index_hourly':'not_acquired','macro':'not_acquired','orderbook':'not_acquired','open_interest':'not_acquired'},'usage':'Daily paper simulator only. Historical options remain proxies; funding is summed daily. No actual option backtest.','development_end':'2023-12-31','historical_reused_reserve':'2024–2025','new_period':'2026, subject to acquisition; publicly known history, not prospective'}
    if atlas and (Path(atlas)/'btcusdt_extended.csv').is_file():
        _,r['extended']=checked(Path(atlas)/'btcusdt_extended.csv')
    if atlas and (Path(atlas)/'imports.json').exists():r['external_catalog']=json.loads((Path(atlas)/'imports.json').read_text())
    return r

def merge(base,extension,out):
    # Extension shorter than the historical warm-up: validate full join with original strict reader.
    base=Path(base);extension=Path(extension);out=Path(out);rows,old=checked(base)
    m=json.loads(extension.with_suffix('.manifest.json').read_text());assert sha(extension)==m['csv_sha256'],'extension hash'
    with extension.open(newline='') as f:
        reader=csv.reader(f);assert next(reader)==list(market.COLUMNS);extra=list(reader)
    if not extra or dt.date.fromisoformat(extra[0][0])!=rows[-1][0]+dt.timedelta(days=1):raise ValueError('extension gap or overlap')
    tmp=out.with_suffix('.tmp');
    if out.exists() or out.with_suffix('.manifest.json').exists():raise FileExistsError(out)
    with base.open(newline='') as f,tmp.open('w',newline='') as g:
        w=csv.writer(g);w.writerows(csv.reader(f));w.writerows(extra)
    rr=market.read_csv(tmp);assert len(rr)==len(rows)+len(extra)
    meta={'source':market.BASE,'csv_sha256':sha(tmp),'start':str(rr[0][0]),'end':str(rr[-1][0]),'archives':json.loads(base.with_suffix('.manifest.json').read_text()).get('archives',[])+m.get('archives',[]),'parent':old,'extension_sha256':m['csv_sha256'],'funding':'sum UTC daily; simulator approximation','no_interpolation':True}
    os.replace(tmp,out);write(out.with_suffix('.manifest.json'),meta);return meta

def acquire(atlas,last):
    # Reuse historical downloader and its verified recovery paths. Its >=400-day validation
    # requires full range; never overwrite the original baseline. A failed download is not a dataset.
    atlas=Path(atlas);out=atlas/'btcusdt_extended.csv'
    if out.exists() or out.with_suffix('.manifest.json').exists():raise FileExistsError('Extended dataset already exists; archive it manually first.')
    today=dt.date.today();end=dt.date.fromisoformat(last+'-01')
    if not dt.date(2026,1,1)<=end<today.replace(day=1):raise ValueError('Choose completed months >= 2026-01.')
    market.download(out,'2021-01',last,workers=3)
    new,rec=checked(out);old,_=checked(BASE)
    # The downloaded history may be revised by the provider. Report rather than silently treating as same data.
    overlap=sum(a!=b for a,b in zip(new[:len(old)],old));r={'status':'verified','dataset':rec,'overlap_rows_changed':overlap,'original_preserved':True}
    write(atlas/'acquisition.json',r);return r

def catalog(atlas,path,kind,source):
    # Only catalog, no trust inference; options import needs schema/venue-specific simulation adapter.
    p=Path(path);assert p.is_file() and p.resolve()==p,'file must be regular and canonical';assert kind in ('options','futures','study','macro','microstructure','other')
    if not source.strip():raise ValueError('source required')
    record={'kind':kind,'source_asserted_by_user':source,'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'status':'catalogued_not_integrated'}
    f=Path(atlas)/'imports.json';rows=json.loads(f.read_text()) if f.exists() else []
    if not any(r['sha256']==record['sha256'] for r in rows):rows.append(record)
    write(f,rows);return record

def main():
    from metis_storage import confined,require_mount,MOUNT
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['inventory','acquire','catalog']);p.add_argument('--last',default='2026-11');p.add_argument('--file',type=Path);p.add_argument('--kind',default='study');p.add_argument('--source',default='');a=p.parse_args();require_mount(10);atlas=confined(ROOT/'treinamento/atlas');atlas.mkdir(parents=True,exist_ok=True)
    if a.mode=='inventory':r=inventory(BASE,atlas);write(atlas/'inventory.json',r)
    elif a.mode=='acquire':r=acquire(atlas,a.last)
    else:
        if a.file is None:raise SystemExit('--file required')
        f=a.file.resolve(strict=True)
        if not f.is_relative_to(MOUNT) or f.stat().st_dev!=require_mount(0):raise SystemExit('Arquivo de origem deve estar no Sherlock')
        r=catalog(atlas,f,a.kind,a.source)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
