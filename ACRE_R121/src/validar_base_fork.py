#!/usr/bin/env python3
"""Local-only Base fork validation. Public RPC is read-only, private transactions
use an owned, disposable Anvil bound to localhost. No signing keys accepted.
Real contract execution requires the user's SSD, network and installed Anvil.
"""
from __future__ import annotations
import argparse, contextlib, fcntl, hashlib, json, os, re, signal, socket, subprocess, sys, time, uuid
from pathlib import Path

BASE=Path('/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040')
ROOT=Path(__file__).resolve().parent
ANVIL=Path('/mnt/sherlock-ssd/tools/foundry/bin/anvil')
OUT=BASE/'R112-DADOS/forks'
REMOTE='https://mainnet.base.org'
LOCAL='http://127.0.0.1:18545'
PORT=18545
CHAIN=31337
WETH='0x4200000000000000000000000000000000000006'
USDC='0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'
FACTORY='0x420DD381b31aEf6683db6B902084cB0FFECe40Da'
ROUTER='0xcF77a3Ba9A5CA399B7c97c74d54e5b1Beb874E43'
AAVE='0xA238Dd80C259a72e81d7e4664a9801593F98d1c5'
PROVIDER='0xe20fCBdBfFC4Dd138cE8b2E6FBb6CB49777ad64D'
DATA_PROVIDER='0x0F43731EB8d45A581f4a36DD74F5f358bc90C73A'
ATOKEN='0xD4a0e0b9149BCee3C920d2E00b5dE09138fd8bb7'
VDTOKEN='0x24e6e0795b3c7c71D965fCc4f371803d1c1DcA1E'
AMOUNT=10**16 # 0.01 WETH. All on-chain arithmetic is integer.
SOURCES={
    'base':'https://docs.base.org/base-chain/network-information',
    'aero_addresses':'https://github.com/aerodrome-finance/contracts/blob/main/README.md',
    'aero_router':'https://github.com/aerodrome-finance/contracts/blob/main/contracts/interfaces/IRouter.sol',
    'aero_factory':'https://github.com/aerodrome-finance/contracts/blob/main/contracts/interfaces/factories/IPoolFactory.sol',
    'aave_addresses':'https://github.com/aave-dao/aave-address-book/blob/main/src/AaveV3Base.sol',
    'aave_pool':'https://aave.com/docs/aave-v3/smart-contracts/pool',
    'aave_provider':'https://aave.com/docs/aave-v3/smart-contracts/view-contracts',
}

class ValidationError(RuntimeError):pass

