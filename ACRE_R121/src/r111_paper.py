"""R111 paper laboratory: explicit snapshot execution, native-currency Decimal accounting.
Independent experimental accounts, IOC only. No credentials or network access here.
This is NOT the exchange matching/liquidation engine. Missing settlement invalidates a trial.
"""
from decimal import Decimal, localcontext, ROUND_DOWN, ROUND_CEILING
from pathlib import Path
from r111_wallet import amount as wallet_amount, INITIAL
import hashlib,json,copy
from funding import verify_transition
from tecnica116 import TOKENS
class Observation(dict):pass
D=Decimal
VERSION='r111-paper/2'
PRODUCTS=('spot','um','cm')
FEE={'spot':D('.001'),'um':D('.0006'),'cm':D('.0006')}
IM=D('.5'); MM=D('.01'); UNIT=D('.00000001'); ZERO=D(0)
BROKER_FIDELITY={'execution':'independent IOC episodes; top 20 observed levels','persistent_wallets':False,'shared_liquidity':False,'passive_queue':False,'fee_proxy':True,'margin_proxy':True,'exact_funding':False,'exact_liquidation':False,'training_authorized':False}
FEATURES=('momentum1','momentum5','spread','basis','funding','volatility','trade_imbalance','volume_rate')
MAX_GAP_MS=30000

def need(ok,msg):
    if not ok:raise ValueError(msg)
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(o):return hashlib.sha256(canonical(o).encode()).hexdigest()
def dec(x,positive=False):
    need(type(x) in (str,int,Decimal),'decimal string/int required; floats rejected')
    need(len(str(x))<=80,'decimal too long')
    try:v=D(x)
    except ArithmeticError:raise ValueError('invalid decimal') from None
    need(v.is_finite() and -24<=v.as_tuple().exponent<=18 and v.copy_abs()<=D('1e18') and (not positive or v>0),'decimal domain')
    return v

def text(x):return format(x,'f')
def floorq(x,step):return (x/step).to_integral_value(rounding=ROUND_DOWN)*step
def ceilq(x,step=UNIT):return (x/step).to_integral_value(rounding=ROUND_CEILING)*step

def validate_spec(m):
    need(set(m)=={'market','symbol','base','quote','margin','step','min_qty','max_qty','min_notional','contract_size','tick'},'instrument schema')
    p=m['market'];need(p in PRODUCTS,'market');need((m['symbol'],m['base'],m['quote'],m['margin'])=={'spot':('BTCUSDT','BTC','USDT','USDT'),'um':('BTCUSDT','BTC','USDT','USDT'),'cm':('BTCUSD_PERP','BTC','USD','BTC')}[p],'unsupported contract')
    for k in ('step','min_qty','max_qty','contract_size','tick'):dec(m[k],True)
    need(dec(m['max_qty'])>=dec(m['min_qty']) and dec(m['min_notional'])>=0,'size bounds')
    if p!='cm':need(dec(m['contract_size'])==1,'linear units')
    else:need(dec(m['step'])>=1 and dec(m['step'])==dec(m['step']).to_integral_value(),'inverse contracts integer')
    return m

def validate_frame(frame,specs,previous=None):
    need(type(frame['seq']) is int and frame['seq']>=0 and type(frame['available']) is int and frame['available']>0,'frame time')
    need(set(frame['quotes'])==set(PRODUCTS),'incomplete snapshot')
    for p,q in frame['quotes'].items():
        m=specs[p];need(q['status']=='TRADING','venue closed')
        need(type(q['received']) is int and 0<=frame['available']-q['received']<=10000,'stale snapshot')
        if q.get('source')=='binance-public-websocket':
            need(type(q.get('event_time')) is int and 0<=frame['available']-q['event_time']<=10000,'stale websocket depth event')
            need(type(q.get('trade_count')) is int and q['trade_count']>=0,'trade count')
            dec(q.get('buy_volume','0'));dec(q.get('sell_volume','0'))
        need(type(q['requested']) is int and 0<=q['received']-q['requested']<=10000,'request latency')
        need(type(q['update_id']) is int and q['update_id']>=0,'depth identity')
        for side in ('bids','asks'):
            a=q[side];need(isinstance(a,list) and 0<len(a)<=20,'depth count')
            vals=[]
            for row in a:
                need(isinstance(row,list) and len(row)==2,'depth shape');price,qty=map(lambda x:dec(x,True),row);need(price%dec(m['tick'])==0,'price tick');vals.append(price)
            need(len(set(vals))==len(vals) and vals==sorted(vals,reverse=side=='bids'),'depth order')
        need(dec(q['bids'][0][0])<dec(q['asks'][0][0]),'crossed book')
        if p!='spot':
            dec(q['mark'],True);dec(q['funding']);need(abs(dec(q['funding']))<=D('.1'),'funding domain')
            need(type(q['mark_time']) is int and 0<=frame['available']-q['mark_time']<=10000,'mark time')
        verify_transition(p,q,previous['quotes'][p] if previous else None,frame['available'])
    return frame

