"""Local Anvil fork adapter for isolated, reversible DeFi experiments.
Requires a user-supplied contract/ABI manifest. Never accepts a public RPC endpoint.
Every strategy batch runs inside an Anvil snapshot and is reverted afterwards.
"""
from __future__ import annotations
import json, re, time, hashlib
from pathlib import Path
from urllib.parse import urlparse

def hash_hex(v):
    h=v.hex() if hasattr(v,'hex') else str(v);return (h if h.startswith('0x') else '0x'+h).lower()

def coerce_argument(spec,value,checksum=lambda x:x):
    t=spec['type']
    arr=re.fullmatch(r'(.*)\[(\d*)\]',t)
    if arr:
        need(isinstance(value,list) and len(value)<=64 and (not arr[2] or len(value)==int(arr[2])),'ABI array')
        return [coerce_argument(dict(spec,type=arr[1]),v,checksum) for v in value]
    if t=='tuple':
        parts=spec.get('components',[]);need(isinstance(value,list) and len(value)==len(parts),'ABI tuple');return tuple(coerce_argument(a,b,checksum) for a,b in zip(parts,value))
    m=re.fullmatch(r'(u?int)([0-9]*)',t)
    if m:
        bits=int(m[2] or 256);need(8<=bits<=256 and bits%8==0,'ABI integer width')
        need(type(value) is int or (type(value) is str and re.fullmatch(r'-?(0|[1-9][0-9]{0,77})',value)),'ABI integer encoding')
        v=int(value);lo=0 if m[1]=='uint' else -2**(bits-1);hi=2**bits-1 if lo==0 else 2**(bits-1)-1;need(lo<=v<=hi,'ABI integer range');return v
    if t=='address':need(type(value) is str and ADDR.fullmatch(value),'ABI address');return checksum(value)
    if t=='bool':need(type(value) is bool,'ABI bool');return value
    if t=='string':need(type(value) is str and len(value)<=1024,'ABI string');return value
    m=re.fullmatch(r'bytes([0-9]*)',t)
    if m:
        need(type(value) is str and re.fullmatch(r'0x(?:[0-9a-fA-F]{2})*',value) and len(value)<=8194,'ABI bytes');v=bytes.fromhex(value[2:]);need(not m[1] or len(v)==int(m[1])<=32,'ABI bytes width');return v
    raise ValueError('R111 DEX: unsupported ABI type '+t)


SCHEMA='acre-r111-dex/1'
ADDR=re.compile(r'^0x[0-9a-fA-F]{40}$')
HASH=re.compile(r'^0x[0-9a-fA-F]{64}$')

def need(ok,msg):
    if not ok: raise ValueError('R111 DEX: '+msg)

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def sha(x): return hashlib.sha256(canonical(x).encode()).hexdigest()