def need(ok,msg):
    if not ok:raise ValidationError(msg)

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def write_new(p,x):
    # Do not replace a prior validated session or a user's active manifest.
    with p.open('x',encoding='utf-8') as f:
        json.dump(x,f,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
def hexint(x):
    need(type(x) is str and re.fullmatch(r'0x[0-9a-fA-F]+',x),'invalid RPC integer');return int(x,16)
def hashstr(x):
    s=x.hex() if hasattr(x,'hex') else str(x)
    s=s if s.startswith('0x') else '0x'+s
    need(re.fullmatch(r'0x[0-9a-fA-F]{64}',s) is not None,'invalid block hash');return s.lower()
def address(x):
    need(type(x) is str and re.fullmatch(r'0x[0-9a-fA-F]{40}',x) and int(x,16)!=0,'invalid/nonexistent address');return x

def rpc(url,method,params=()):
    # Never invoke a write method on the remote RPC. Anvil itself uses its
    # upstream for state reads, not for signing or broadcasting these txs.
    need(url in (REMOTE,LOCAL),'unexpected RPC endpoint')
    need(method in {'eth_chainId','eth_getBlockByNumber','web3_clientVersion'},'RPC method not permitted here')
    import requests
    with requests.Session() as s:
        s.trust_env=False
        with s.post(url,json={'jsonrpc':'2.0','id':1,'method':method,'params':list(params)},timeout=(6,18),allow_redirects=False,stream=True) as r:
            need(r.status_code==200,f'RPC HTTP {r.status_code}; no automatic retry or fallback')
            raw=bytearray()
            for chunk in r.iter_content(65536):
                raw.extend(chunk);need(len(raw)<=8*1024**2,'RPC response too large')
            obj=json.loads(raw)
            need(isinstance(obj,dict) and obj.get('id')==1 and 'error' not in obj and obj.get('result') is not None,'RPC refused or state unavailable: '+str(obj.get('error','missing result'))[:220]);return obj['result']

def get_pin():
    need(hexint(rpc(REMOTE,'eth_chainId'))==8453,'not Base mainnet')
    b=rpc(REMOTE,'eth_getBlockByNumber',('finalized',False))
    return {'upstream_chain_id':8453,'number':hexint(b['number']),'hash':hashstr(b['hash']),'timestamp':hexint(b['timestamp']),'tag':'finalized'}

def verify_pin(pin):
    need(pin['upstream_chain_id']==8453 and pin['number']>0,'invalid Base fork pin')
    need(hexint(rpc(REMOTE,'eth_chainId'))==8453,'upstream chain changed')
    b=rpc(REMOTE,'eth_getBlockByNumber',(hex(pin['number']),False))
    need(hashstr(b['hash'])==pin['hash'] and hexint(b['timestamp'])==pin['timestamp'],'upstream block mismatch')

def component(name,t,components=None):
    a={'name':name,'type':t}
    if components is not None:a['components']=components
    return a

def abi_fn(name,ins=(),outs=(),mutability='view'):
    def entries(xs):return [component('v'+str(i),x) if isinstance(x,str) else x for i,x in enumerate(xs)]
    return {'type':'function','name':name,'inputs':entries(ins),'outputs':entries(outs),'stateMutability':mutability}

ROUTE=component('routes','tuple[]',[component('from','address'),component('to','address'),component('stable','bool'),component('factory','address')])
ERC=[abi_fn('balanceOf',['address'],['uint256']),abi_fn('decimals',[],['uint8']),abi_fn('allowance',['address','address'],['uint256']),abi_fn('approve',['address','uint256'],['bool'],'nonpayable')]
WETH_ABI=ERC+[abi_fn('deposit',[],[],'payable')]
POOL_ABI=[abi_fn('getReserves',[],['uint256','uint256','uint256']),abi_fn('token0',[],['address']),abi_fn('token1',[],['address']),abi_fn('stable',[],['bool'])]
FACTORY_ABI=[abi_fn('getPool',['address','address','bool'],['address']),abi_fn('isPool',['address'],['bool']),abi_fn('isPaused',[],['bool'])]
ROUTER_ABI=[abi_fn('getAmountsOut',['uint256',ROUTE],['uint256[]']),abi_fn('swapExactTokensForTokens',['uint256','uint256',ROUTE,'address','uint256'],['uint256[]'],'nonpayable'),abi_fn('defaultFactory',[],['address'])]
AAVE_ABI=[abi_fn('supply',['address','uint256','address','uint16'],[],'nonpayable'),abi_fn('withdraw',['address','uint256','address'],['uint256'],'nonpayable')]
PROVIDER_ABI=[abi_fn('getPool',[],['address'])]
DATA_ABI=[abi_fn('getReserveTokensAddresses',['address'],['address','address','address'])]
ATOKEN_ABI=ERC+[abi_fn('UNDERLYING_ASSET_ADDRESS',[],['address']),abi_fn('scaledBalanceOf',['address'],['uint256'])]

@contextlib.contextmanager
def local_fork(pin,folder):
    need(ANVIL.is_file() and os.access(ANVIL,os.X_OK),'Anvil executable missing')
    # Refuse to touch any existing listener, including another Anvil.
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        try:sock.bind(('127.0.0.1',PORT))
        except OSError as e:raise ValidationError(f'port {PORT} occupied; no process killed') from e
    cmd=[str(ANVIL),'--host','127.0.0.1','--port',str(PORT),'--chain-id',str(CHAIN),'--fork-url',REMOTE,'--fork-block-number',str(pin['number']),'--accounts','1','--balance','10','--silent']
    # Do not include stdout/stderr in transferable reports (startup can display dev keys).
    # HOME/cache stay on Sherlock for this dedicated child.
    home=OUT/'anvil-home';home.mkdir(exist_ok=True,mode=0o700)
    with (folder/'anvil-local.stderr').open('xb') as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=log,env={**os.environ,'HOME':str(home)},start_new_session=True)
        try:
            stop=time.monotonic()+90
            while True:
                need(proc.poll() is None,'Anvil exited; inspect local anvil-local.stderr, do not upload keys')
                try:
                    if 'anvil' in str(rpc(LOCAL,'web3_clientVersion')).lower() and hexint(rpc(LOCAL,'eth_chainId'))==CHAIN:break
                except Exception:pass
                need(time.monotonic()<stop,'Anvil startup timeout')
                time.sleep(1)
            b=rpc(LOCAL,'eth_getBlockByNumber',(hex(pin['number']),False));need(hashstr(b['hash'])==pin['hash'],'local fork hash mismatch')
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=15)
                except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)

