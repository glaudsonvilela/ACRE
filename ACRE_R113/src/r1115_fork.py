"""Before and after EVERY action batch, require the HF2 baseline on isolated Anvil."""
from r111_paper import need
from r111_dex import hash_hex,sha
ROUTER='0xcF77a3Ba9A5CA399B7c97c74d54e5b1Beb874E43'
AAVE='0xA238Dd80C259a72e81d7e4664a9801593F98d1c5'
def state(d):
    w=d.w3;account=d.account;c=d.contracts
    return {'block':int(w.eth.block_number),'head':hash_hex(w.eth.get_block('latest')['hash']),'eth':str(w.eth.get_balance(account)),'nonce':w.eth.get_transaction_count(account),'weth':str(c['weth'].functions.balanceOf(account).call()),'usdc':str(c['usdc'].functions.balanceOf(account).call()),'atoken':str(c['aave_weth'].functions.balanceOf(account).call()),'scaled_atoken':str(c['aave_weth'].functions.scaledBalanceOf(account).call()),'reserves':[str(x) for x in c['aero_pool'].functions.getReserves().call()],'allow_router':str(c['weth'].functions.allowance(account,w.to_checksum_address(ROUTER)).call()),'allow_aave':str(c['weth'].functions.allowance(account,w.to_checksum_address(AAVE)).call()),'allow_usdc':str(c['usdc'].functions.allowance(account,w.to_checksum_address(ROUTER)).call())}

def bind(d,certificate):
    base=certificate['proof']['baseline']
    block=certificate['pin']
    original=d.execute_batch
    def check():
        m=d.manifest
        need(m['rpc_url']=='http://127.0.0.1:18545' and m['chain_id']==d.w3.eth.chain_id==31337
             and m['fork_block']==block['number']==base['block']
             and m['fork_block_hash'].lower()==block['hash'].lower()==base['head'].lower()
             and sha(m)==certificate['manifest_sha256'],'fork identity')
        actual=state(d)
        need(actual==base,'HF2 baseline changed (reserves, token balance, allowance or fork)')
    check()
    def guarded(actor_id,tick,actions):
        check()
        try:return original(actor_id,tick,actions)
        finally:check()
    d.execute_batch=guarded