class DexFork:
    def __init__(self,manifest_path):
        self.path=Path(manifest_path);need(self.path.is_file(),'manifest ausente')
        need(self.path.stat().st_size<=4*1024*1024,'manifest muito grande')
        self.manifest=json.loads(self.path.read_text(encoding='utf-8'))
        self._validate_manifest()
        try:
            from web3 import Web3
        except ImportError as e:
            raise RuntimeError('web3 não instalado no venv R6; instale web3==7.15.0') from e
        import requests
        session=requests.Session();session.trust_env=False
        self.Web3=Web3;self.w3=Web3(Web3.HTTPProvider(self.manifest['rpc_url'],session=session,request_kwargs={'timeout':8,'allow_redirects':False}))
        self.account=self.Web3.to_checksum_address(self.manifest['account'])
        self.contracts={}
        for name,c in self.manifest['contracts'].items():
            addr=self.Web3.to_checksum_address(c['address'])
            self.contracts[name]=self.w3.eth.contract(address=addr,abi=c['abi'])
        self.last_result=None;self.count={'preflight':0,'batches':0,'calls':0,'transactions':0,'reverted':0,'failed':0}
        self.last_preflight=self.preflight()
    def _validate_manifest(self):
        m=self.manifest
        need(m.get('schema')==SCHEMA,'schema')
        u=urlparse(m.get('rpc_url',''))
        need(u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1') and u.port is not None and not u.username and not u.password and u.path in ('','/') and not u.query and not u.fragment,'RPC deve ser Anvil local HTTP')
        need(type(m.get('chain_id')) is int and m['chain_id']>0,'chain_id')
        need(type(m.get('fork_block')) is int and m['fork_block']>0,'fork_block')
        need(isinstance(m.get('preflight_call'),dict) and set(m['preflight_call'])=={'id','args'} and isinstance(m['preflight_call']['args'],list),'preflight_call')
        need(isinstance(m.get('preflight_transaction'),dict) and set(m['preflight_transaction'])=={'id','args'} and isinstance(m['preflight_transaction']['args'],list),'preflight_transaction')
        need(HASH.fullmatch(m.get('fork_block_hash','')),'fork_block_hash')
        need(ADDR.fullmatch(m.get('account','')),'account')
        contracts=m.get('contracts');need(isinstance(contracts,dict) and 1<=len(contracts)<=32,'contracts')
        for name,c in contracts.items():
            need(re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',name) is not None,'contract name')
            need(ADDR.fullmatch(c.get('address','')) and isinstance(c.get('abi'),list) and c['abi'],'contract address/ABI')
        actions=m.get('actions');need(isinstance(actions,dict) and 1<=len(actions)<=64,'actions')
        for aid,a in actions.items():
            need(re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',aid) is not None,'action id')
            need(a.get('contract') in contracts and a.get('mode') in ('call','transaction'),'action contract/mode')
            need(isinstance(a.get('signature'),str) and '(' in a['signature'] and a['signature'].endswith(')'), 'function signature')
            need(type(a.get('max_gas',500000)) is int and 21000<=a.get('max_gas',500000)<=5000000,'max gas')
            need(type(a.get('max_value_wei',0)) is int and 0<=a.get('max_value_wei',0)<=10**20,'max value')
    def preflight(self):
        m=self.manifest
        need(self.w3.is_connected(),'Anvil local não responde')
        need('anvil' in self.w3.client_version.lower(),'RPC não identificado como Anvil')
        info=self.w3.provider.make_request('anvil_nodeInfo',[]);need(isinstance(info.get('result'),dict) and 'error' not in info,'Anvil nodeInfo indisponível')
        need(self.w3.eth.chain_id==self.manifest['chain_id'],'chain_id divergente')
        accounts=[self.Web3.to_checksum_address(x) for x in self.w3.eth.accounts]
        need(self.account in accounts,'conta não desbloqueada no Anvil')
        fork=self.w3.eth.get_block(self.manifest['fork_block'])
        need(fork and hash_hex(fork['hash'])==self.manifest['fork_block_hash'].lower(),'bloco fork/hash divergente')
        for name,c in self.manifest['contracts'].items():
            code=self.w3.eth.get_code(self.Web3.to_checksum_address(c['address']))
            need(code not in (b'',b'\x00') and len(code)>1,'sem bytecode no contrato '+name)
        modes={a['mode'] for a in self.manifest['actions'].values()}
        need('call' in modes and 'transaction' in modes,'manifest precisa de ao menos uma leitura e uma transação')
        pc=m['preflight_call'];pt=m['preflight_transaction']
        need(pc['id'] in self.manifest['actions'] and self.manifest['actions'][pc['id']]['mode']=='call','preflight call action')
        need(pt['id'] in self.manifest['actions'] and self.manifest['actions'][pt['id']]['mode']=='transaction','preflight transaction action')
        # Exercise one read and one harmless state-changing transaction under snapshot/revert.
        self._function(self.manifest['actions'][pc['id']],pc['args']).call({'from':self.account})
        txspec=self.manifest['actions'][pt['id']];probe=self.execute_batch(0,0,[{'id':pt['id'],'args':pt['args']}]);need(probe.get('valid') and probe.get('state_reverted'),'preflight transaction/revert failed')
        self.count['preflight']+=1
        result={'ready':True,'chain_id':self.w3.eth.chain_id,'fork_block':self.manifest['fork_block'],'fork_block_hash':self.manifest['fork_block_hash'],'account':self.account,'contracts':{k:v['address'] for k,v in self.manifest['contracts'].items()},'actions':{k:{'mode':v['mode'],'contract':v['contract'],'signature':v['signature']} for k,v in self.manifest['actions'].items()},'rpc':'localhost-only','stateful':True,'auto_revert':True}
        self.last_preflight=result;return result
    def capabilities(self):
        return [{'id':k,'mode':v['mode'],'signature':v['signature'],'description':v.get('description','')} for k,v in self.manifest['actions'].items()]
    def _function(self,spec,args):
        fn=self.contracts[spec['contract']].get_function_by_signature(spec['signature']);abi=fn.abi;need(len(args)==len(abi['inputs']),'ABI argument count');return fn(*[coerce_argument(a,b,self.Web3.to_checksum_address) for a,b in zip(abi['inputs'],args)])
    def execute_batch(self,actor_id,tick,actions):
        need(isinstance(actions,list) and 1<=len(actions)<=8,'batch de 1..8 ações')
        before=self.w3.eth.get_block('latest');before_block=int(before['number']);before_hash=hash_hex(before['hash']);before_balance=self.w3.eth.get_balance(self.account);before_nonce=self.w3.eth.get_transaction_count(self.account)
        snapshot=self.w3.provider.make_request('evm_snapshot',[]).get('result');need(snapshot is not None,'snapshot falhou')
        rows=[];result=None;error=None
        try:
            for item in actions:
                need(isinstance(item,dict) and set(item).issubset({'id','args','value_wei'}) and {'id','args'}<=set(item),'action schema')
                aid=item['id'];need(aid in self.manifest['actions'],'ação não autorizada')
                spec=self.manifest['actions'][aid];args=item['args'];need(isinstance(args,list) and len(args)<=12,'argumentos')
                need(not any(isinstance(x,float) for x in args),'floats proibidos em args; use strings/inteiros')
                fn=self._function(spec,args)
                if spec['mode']=='call':
                    value=fn.call({'from':self.account})
                    rows.append({'id':aid,'mode':'call','result':self._safe(value),'block':self.w3.eth.block_number});self.count['calls']+=1
                else:
                    value=item.get('value_wei',0);need(type(value) is int and 0<=value<=spec.get('max_value_wei',0),'value_wei excede limite')
                    # Deterministic simulated time: one second per locally mined transaction.
                    ts=int(self.w3.eth.get_block('latest')['timestamp'])+1
                    clock=self.w3.provider.make_request('evm_setNextBlockTimestamp',[ts]);need('error' not in clock and 'result' in clock,'cannot pin local transaction time')
                    tx=fn.transact({'from':self.account,'value':value,'gas':spec.get('max_gas',500000)})
                    receipt=self.w3.eth.wait_for_transaction_receipt(tx,timeout=30)
                    need(receipt['status']==1,'transação DEX revertida')
                    need(int(self.w3.eth.get_block(receipt['blockNumber'])['timestamp'])==ts,'local transaction timestamp mismatch')
                    price=receipt.get('effectiveGasPrice');gas=int(receipt['gasUsed']);need(gas>0,'empty transaction gas')
                    rows.append({'id':aid,'mode':'transaction','tx_hash':tx.hex(),'block':receipt['blockNumber'],'block_timestamp':ts,'gas_used':gas,'effective_gas_price':None if price is None else int(price),'execution_gas_wei':None if price is None else gas*int(price),'status':receipt['status']});self.count['transactions']+=1
            result={'valid':True,'actor':int(actor_id),'tick':int(tick),'request':actions,'chain_id':self.w3.eth.chain_id,'fork_block':self.manifest['fork_block'],'fork_block_hash':self.manifest['fork_block_hash'],'start_block':before_block,'end_block':self.w3.eth.block_number,'actions':rows,'stateful_within_batch':True,'state_reverted':False,'teaching_eligible':False,'scope':'local Anvil fork; state reverted after batch; not a public-chain transaction'}
        except Exception as e:
            self.count['failed']+=1;error=str(e)[:240]
        finally:
            reverted=self.w3.provider.make_request('evm_revert',[snapshot]).get('result')
            need(reverted is True,'Anvil não reverteu snapshot; estado fork potencialmente contaminado')
            head=self.w3.eth.get_block('latest');need(int(head['number'])==before_block and hash_hex(head['hash'])==before_hash and self.w3.eth.get_balance(self.account)==before_balance and self.w3.eth.get_transaction_count(self.account)==before_nonce,'Anvil state rollback mismatch')
        self.count['reverted']+=1
        if result is None:
            return {'valid':False,'actor':int(actor_id),'tick':int(tick),'reason':error or 'DEX execution failed','actions':rows,'state_reverted':True,'teaching_eligible':False,'scope':'failed local fork experiment; snapshot reverted'}
        result['state_reverted']=True;result['hash']=sha(result);self.last_result=result;self.count['batches']+=1;return result
    @staticmethod
    def _safe(x):
        if isinstance(x,(str,int,bool)) or x is None:return x
        if isinstance(x,bytes):return '0x'+x.hex()
        if isinstance(x,(list,tuple)):return [DexFork._safe(v) for v in x]
        if isinstance(x,dict):return {str(k):DexFork._safe(v) for k,v in x.items()}
        if hasattr(x,'hex'):return x.hex()
        return str(x)
    def report(self):return {'manifest_sha256':sha(self.manifest),'counts':dict(self.count),'preflight':getattr(self,'last_preflight',None),'last_result':self.last_result,'scope':'local fork stateful batches with mandatory snapshot revert; contract semantics depend on supplied ABI/address manifest'}

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);a=p.parse_args();d=DexFork(a.manifest);print(json.dumps(d.last_preflight,indent=2))
if __name__=='__main__':main()