def local_web3():
    from web3 import Web3
    import requests
    session=requests.Session();session.trust_env=False
    w=Web3(Web3.HTTPProvider(LOCAL,session=session,request_kwargs={'timeout':15,'allow_redirects':False}))
    need(w.is_connected() and 'anvil' in w.client_version.lower() and w.eth.chain_id==CHAIN,'not the owned Anvil')
    return w

def discover(w,pin):
    checksum=w.to_checksum_address
    def contract(addr,abi):
        a=checksum(address(addr));need(len(w.eth.get_code(a))>1,'missing contract code '+a);return w.eth.contract(address=a,abi=abi)
    weth=contract(WETH,WETH_ABI);usdc=contract(USDC,ERC);factory=contract(FACTORY,FACTORY_ABI);router=contract(ROUTER,ROUTER_ABI);aave=contract(AAVE,AAVE_ABI);provider=contract(PROVIDER,PROVIDER_ABI);data=contract(DATA_PROVIDER,DATA_ABI)
    need(weth.functions.decimals().call()==18 and usdc.functions.decimals().call()==6,'token decimals mismatch')
    need(not factory.functions.isPaused().call() and router.functions.defaultFactory().call().lower()==FACTORY.lower(),'Aerodrome factory paused/mismatch')
    pool_addr=address(factory.get_function_by_signature('getPool(address,address,bool)')(checksum(WETH),checksum(USDC),False).call())
    pool=contract(pool_addr,POOL_ABI)
    need(factory.functions.isPool(checksum(pool_addr)).call() and not pool.functions.stable().call(),'not a volatile Aerodrome pool')
    need({pool.functions.token0().call().lower(),pool.functions.token1().call().lower()}=={WETH.lower(),USDC.lower()},'pool pair mismatch')
    reserves=pool.functions.getReserves().call();need(reserves[0]>0 and reserves[1]>0,'empty pool')
    need(provider.functions.getPool().call().lower()==AAVE.lower(),'Aave Pool changed; verify new addresses before retry')
    tokens=data.functions.getReserveTokensAddresses(checksum(WETH)).call()
    need(tokens[0].lower()==ATOKEN.lower() and tokens[2].lower()==VDTOKEN.lower(),'Aave token registry mismatch')
    atoken=contract(ATOKEN,ATOKEN_ABI);vdebt=contract(VDTOKEN,ERC)
    need(atoken.functions.UNDERLYING_ASSET_ADDRESS().call().lower()==WETH.lower() and atoken.functions.decimals().call()==18,'wrong aToken underlying/decimals')
    accounts=w.eth.accounts;need(len(accounts)==1,'unexpected account inventory')
    account=checksum(accounts[0]);need(w.eth.get_balance(account)>=10**18,'local test ETH unavailable')
    need(atoken.functions.balanceOf(account).call()==0 and vdebt.functions.balanceOf(account).call()==0,'demo account already has Aave positions; refuse biased probe')
    cs={'weth':(WETH,WETH_ABI),'usdc':(USDC,ERC),'aero_router':(ROUTER,ROUTER_ABI),'aero_pool':(pool_addr,POOL_ABI),'aave_pool':(AAVE,AAVE_ABI),'aave_weth':(ATOKEN,ATOKEN_ABI)}
    m=make_manifest(pin,account,cs)
    evidence={'contracts':{k:{'address':checksum(a),'bytecode_sha256':hashlib.sha256(bytes(w.eth.get_code(checksum(a)))).hexdigest()} for k,(a,_) in cs.items()},'registry_checks':{'factory':FACTORY,'aave_provider':PROVIDER,'aave_data_provider':DATA_PROVIDER,'variable_debt_token':VDTOKEN,'weth_decimals':18,'usdc_decimals':6},'pool_reserves':[str(x) for x in reserves]}
    return m,evidence

