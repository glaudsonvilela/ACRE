"""Explicit read-only contract execution against a local Anvil fork.
Only localhost RPC, block-pinned read methods. No sendTransaction or real wallet.
"""
import argparse,json,re,urllib.request,hashlib
from pathlib import Path
from atlas_market import require,digest,NoRedirect
SELECTORS={'getReserves':'0902f1ac','slot0':'3850c7bd','totalSupply':'18160ddd','liquidity':'1a686502','token0':'0dfe1681','token1':'d21220a7','decimals':'313ce567','getUserAccountData':'bf92857c','balanceOf':'70a08231'}
class LocalFork:
    def __init__(self,port=8545):require(1024<=port<=65535,'port');self.url=f'http://127.0.0.1:{port}'
    def rpc(self,method,params):
        require(method in ('web3_clientVersion','eth_chainId','eth_getBlockByNumber','eth_getCode','eth_call'),'read-only RPC')
        req=urllib.request.Request(self.url,data=json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=20) as r:raw=r.read(2*1024*1024+1)
        require(len(raw)<=2*1024*1024,'RPC size');obj=json.loads(raw);require('error' not in obj and 'result' in obj,'RPC error');return obj['result']
    def probe(self,address,method,block,account=None):
        require('anvil' in self.rpc('web3_clientVersion',[]).lower(),'local Anvil required');require(re.fullmatch('0x[0-9a-fA-F]{40}',address) is not None and method in SELECTORS and block>0,'contract probe');tag=hex(block);b=self.rpc('eth_getBlockByNumber',[tag,False]);require(b and int(b['number'],16)==block,'missing pinned block');code=self.rpc('eth_getCode',[address,tag]);require(isinstance(code,str) and len(code)>2,'no contract');data='0x'+SELECTORS[method]
        if method in ('balanceOf','getUserAccountData'):
            require(account and re.fullmatch('0x[0-9a-fA-F]{40}',account),'account required');data+=account[2:].lower().rjust(64,'0')
        else:require(account is None,'unexpected account')
        raw=self.rpc('eth_call',[{'to':address,'data':data,'gas':'0x2dc6c0'},tag]);require(re.fullmatch('0x(?:[0-9a-fA-F]{64})+',raw) is not None,'unexpected ABI response');words=[int(raw[i:i+64],16) for i in range(2,len(raw),64)];report={'scope':'local eth_call at pinned block, not stateful transaction','chain_id':int(self.rpc('eth_chainId',[]),16),'block':block,'block_hash':b['hash'],'timestamp':int(b['timestamp'],16),'contract':address,'code_sha256':hashlib.sha256(bytes.fromhex(code[2:])).hexdigest(),'method':method,'account':account,'raw':raw,'abi_words_decimal':words,'limitations':'raw ABI words, protocol-specific units and signed values need verified ABI; no broadcast'};report['sha256']=digest(report);return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('contract');p.add_argument('method',choices=SELECTORS);p.add_argument('--block',type=int,required=True);p.add_argument('--port',type=int,default=8545);p.add_argument('--account');p.add_argument('--output',type=Path,required=True);a=p.parse_args();r=LocalFork(a.port).probe(a.contract,a.method,a.block,a.account);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