def validate_tape(tape):
    need(tape['version']==VERSION and type(tape['fixture']) is bool and tape['source'] in ('diagnostic','binance-public-rest','binance-public-websocket'),'tape identity')
    need(tape['fixture']==(tape['source']=='diagnostic'),'fixture identity')
    if tape['source']=='binance-public-websocket':
        cap=tape.get('capture',{});need(cap.get('mode')=='websocket-diff-depth' and cap.get('gaps')==0 and cap.get('reconnects')==0,'websocket capture not continuous')
        need(set(cap.get('feeds',{}))==set(PRODUCTS),'websocket feeds missing')
        for p,feed in cap['feeds'].items():need(feed.get('synced') and feed.get('gaps')==0 and feed.get('depth_events',0)>0,'websocket book not synchronized: '+p)
        journals=cap.get('event_journals',{});need(set(journals)==set(PRODUCTS),'websocket raw event journals missing')
        for p,j in journals.items():need(Path(j.get('file','')).name==j.get('file') and len(j.get('sha256',''))==64 and j.get('events',0)>0,'websocket journal manifest: '+p)
    if not tape['fixture']:
        need(set(tape.get('source_start',{}))==set(PRODUCTS) and set(tape.get('source_end',{}))==set(PRODUCTS),'capture metadata missing')
    need(set(tape['specs'])==set(PRODUCTS),'instrument inventory')
    for p,m in tape['specs'].items():need(m['market']==p,'market binding');validate_spec(m)
    frames=tape['frames'];need(isinstance(frames,list) and 8<=len(frames)<=15000,'tape size')
    for i,f in enumerate(frames):
        validate_frame(f,tape['specs'],frames[i-1] if i else None);need(f['seq']==i,'sequence')
        if tape['source']=='binance-public-websocket':need(all(q.get('source')=='binance-public-websocket' for q in f['quotes'].values()),'mixed websocket/non-websocket frame')
        if i:need(0<f['available']-frames[i-1]['available']<=MAX_GAP_MS,'gap or time reversal')
        if i:
            for p in PRODUCTS:
                q=f['quotes'][p];old=frames[i-1]['quotes'][p];need(q['update_id']>=old['update_id'],'book rollback')
                if q['update_id']==old['update_id']:need(q['bids']==old['bids'] and q['asks']==old['asks'],'same update ID changed depth')
                if q.get('source')=='binance-public-websocket':
                    need(q['trade_count']>=old.get('trade_count',0),'trade count rollback')
                    need(dec(q['buy_volume'])>=dec(old.get('buy_volume','0')) and dec(q['sell_volume'])>=dec(old.get('sell_volume','0')),'trade volume rollback')
    need(tape['commitment']==digest({k:v for k,v in tape.items() if k!='commitment'}),'tape hash')
    return tape

def load_tape(path):
    p=Path(path);need(p.is_file() and p.stat().st_size<=64*1024**2,'tape file bound');return validate_tape(json.loads(p.read_text(),parse_float=D))

def mid(q):return (dec(q['bids'][0][0])+dec(q['asks'][0][0]))/2

def value(m,q,price):
    return abs(q)*dec(m['contract_size'])/price if m['market']=='cm' else abs(q)*price

def pnl(m,signed_q,entry,exit):
    return signed_q*dec(m['contract_size'])*(1/entry-1/exit) if m['market']=='cm' else signed_q*(exit-entry)

