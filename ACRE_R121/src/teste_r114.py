"""Testes das regras econômicas, prazo, compromisso, reprodução e fila da R114."""
from decimal import Decimal as D
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
import tempfile,unittest
from unittest.mock import patch
import teste_funding,teste_r113
from r111_paper import digest,features
from r111_wallet import WalletBook
from r1115_execution import GESTAO,Order,replay,atraso,RULES
from colonia import make_policy,control
from creditos import evaluate_reward,TURN
from sobrevivencia import Sobrevivencia,placar
from pesquisa import config,Research
from verificar import verify
from agora import Agora
from painel import snapshot

class Tempo(unittest.TestCase):
    def setUp(self):
        t=teste_funding.tape_1s();self.f=t['frames'];self.s=t['specs']
    def job(self,lag=0,managed=True):
        p=dict(make_policy('spot','1',30,exit='1'),wait=3)
        j=dict(policy=p,policy_hash=digest(p),rules=RULES,rules_hash=digest([self.s,RULES]),
            start=7,end=38,decision_available=self.f[7]['available'],decision_ms=self.f[7]['available']+lag,
            wallet_start=WalletBook('carry').start(1,'spot',7),settlement='terminal/1')
        if managed:j.update(gestao=GESTAO);j['end']+=atraso(j)
        return j
    def test_primeiro_ruido(self):
        old=replay(self.s,self.f,self.job(managed=False));new=replay(self.s,self.f,self.job())
        self.assertEqual(old['settled_at'],10)
        self.assertEqual(new['settled_at'],20)
        self.assertEqual(new['fills'][0],old['fills'][0])
    def test_saida_protetiva_nao_bloqueada(self):
        self.f[9]['quotes']['spot']['bids']=[['77500','10']]
        self.f[9]['quotes']['spot']['asks']=[['77501','10']]
        r=replay(self.s,self.f,self.job())
        self.assertIn([9,'risk_trigger'],r['events'])
        self.assertEqual(r['settled_at'],10)
    def test_ruido_descontinuo(self):
        j=self.job();o=Order(self.s,self.f,j)
        with patch('r1115_execution.evaluate',side_effect=[1,0,1,1]):
            r=o.advance(self.f,30)
        self.assertIn([21,'exit_trigger'],r['events'])
    def test_decisao_com_atraso(self):
        self.assertEqual(replay(self.s,self.f,self.job(3200,False))['state'],'invalid')
        j=self.job(3200);r=replay(self.s,self.f,j)
        self.assertEqual(r['state'],'closed')
        self.assertEqual(r['fills'][0]['seq'],11)
        self.assertGreater(self.f[11]['quotes']['spot']['depth_received'],j['decision_ms']+100)
        self.assertEqual(control(j,j['policy'])['end'],j['end'])
    def test_livro_estatico_invalida(self):
        for k in range(8,16):self.f[k]['quotes']['spot']['update_id']=7
        self.assertEqual(replay(self.s,self.f,self.job(3150))['state'],'invalid')
    def test_prazo_adulterado(self):
        j=self.job(3150);j['end']-=1
        with self.assertRaises(ValueError):Order(self.s,self.f,j)
    def test_nao_aceita_politica_vencida(self):
        with self.assertRaises(ValueError):Order(self.s,self.f,self.job(3501))
    def test_ja_nao_le_futuro(self):
        j=self.job()
        o=Order(self.s,self.f[:8],j)
        for k in range(8,21):r=o.advance(self.f[:k+1],k)
        self.assertEqual(r,replay(self.s,self.f,j))

class Vida(unittest.TestCase):
    def setUp(self):
        self.v=Sobrevivencia()
        self.obs=dict(spread=D('.00002'),volatility=D('.00045'),momentum5=D('.001'))
    def gate(self,i=1,k=7,actor=1,tick=1,market='spot',**kw):
        p=dict(make_policy(market,'1',45),**kw)
        j=dict(policy=p,policy_hash=digest(p),id=i,author=actor,start=k)
        j['destino']=self.v.marcar(j,self.obs,tick)
        return j
    def fechar(self,j,delta='0.3'):
        r=dict(valid=True,state='closed',settled_at=j['start']+40,account=dict(fees='.10'),flat_delta_native=delta)
        self.v.concluir(j,r,None)
    def test_sobrevivencia_economica(self):
        self.assertGreater(placar(False,.001,1,0),placar(False,0,200,10))
        self.assertGreater(placar(False,0,1,-.01),placar(False,0,0,0))
        self.assertGreater(placar(False,-.001,5,0),placar(False,0,0,0))
        self.assertEqual(placar(False,0,5,.1),placar(False,0,1000,.1))
        self.assertGreater(placar(False,0,1,.01),placar(True,10,1000,10))
    def test_exploracao_gratuita_sem_pagamento(self):
        self.obs.update(momentum5=D(0),volatility=D(0))
        j=self.gate();self.fechar(j)
        self.assertEqual(j['destino']['via'],'laboratorio')
        self.assertEqual(self.v.autores[1]['capital'],0)
        self.assertEqual(evaluate_reward(j,{},None,'prova',D(10000),TURN)[1:],(0,0,0))
    def test_uma_sonda_por_mercado_e_ciclo(self):
        self.assertEqual(self.gate()['destino']['via'],'sonda')
        self.assertEqual(self.gate(2,actor=2)['destino']['via'],'laboratorio')
        self.assertEqual(self.gate(3,market='um',actor=3)['destino']['via'],'sonda')
    def test_sonda_herda_prazo(self):
        self.gate();self.v.herdar(1,2)
        self.assertEqual(self.gate(2,60,2,36)['destino']['motivo'],'intervalo_sonda')
        self.assertEqual(self.gate(3,84,2,37)['destino']['via'],'sonda')
    def test_exige_replicacao(self):
        self.fechar(self.gate())
        q=self.gate(2,50,2,3)
        self.assertFalse(q['destino']['replicada'])
        self.fechar(q)
        z=self.gate(3,100,3,5)
        self.assertTrue(z['destino']['replicada'])
        self.assertEqual(z['destino']['via'],'carteira')
        self.fechar(z,'-2')
        self.assertEqual(self.gate(4,150,4,7)['destino']['motivo'],'historico_negativo')
    def test_mesma_autora_nao_confirma(self):
        self.fechar(self.gate());self.fechar(self.gate(2,60,1,4))
        self.assertFalse(self.gate(3,120,3,6)['destino']['replicada'])
    def test_janelas_coincidentes(self):
        self.fechar(self.gate());self.fechar(self.gate(2,10,2,2))
        self.assertFalse(self.gate(3,120,3,6)['destino']['replicada'])
    def test_atraso_de_prova(self):
        self.fechar(self.gate())
        self.assertEqual(self.gate(2,47,4,3)['destino']['anteriores'],[])
    def test_sonda_sem_direcao(self):
        self.obs['momentum5']=D('-.002')
        self.assertEqual(self.gate()['destino']['via'],'laboratorio')
    def test_valor_limite(self):
        self.assertEqual(self.gate(budget='500')['destino']['via'],'laboratorio')
        self.assertEqual(self.gate(2,8,2,2,hold=20)['destino']['via'],'laboratorio')
    def test_sem_reembolso(self):
        x=teste_r113.Dinheiro();x.setUp()
        j=dict(x.j,destino={'via':'carteira'})
        self.assertEqual(evaluate_reward(j,x.result('0','flat'),x.result('-1'),'ok',D(10000),TURN)[1:],(0,0,0))
        self.assertGreater(evaluate_reward(j,x.result('1'),x.result('0'),'ok',D(10000),TURN)[1],0)

