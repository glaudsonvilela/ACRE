"""Dois transportes públicos simultâneos, um fluxo contínuo BTCUSD_PERP.

Os receptores compartilham o mesmo loop asyncio. Nenhum await entre a
admissão e a entrada na fila. Não reabre livro, não interpola cotações.
"""
from collections import Counter, OrderedDict
import asyncio
import hashlib
import json
import os
import ssl
import time

KINDS = {'depth': 'u', 'trade': 'a', 'mark': 'E'}
FIELDS = {'depth': ('U','u','pu','b','a'), 'trade': ('a','p','q','T','m','f','l'),
          'mark': ('E','p','i','r','T')}
LIMIT = 512

def signature(kind, event):
    payload = [event.get(k) for k in FIELDS[kind]]
    return hashlib.sha256(json.dumps(payload, separators=(',',':'), allow_nan=False).encode()).digest()

class DualCM:
    def __init__(self, path=None):
        self.path = path
        self.ready = asyncio.Event()
        self.last = {}
        self.cache = {k: OrderedDict() for k in KINDS}
        self.links = [{'online':False, 'aberturas':0, 'quedas':0, 'erro':None,
                       'recebidos':Counter(), 'aceitos':Counter(), 'duplicados':Counter(),
                       'atrasados':Counter(), 'ultima_rx':{}, 'alinhado':False} for _ in range(2)]
        self.next_log = 0
        self.both_seen = False
        self.last_active = None
        self.highwater = [{},{}]
        self.outage = False

    def opened(self, i):
        row = self.links[i]
        row.update(online=True, alinhado=False, ultima_rx={})
        row['aberturas'] += 1

    def lost(self, i, reason):
        row = self.links[i]
        row.update(online=False, alinhado=False, erro=reason)
        row['quedas'] += 1
        if self.ready.is_set() and not self.links[1-i]['online']:
            self.outage = True
            raise ValueError('cm: websocket disconnected on both links')
        self.record(force=True)

    def admit(self, i, kind, e, received):
        row = self.links[i]
        if self.outage or not row['online']:
            raise ValueError('cm: websocket disconnected')
        idx = e.get(KINDS[kind])
        if (e.get('s') != 'BTCUSD_PERP' or type(idx) is not int or idx < 0
                or type(e.get('E')) is not int or e['E'] <= 0):
            raise ValueError('cm: invalid event identity')
        if kind == 'depth' and (type(e.get('pu')) is not int or type(e.get('U')) is not int
                                or e['U'] > idx):
            raise ValueError('cm: invalid depth sequence')
        row['recebidos'][kind] += 1
        # Não contar a repetição do mesmo pacote como progresso.
        if idx > self.highwater[i].get(kind,-1):
            self.highwater[i][kind] = idx
            row['ultima_rx'][kind] = received
        recent = self.cache[kind]
        prev = self.last.get(kind)
        if prev is not None and idx <= prev:
            if idx in recent:
                if recent[idx] != signature(kind, e):
                    raise ValueError('cm: replica mismatch '+kind+' '+str(idx))
                row['duplicados'][kind] += 1
                if kind == 'depth' and idx == prev:
                    row['alinhado'] = True
            else:
                row['atrasados'][kind] += 1
            return False
        if kind == 'depth':
            if prev is not None and e['pu'] != prev:
                # Na abertura, a primeira mensagem pode estar à frente do
                # outro socket. Exigir sobreposição antes de admitir um salto.
                if not row['alinhado'] and self.links[1-i]['online']:
                    row['atrasados'][kind] += 1
                    return False
                raise ValueError(f"cm: pu discontinuity {e['pu']}!={prev}")
            row['alinhado'] = True
            self.ready.set()
        if kind == 'trade' and prev is not None and idx != prev+1:
            # Regra conservadora local. Um salto não comprova volume completo.
            raise ValueError(f'cm: aggTrade sequence gap {prev}->{idx}')
        recent[idx] = signature(kind, e)
        if len(recent) > LIMIT:
            recent.popitem(last=False)
        self.last[kind] = idx
        row['aceitos'][kind] += 1
        return True

    def info(self, now):
        rows = []
        for link in self.links:
            age = {k: now-t for k,t in link['ultima_rx'].items()}
            healthy = (link['online'] and link['alinhado'] and
                       all(0 <= age.get(k, 99999) <= 5000 for k in ('depth','mark')))
            rows.append({**link, 'idade_rx_ms':age, 'ativo':healthy})
        return {'t_ms':now,'conexoes':rows,'ativas':sum(x['ativo'] for x in rows),
                'duas_observadas':self.both_seen,'perda_total':self.outage,
                'reconexoes_fisicas':sum(max(x['aberturas']-1,0) for x in rows)}

    def record(self, force=False):
        now = time.time_ns()//1_000_000
        data = self.info(now)
        if data['ativas'] == 2:
            self.both_seen = data['duas_observadas'] = True
        if self.path and (force or now >= self.next_log or self.last_active != data['ativas']):
            self.last_active = data['ativas']
            self.next_log = now+10000
            tmp = self.path.with_suffix('.tmp')
            with tmp.open('x', encoding='utf8') as f:
                json.dump(data, f, separators=(',',':'))
            os.replace(tmp, self.path)
        return data

    async def link(self, i, connect, url, receive):
        from websockets.exceptions import ConnectionClosed
        delay = 1
        while True:
            started = time.monotonic()
            try:
                async with connect(url, ping_interval=20, ping_timeout=20, open_timeout=8,
                                   close_timeout=1, max_size=4*1024*1024, proxy=None) as ws:
                    self.opened(i)
                    await receive(ws, i)
                    reason = 'fim_do_fluxo'
            except ssl.SSLError:
                self.links[i].update(online=False,erro='TLS')
                raise
            except ConnectionClosed as exc:
                code = exc.rcvd.code if exc.rcvd else None
                if code not in (None,1000,1001,1006,1011,1012):
                    self.links[i].update(online=False,erro='fechamento_'+str(code))
                    raise
                reason = 'fechamento_'+str(code)
            except (OSError, EOFError) as exc:
                reason = type(exc).__name__
            # Erros de integridade, HTTP, política, TLS e fila nunca são repetidos.
            self.lost(i, reason)
            delay = 1 if time.monotonic()-started >= 30 else min(30, 2*delay)
            await asyncio.sleep(delay)

    async def wait_ready(self, receivers):
        ready = asyncio.create_task(self.ready.wait())
        try:
            await asyncio.wait([ready,*receivers], timeout=20, return_when=asyncio.FIRST_COMPLETED)
            for task in receivers:
                if task.done():
                    task.result()
                    raise ValueError('cm: websocket disconnected')
            if not self.ready.is_set():
                raise ValueError('cm: websocket disconnected during startup')
        finally:
            ready.cancel()
            await asyncio.gather(ready, return_exceptions=True)