class Account:
    """One product, one isolated position. No cross margin, lending or fabricated liquidity."""
    def __init__(self,m,initial=None):
        self.fee_rate=FEE[m["market"]];self.im_rate=IM;self.mm_rate=MM;self.m=validate_spec(m);self.product=m['market'];self.initial=wallet_amount(INITIAL[self.product] if initial is None else initial);need(self.initial>0,'empty wallet');self.cash=self.initial;self.qty=ZERO;self.entry=ZERO;self.margin=ZERO;self.fees=ZERO;self.realized=ZERO;self.funding=ZERO;self.fills=[];self.clock=-1;self.book=None;self.frame=None;self.valid=True;self.reason=None;self.next_funding=None;self.last_book_id=None
    def reject(self,why):self.valid=False;self.reason=why;raise ValueError(why)
    def equity(self,mark):
        if self.product=='spot':return self.cash+self.qty*mark
        return self.cash+self.margin+(pnl(self.m,self.qty,self.entry,mark) if self.qty else ZERO)
    def check(self):
        need(self.cash>=0 and self.margin>=0 and all(x.is_finite() for x in (self.cash,self.qty,self.margin,self.fees,self.realized,self.funding)),'account invariant')
        if self.product=='spot':need(self.qty>=0 and self.margin==0,'spot short prohibited')
        else:need(bool(self.qty)==bool(self.margin),'isolated balance invariant')
        expected=self.initial+self.realized-self.fees+self.funding
        if not self.qty:need(abs(self.cash-expected)<=D('1e-38'),'flat cash conservation')
        elif self.product!='spot':need(abs(self.cash+self.margin-expected)<=D('1e-38'),'margin conservation')
        else:need(abs(self.cash+self.qty*self.entry-expected)<=D('1e-38'),'spot cost basis conservation')
    def apply(self,frame):
        need(self.valid,'invalid account');t=frame['available'];need(t>self.clock,'time reversal or duplicate frame');q=frame['quotes'][self.product]
        if self.clock>=0 and t-self.clock>MAX_GAP_MS:self.reject('unobserved market gap')
        if self.product!='spot' and self.qty and self.next_funding is not None and t>=self.next_funding:self.reject('funding crossing without exact settlement observation')
        # Do not replenish depth if the exchange reports the same update ID.
        if self.last_book_id!=q['update_id']:self.book={k:[[dec(p,True),dec(n,True)] for p,n in q[k]] for k in ('bids','asks')};self.last_book_id=q['update_id']
        self.clock=t;self.frame=frame
        if self.product!='spot':
            # Never let an updated schedule hide a possible unobserved settlement.
            observed=q['next_funding']
            self.next_funding=min(self.next_funding,observed) if self.qty and self.next_funding is not None else observed
            if self.qty and t>=self.next_funding:self.reject('funding crossing without exact settlement observation')
            mark=dec(q['mark'],True)
            if self.qty and self.margin+pnl(self.m,self.qty,self.entry,mark)<=value(self.m,self.qty,mark)*self.mm_rate:self.reject('observed maintenance breach: exact liquidation not modeled')
        self.check()
    def order(self,side,quantity,close=False,limit=None):
        need(self.valid and self.book is not None and side in ('buy','sell'),'order unavailable');m=self.m;step=dec(m['step']);q=dec(quantity,True);need(q%step==0 and dec(m['min_qty'])<=q<=dec(m['max_qty']),'quantity filter');sgn=D(1) if side=='buy' else D(-1)
        if limit is not None:limit=dec(limit,True);need(limit%dec(m['tick'])==0,'limit tick')
        if close:need(self.qty*sgn<0 and q<=abs(self.qty),'reduce only')
        else:need(not self.qty and (self.product!='spot' or side=='buy'),'flat before new position; no spot short')
        if self.product!='spot' and not close:need(self.next_funding>self.clock+10000,'too close to funding')
        levels=self.book['asks' if side=='buy' else 'bids'];plan=[];left=q
        for k,(price,avail) in enumerate(levels):
            if limit is not None and (price>limit if side=='buy' else price<limit):break
            take=floorq(min(left,avail),step)
            if take>0:plan.append((k,take,price));left-=take
            if left==0:break
        filled=q-left
        if not filled:return {'filled':'0','unfilled':text(q),'reason':'no depth'}
        native=sum((value(m,n,p) for _,n,p in plan),ZERO);notional=filled*dec(m['contract_size']) if self.product=='cm' else native
        if filled<dec(m['min_qty']) or notional<dec(m['min_notional']):return {'filled':'0','unfilled':text(q),'reason':'min filter'}
        fee=sum((ceilq(value(m,n,p)*self.fee_rate) for _,n,p in plan),ZERO)
        average=filled*dec(m['contract_size'])/native if self.product=='cm' else native/filled
        # Work on copies first. A rejected order must not consume cash or depth.
        cash,qty,entry,margin,realized=self.cash,self.qty,self.entry,self.margin,self.realized
        if close:
            if self.product=='spot':r=native-filled*entry;cash+=native-fee
            else:
                r=pnl(m,-sgn*filled,entry,average);released=margin*filled/abs(qty);cash+=released+r-fee;margin-=released
                if released+r-fee<0 or cash<0:self.reject('isolated close deficit; exact settlement unavailable')
            realized+=r;qty+=sgn*filled
            if not qty:entry=ZERO;margin=ZERO
        else:
            deposit=native if self.product=='spot' else ceilq(native*self.im_rate)
            if cash<deposit+fee:return {'filled':'0','unfilled':text(q),'reason':'insufficient cash'}
            cash-=deposit+fee;qty=sgn*filled;entry=average;margin=ZERO if self.product=='spot' else deposit
        self.cash,self.qty,self.entry,self.margin,self.realized=cash,qty,entry,margin,realized;self.fees+=fee
        for k,n,p in plan:levels[k][1]-=n
        rec={'seq':self.frame['seq'],'available':self.clock,'update_id':self.last_book_id,'side':side,'reduce_only':close,'requested':text(q),'filled':text(filled),'unfilled':text(left),'price':text(average),'fee':text(fee),'margin_currency':m['margin'],'levels':[[text(n),text(p)] for _,n,p in plan]};self.fills.append(rec);self.check()
        if self.product!='spot' and self.qty:
            mark=dec(self.frame['quotes'][self.product]['mark'],True)
            if self.margin+pnl(m,self.qty,self.entry,mark)<=value(m,self.qty,mark)*self.mm_rate:self.reject('observed maintenance breach after fill')
        return rec
    def snapshot(self):return {k:text(getattr(self,k)) for k in ('initial','cash','qty','entry','margin','fees','realized','funding')}