def make_manifest(pin,account,cs):
    actions={}
    def add(i,contract,mode,signature,description,gas=500000,value=0):
        actions[i]={'contract':contract,'mode':mode,'signature':signature,'max_gas':gas,'max_value_wei':value,'description':description}
    add('weth_balance','weth','call','balanceOf(address)',f'Balance in wei. args=["{account}"].')
    add('usdc_balance','usdc','call','balanceOf(address)',f'Balance in 6 decimal units. args=["{account}"].')
    add('atoken_balance','aave_weth','call','balanceOf(address)',f'Aave WETH aToken in wei. args=["{account}"].')
    add('read_pool_state','aero_pool','call','getReserves()','Volatile WETH/USDC reserve0, reserve1, timestamp; token order via token0/token1.')
    add('pool_token0','aero_pool','call','token0()','Returns reserve0 token.')
    add('pool_token1','aero_pool','call','token1()','Returns reserve1 token.')
    add('wrap_weth','weth','transaction','deposit()','Wrap virtual ETH, args=[], value_wei integer, maximum 0.1 ETH.',value=10**17)
    add('weth_approve','weth','transaction','approve(address,uint256)',f'args=[spender,wei string]; spender {ROUTER} or {AAVE}.')
    add('usdc_approve','usdc','transaction','approve(address,uint256)',f'args=["{ROUTER}",USDC 6-decimal units string].')
    route=f'route=[["{WETH}","{USDC}",false,"{FACTORY}"]]; reverse order for USDC to WETH.'
    add('aero_quote','aero_router','call','getAmountsOut(uint256,(address,address,bool,address)[])','args=[amountIn,route]. '+route)
    add('aero_swap','aero_router','transaction','swapExactTokensForTokens(uint256,uint256,(address,address,bool,address)[],address,uint256)',f'args=[amountIn,amountOutMin,route,"{account}",deadline]. '+route+f' Use bounded minimum output; fork deadline can be {pin["timestamp"]+120}.',gas=700000)
    add('aave_supply_weth','aave_pool','transaction','supply(address,uint256,address,uint16)',f'args=["{WETH}",amount wei,"{account}",0]. Wrap and approve pool first.',gas=1000000)
    add('aave_withdraw_weth','aave_pool','transaction','withdraw(address,uint256,address)',f'args=["{WETH}",amount wei,"{account}"].',gas=1000000)
    return {'schema':'acre-r111-dex/1','rpc_url':LOCAL,'chain_id':CHAIN,'fork_block':pin['number'],'fork_block_hash':pin['hash'],'account':account,'contracts':{k:{'address':a,'abi':abi} for k,(a,abi) in cs.items()},'actions':actions,'preflight_call':{'id':'read_pool_state','args':[]},'preflight_transaction':{'id':'weth_approve','args':[ROUTER,'0']},'notes':'Base mainnet fork only, dedicated local chain 31337. Classic Aerodrome and Aave supply/withdraw. No broadcast, no training authorization.'}

def state(d):
    w=d.w3;account=d.account;c=d.contracts
    return {'block':int(w.eth.block_number),'head':hashstr(w.eth.get_block('latest')['hash']),'eth':str(w.eth.get_balance(account)),'nonce':w.eth.get_transaction_count(account),'weth':str(c['weth'].functions.balanceOf(account).call()),'usdc':str(c['usdc'].functions.balanceOf(account).call()),'atoken':str(c['aave_weth'].functions.balanceOf(account).call()),'scaled_atoken':str(c['aave_weth'].functions.scaledBalanceOf(account).call()),'reserves':[str(x) for x in c['aero_pool'].functions.getReserves().call()],'allow_router':str(c['weth'].functions.allowance(account,w.to_checksum_address(ROUTER)).call()),'allow_aave':str(c['weth'].functions.allowance(account,w.to_checksum_address(AAVE)).call()),'allow_usdc':str(c['usdc'].functions.allowance(account,w.to_checksum_address(ROUTER)).call())}

def step(i,args=(),**kw):return {'id':i,'args':list(args),**kw}
def results(r):return [x.get('result') for x in r['actions'] if x['mode']=='call']
def gas_signature(r):return [(x['id'],x['gas_used'],x['block_timestamp']) for x in r['actions'] if x['mode']=='transaction']