class Fila(unittest.TestCase):
    def setUp(self):
        self.c=teste_r113.Comunicacao();self.c.setUp()
        e=self.c.e;e.cfg=config('r114')
        self.api=self.c.api=Agora(e,None,None)
    def test_ignora_antiga(self):
        self.c.offer(1);self.c.offer(2)
        self.api.dispatch(50)
        self.assertEqual(self.api.rows[1]['actor'],2)
        self.assertEqual(self.api.c['expired'],1)
    def test_menor_prejuizo(self):
        self.api.rows[1]=dict(state='applied')
        self.api.settle(1,'closed',D(1),'proof',D(-1),'laboratorio')
        self.assertFalse(self.api.rows[1]['productive'])
        self.assertEqual(self.api.c['perda_reduzida'],1)
    def test_lucro_acima(self):
        self.api.rows[1]=dict(state='applied')
        self.api.settle(1,'closed',D(1),'proof',D(2),'carteira')
        self.assertTrue(self.api.rows[1]['productive'])

class Integracao(unittest.TestCase):
    def test_integridade_dos_dois_livros(self):
        t=teste_funding.tape_1s()
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)
            e=Research(d,t['specs'],t['frames'],t['commitment'],pop=12,variant='r114',limit=0)
            for k in [8,30,52,75]:e.step(k,k)
            r=e.close(84)
            self.assertTrue(verify(d,t,r)['passed'])
            self.assertIn('carteira',snapshot(e,'complete')['lab112'])
            r['sobrevivencia']['pesquisadoras_com_execucao']+=1
            with self.assertRaisesRegex(ValueError,'balanço de pesquisa'):verify(d,t,r)

class Ficha(unittest.TestCase):
    def test_contexto_e_prazo(self):
        from biblioteca import INDEX
        c=teste_r113.Comunicacao();c.setUp()
        c.e.live=True;c.e.cfg=config('r114')
        api=c.api=Agora(c.e,None,None)
        a=c.offer(1);a.notes={'ultima_ficha':'G006'}
        tempo=c.e.frames[c.e.k]['available']
        with patch('agora.time.time_ns',return_value=(tempo+2000)*1000000):
            api.dispatch(0)
        self.assertEqual(api.c['com_ficha'],1)
        req=[z['request'] for k,z in c.logs if k=='dispatch'][0]
        self.assertIn(INDEX['G006']['hipotese'],req)
        self.assertNotIn(INDEX['G006']['fonte'],req)
    def test_descarta_apos_nove_segundos(self):
        c=teste_r113.Comunicacao();c.setUp()
        c.e.live=True;c.e.cfg=config('r114')
        api=c.api=Agora(c.e,None,None)
        a=c.offer(1);a.notes={}
        with patch('agora.time.time_ns',return_value=(c.e.frames[c.e.k]['available']+9100)*1000000):
            api.dispatch(0)
        self.assertEqual(api.c['calls'],0)

class Relogio(unittest.TestCase):
    def test_quarenta_quadros_com_mais_de_quarenta_segundos(self):
        from collections import Counter,defaultdict
        from unittest.mock import MagicMock
        for atraso in (40000,40005):
            a=SimpleNamespace(id=1,market='spot',project={'id':1},suggestion=(1,{}))
            r=dict(asof=0,frame=0,project=1,market='spot')
            e=SimpleNamespace(actors=defaultdict(Counter),k=40,live=False,pending={},w=WalletBook('carry'),
                cfg=config('r114'),frames={0:dict(available=0),40:dict(available=atraso)},
                agora=SimpleNamespace(rows={1:r},c=Counter()),log=MagicMock())
            Research.prepare_turn(e,a,{})
            self.assertEqual(a.suggestion is None,atraso>40000)