# Bounded expression language, exact Decimal for signals. No eval(), Python or network.
OPS={'add':2,'sub':2,'mul':2,'div':2,'min':2,'max':2,'gt':2,'lt':2,'neg':1,'abs':1,'if':3}
def check_expr(expr,depth=0,count=None):
    if count is None:count=[0]
    count[0]+=1;need(depth<=6 and count[0]<=63,'expression bound')
    if isinstance(expr,list):
        need(bool(expr) and type(expr[0]) is str and expr[0] in OPS and len(expr)==OPS[expr[0]]+1,'expression syntax')
        for a in expr[1:]:check_expr(a,depth+1,count)
    elif isinstance(expr,str) and (expr in FEATURES or expr in TOKENS):pass
    else:need(abs(dec(expr))<=10,'constant bound')
    return expr

def evaluate(e,x):
    if not isinstance(e,list):
        if isinstance(e,str) and e in TOKENS:
            need(e in getattr(x,'fx',{}),'indicador indisponível')
            return x.fx[e]
        if isinstance(e,str) and e in FEATURES:
            need(e in x,'feature unavailable for this instrument');return x[e]
        return dec(e)
    op=e[0];a=e[1:]
    if op=='if':return evaluate(a[1] if evaluate(a[0],x)>0 else a[2],x)
    u=evaluate(a[0],x);v=evaluate(a[1],x) if len(a)==2 else ZERO
    if op=='div':need(v!=0,'division by zero');z=u/v
    else:z={'add':lambda:u+v,'sub':lambda:u-v,'mul':lambda:u*v,'min':lambda:min(u,v),'max':lambda:max(u,v),'gt':lambda:D(int(u>v)),'lt':lambda:D(int(u<v)),'neg':lambda:-u,'abs':lambda:abs(u)}[op]()
    need(z.is_finite() and abs(z)<=D('1e12'),'signal overflow');return z

def policy(p):
    if isinstance(p,dict) and 'version' in p:
        from r1115_execution import validate
        return validate(p)
    need(isinstance(p,dict) and set(p)=={'market','signal','hold'},'policy schema');need(p['market'] in PRODUCTS and type(p['hold']) is int and 1<=p['hold']<=12,'policy domain');check_expr(p['signal']);need(p['market']=='um' or '"basis"' not in canonical(p['signal']),'basis is available only in USD-M; COIN-M requires USD/USDT conversion');return copy.deepcopy(p)