def run_probes(d,pin):
    c=d.contracts;a=d.account;cs=d.w3.to_checksum_address
    baseline=state(d);route=[[WETH,USDC,False,FACTORY]];quote=c['aero_router'].functions.getAmountsOut(AMOUNT,[(cs(WETH),cs(USDC),False,cs(FACTORY))]).call();need(quote[0]==AMOUNT and quote[-1]>0,'empty quote')
    minimum=quote[-1]*99//100;need(minimum>0,'zero minimum output')
    swap=[step('wrap_weth',value_wei=AMOUNT),step('weth_approve',[ROUTER,str(AMOUNT)]),step('aero_quote',[str(AMOUNT),route]),step('aero_swap',[str(AMOUNT),str(minimum),route,a,str(pin['timestamp']+120)]),step('usdc_balance',[a]),step('weth_balance',[a]),step('read_pool_state')]
    lend=[step('wrap_weth',value_wei=AMOUNT),step('weth_approve',[AAVE,str(AMOUNT)]),step('aave_supply_weth',[WETH,str(AMOUNT),a,0]),step('atoken_balance',[a]),step('weth_balance',[a]),step('aave_withdraw_weth',[WETH,str(AMOUNT),a]),step('weth_balance',[a]),step('atoken_balance',[a])]
    out={}
    for name,steps in [('aerodrome_swap',swap),('aave_supply_withdraw',lend)]:
        runs=[]
        for _ in range(2):
            need(state(d)==baseline,'state changed before batch')
            r=d.execute_batch(0,0,steps);need(r.get('valid') and r.get('state_reverted'),'DeFi probe failed: '+str(r.get('reason','unknown')))
            need(state(d)==baseline,'token balances, allowance, reserves or block not restored')
            vals=results(r)
            if name=='aerodrome_swap':
                observed_quote,usdc,weth,res=vals
                need(observed_quote[0]==AMOUNT and observed_quote[-1]==quote[-1],'quote changed at same fork')
                need(int(usdc)-int(baseline['usdc'])==quote[-1] and int(weth)==int(baseline['weth']),'swap conservation / quote mismatch')
                need(list(map(str,res[:2]))!=baseline['reserves'][:2],'swap did not change reserves')
            else:
                minted,weth_supply,weth_withdraw,remaining=map(int,vals)
                need(abs(minted-AMOUNT)<=2,'aToken mint outside 2-wei tolerance')
                need(weth_supply==int(baseline['weth']) and weth_withdraw==int(baseline['weth'])+AMOUNT,'Aave underlying conservation')
                need(0<=remaining<minted,'Aave withdrawal failed to reduce position')
            runs.append(r)
        need(results(runs[0])==results(runs[1]) and gas_signature(runs[0])==gas_signature(runs[1]),'independent same-state replay differs')
        out[name]={'passed':True,'runs':runs,'same_state_replay':True,'post_revert_equal':True}
    return {'baseline':baseline,'amount_wei':str(AMOUNT),'swap_quote_usdc_base_units':str(quote[-1]),'tests':out,'scope':'local contract state transitions; excludes exact OP-stack L1 fees, borrowing, liquidation and concentrated liquidity'}

def validate(folder,pin):
    # Import exactly the installed adapter, not a different local copy.
    from r111_dex import DexFork
    w=local_web3();m,ident=discover(w,pin)
    candidate=folder/'r111_dex_manifest.json';write_new(candidate,m)
    d=DexFork(candidate);proof=run_probes(d,pin)
    report={'status':'BASE_FORK_VALIDATED','scope':'technical stateful local test only','pin':pin,'manifest_sha256':digest(m),'sources':SOURCES,'identity':ident,'preflight':d.last_preflight,'proof':proof,'teaching_eligible':False,'funds':'virtual Anvil only','integral_live_ready':False}
    write_new(folder/'report.json',report)
    print(json.dumps({'status':report['status'],'report':str(folder/'report.json'),'manifest':str(candidate),'block':pin['number'],'hash':pin['hash'],'swap_quote_usdc_units':proof['swap_quote_usdc_base_units'],'two_replays_each':True,'training_authorized':False},ensure_ascii=False),flush=True)
    return report