def features(frames,i,p,specs=None):
    q=frames[i]['quotes'][p];m=mid(q);a=mid(frames[i-1]['quotes'][p]);b=mid(frames[max(0,i-5)]['quotes'][p]);spot=mid(frames[i]['quotes']['spot']);changes=[abs(mid(frames[k]['quotes'][p])/mid(frames[k-1]['quotes'][p])-1) for k in range(max(1,i-4),i+1)]
    out={'momentum1':m/a-1,'momentum5':m/b-1,'spread':(dec(q['asks'][0][0])-dec(q['bids'][0][0]))/m,'funding':dec(q.get('funding','0')),'volatility':sum(changes,ZERO)/len(changes),'trade_imbalance':ZERO,'volume_rate':ZERO}
    if p=='um':out['basis']=m/spot-1
    if 'trade_count' in q and 'trade_count' in frames[i-1]['quotes'][p]:
        prev=frames[i-1]['quotes'][p];buy=dec(q.get('buy_volume','0'))-dec(prev.get('buy_volume','0'));sell=dec(q.get('sell_volume','0'))-dec(prev.get('sell_volume','0'));total=buy+sell
        need(buy>=0 and sell>=0,'trade volume reset/gap')
        if total>0:out['trade_imbalance']=(buy-sell)/total
        if p=='cm' and specs is not None:
            total=total*dec(specs[p]['contract_size'])/m
        dt=D(q['received']-prev['received'])/D(1000)
        if dt>0:out['volume_rate']=total/dt
    if hasattr(frames,'snapshot'):
        out=Observation(out);out.fx=frames.snapshot.get((i,p),{})
    return out

def trial(specs,frames,start,p,initial=None):
    """Decision at start, entry at start+1, exit at start+1+hold. No future signal data."""
    p=policy(p);need("version" not in p,"use versioned replay");m=specs[p['market']];end=start+1+p['hold'];need(5<=start and end<len(frames),'incomplete forward window')
    with localcontext() as c:
        c.prec=50
        a=Account(m,initial);side=None
        try:
            x=features(frames,start,p['market'],specs);sig=evaluate(p['signal'],x);side='buy' if sig>0 else 'sell' if sig<0 and p['market']!='spot' else None
            mark=mid(frames[start]['quotes'][p['market']]);a.apply(frames[start+1]);q=floorq(D('100')/(dec(m['contract_size']) if p['market']=='cm' else mark),dec(m['step']))
            if side and q>=dec(m['min_qty']):a.order(side,q)
            for k in range(start+2,end+1):a.apply(frames[k])
            if a.qty:a.order('sell' if a.qty>0 else 'buy',abs(a.qty),True)
            need(not a.qty,'exit incomplete')
            a.check();return {'valid':True,'policy':p,'start':start,'end':end,'signal':text(sig),'account':a.snapshot(),'fills':a.fills,'return_native':text(a.cash/a.initial-1),'teaching_eligible':False,'scope':'paper IOC snapshot; native settlement currency; no neural labels'}
        except (ValueError,ArithmeticError) as e:
            return {'valid':False,'policy':p,'start':start,'end':end,'reason':str(e),'fills':a.fills,'teaching_eligible':False,'scope':'invalid episode, no reward or neural label'}

def fixture(n=240):
    specs={p:{'market':p,'symbol':'BTCUSD_PERP' if p=='cm' else 'BTCUSDT','base':'BTC','quote':'USD' if p=='cm' else 'USDT','margin':'BTC' if p=='cm' else 'USDT','step':'1' if p=='cm' else '0.0001','min_qty':'1' if p=='cm' else '0.0001','max_qty':'1000','min_notional':'0' if p=='cm' else '5','contract_size':'100' if p=='cm' else '1','tick':'0.1'} for p in PRODUCTS};frames=[]
    for i in range(n):
        t=1800000000000+i*5000;v=D('80000')+D((i%40)-20)*10;quotes={}
        for j,p in enumerate(PRODUCTS):
            b=v+D(j*10);quotes[p]={'status':'TRADING','requested':t-100,'received':t,'update_id':i,'bids':[[text(b-D(k)/10),'10'] for k in range(5)],'asks':[[text(b+1+D(k)/10),'10'] for k in range(5)]}
            if p!='spot':quotes[p].update(mark=text(b+D('.5')),mark_time=t,funding='0.0001',next_funding=1800100000000)
        frames.append({'seq':i,'available':t,'quotes':quotes})
    out={'version':VERSION,'fixture':True,'source':'diagnostic','specs':specs,'frames':frames};out['commitment']=digest(out);return validate_tape(out)
