"""Regressões do dispositivo, cronologia, ensino, estratégias e seleção."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace as Bag
from decimal import Decimal as D
from collections import Counter
from pathlib import Path
import tempfile,torch,math
from r111_paper import digest,FEATURES
from pesquisa import config
from teste_r118 import job,frames
from runtime119 import choose,Runtime
from estrategias119 import TOPICS,menu,plan,institutional,learn
from historico119 import Archive,series,compare
from formacao119 import tokens,templates,partition,prepare,UNTIL
from selecao119 import Vida119
from tecnica116 import refs
from genetica116 import GENES
from r1115_execution import validate
from mercado116 import Frames

def bars(n=130):
    return [[(i+1)*3600000,100+i,102+i,99+i,101+i,2+i%7] for i in range(n)]
def record(n=130):
    b=bars(n);end=b[-1][0]
    return dict(tipo='h1',barras=b,fim_ms=end,disponivel_ms=end+1,fonte='teste')
class Aceleracao(unittest.TestCase):
    def test_automatico(self):
        with patch('torch.cuda.is_available',return_value=False):
            self.assertEqual(choose('auto')[0],'cpu')
            with self.assertRaisesRegex(ValueError,'indisponível'):choose('cuda')
    def test_cpu_isolada(self):
        with patch('torch.cuda.is_available',side_effect=AssertionError):self.assertEqual(choose('cpu')[0],'cpu')
    def test_erro_driver(self):
        with patch('torch.cuda.is_available',side_effect=RuntimeError('driver')):
            self.assertEqual(choose('auto'),('cpu','driver'))
    def test_publicacao_sincrona(self):
        from plasticidade import signature
        net=torch.nn.Linear(2,1);minds=Bag(nets={'x':net});old=signature(net);log=[]
        e=Bag(minds=minds,log=lambda k,z:log.append((k,z)))
        tr=Bag(e=e,current={'x':old},accept=Counter());e.science=Bag(learn=tr)
        def update(model,*args):
            with torch.no_grad():model.weight.add_(1)
            return dict(aceito=True)
        with patch('runtime119.MODE','cpu'),patch('plasticidade.step_checked',side_effect=update):
            rt=Runtime(minds)
            try:
                rt.submit(tr,'x',[{'id':1}],[{'id':2}]);rt.jobs[0][-1].result()
                self.assertEqual(old,signature(net));self.assertFalse(log)
                rt.apply(e)
                self.assertNotEqual(old,signature(net));self.assertEqual(log[0][1]['sha_depois'],signature(net))
                self.assertEqual(tr.accept['x'],1)
            finally:rt.stop()
    def test_erro_na_copia(self):
        from plasticidade import signature
        net=torch.nn.Linear(2,1);m=Bag(nets={'x':net});old=signature(net)
        e=Bag(minds=m);tr=Bag(e=e,current={'x':old});e.science=Bag(learn=tr)
        with patch('runtime119.MODE','cpu'),patch('plasticidade.step_checked',side_effect=ValueError('cancelada')):
            rt=Runtime(m)
            try:
                rt.submit(tr,'x',[],[])
                with self.assertRaisesRegex(ValueError,'cancelada'):rt.apply(e)
                self.assertEqual(old,signature(net))
            finally:rt.stop()

class Formacao(unittest.TestCase):
    def test_programas(self):
        for m in ('spot','cm','um'):
            for tag,expr in templates(m):
                p,seq=tokens(m,expr)
                self.assertEqual(len(seq),32)
                self.assertEqual(p['signal'],expr)
                if m=='spot':self.assertNotIn(tag,['funding','base'])
    def test_sem_memoria_futura(self):
        self.assertEqual(prepare(None,UNTIL)['estado'],'bloqueada_por_data')
    def test_separacao(self):
        a,b,c=partition([dict(inicio=k,fim=k+5) for k in range(95)],100)
        self.assertTrue(a[-1]['fim']<b[0]['inicio'] and b[-1]['fim']<c[0]['inicio'])
        with self.assertRaises(ValueError):partition([dict(inicio=3,fim=88)],100)
    def test_variantes(self):
        for suffix in ('_cabecas','_cerberos',''):
            s=config('r119'+suffix)
            for part in ('formacao','merito','historico','estrategias','fluxos'):
                q=config('r119_sem_'+part+suffix)
                self.assertEqual([x for x in s if s[x]!=q[x]],[part+'119'])
            self.assertTrue(s['custos118'])
    def test_fontes(self):
        vals={'fx_dado_livro':[.38,.38],'fx_dado_agressao':[1,.7]}
        self.assertEqual({r[0] for r in menu(vals,'spot')},{'microestrutura'})
        self.assertFalse(menu({},'spot'))
    def test_cobertura_e_expressoes(self):
        vals={'fx_dado_'+n:[1,.3] for n in ('livro','agressao','pressao5','absorcao','lote_relativo','profundidade','baleias','juros','funding','base','exchanges','oi')}
        vals.update({'fx_m1_'+n:[100,.8] for n in ('ema','macd','vwap','obv','roc','rsi','boll','donchian')})
        a=Bag(id=17,genes={n:1 for n in GENES},market='um')
        self.assertEqual(set(TOPICS),{r[0] for r in menu(vals,'um')})
        types=set()
        for i in range(1,501):
            p,b,z=plan(a,i,42,vals,{},Archive(),{})
            self.assertTrue((refs(p['signal'])|refs(b['signal']))<=set(vals))
            self.assertEqual(validate(p),p);self.assertNotEqual(p,b)
            self.assertEqual(sum(v!=b[k] for k,v in p.items()),1);types.add(z['tipo'])
        self.assertEqual(types,{'livre','conhecida','combinar','aperfeicoar'})
    def test_livro_nao_identifica_conta(self):
        base=frames()[:20]
        src=[]
        for i in range(20):
            q=dict(base[i]['um'] if 'um' in base[i] else base[i]['quotes']['um'])
            q.update(buy_volume=i*2+max(0,i-14)*5,sell_volume=i,trade_count=3*i)
            src.append({'quotes':{'um':q}})
        obs={'spread':.001,'volatility':.002}
        d={};institutional(d,src,len(src)-1,'um',obs)
        self.assertIn('lote_relativo',d);self.assertNotIn('baleias',d)
        self.assertGreater(d['lote_relativo'][1],0)
        src[-1]['quotes']['um']['trade_count']=1
        d={};institutional(d,src,len(src)-1,'um',obs);self.assertFalse(d)

class Historico(unittest.TestCase):
    def test_atraso_e_causalidade(self):
        row=record();t=row['disponivel_ms']
        f=Frames([{'available':t-1},{'available':t},{'available':t+1}], [row])
        a=Archive()
        self.assertEqual(a.step(f,0),digest({}))
        self.assertEqual(a.step(f,1),digest({}));self.assertFalse(a.data)
        self.assertNotEqual(a.step(f,2),digest({}))
        self.assertEqual(a.cycles,1)
        self.assertTrue(a.report()['avaliacoes']>0)
    def test_janela_futura(self):
        row=record();t=row['disponivel_ms']
        f=Frames([{'available':t},{'available':t+1}]);f.add([row],1)
        a=Archive();a.step(f,0);a.sync()
        self.assertFalse(a.data)
    def test_serie_incompleta(self):
        self.assertEqual(series('h1',bars(80))['perfis']['swing']['n'],0)
        self.assertGreater(series('h1',bars())['perfis']['swing']['n'],0)
    def test_volume_previsto(self):
        b=bars(10);ref=compare(b)
        for line in b[5:]:line[5]=1e6
        self.assertEqual(compare(b),ref)
        self.assertEqual(ref['janelas'],1)
    def test_arquivo_neutro_sem_evidencia(self):
        a=Archive();self.assertEqual(a.weight('day','ema'),1.)
        a.data['h1']=series('h1',bars())
        self.assertTrue(1.<a.weight('day','ema')<=1.22)
        self.assertEqual(a.weight('swing','ema'),1.)
    def test_tempo_longo(self):
        self.assertGreater(series('d1',bars())['perfis']['position']['n'],0)

class Selecao(unittest.TestCase):
    def play(self,life,who,k,net,via='sonda',draw='0',id_=1):
        j=job(i=who,k=k);j['id']=id_;j['destino']=dict(via=via,direcao=1,autoras=0)
        if via=='sonda':life.active['um']=id_
        life.concluir(j,dict(state='closed',valid=True,flat_delta_native=str(net),account={'fees':'.09'},
                       settled_at=k+4,max_equity_decline=draw),{})
        return life.score(Bag(id=who,market='um'),False)
    def test_laboratorio_sem_saldo(self):
        v=Vida119([]);s=self.play(v,1,5,1,'laboratorio')
        self.assertEqual(s[1:3],(0,0));self.assertEqual(v.risk[1]['net'],0)
    def test_repeticao(self):
        v=Vida119([]);s=self.play(v,1,5,1);t=self.play(v,1,11,1,id_=2)
        self.assertEqual(s[1],0);self.assertEqual(t[1],1)
        self.assertEqual(v.resumo()['merito119']['com_repeticao'],1)
    def test_sobreposicao(self):
        v=Vida119([]);self.play(v,1,5,1);s=self.play(v,1,8,1,id_=2)
        self.assertEqual(s[1],0)
    def test_drawdown(self):
        v=Vida119([])
        self.assertGreater(self.play(v,1,5,1),self.play(v,2,5,1,draw='.05',id_=2))
    def test_taxa_nao_duplicada(self):
        v=Vida119([]);self.play(v,1,5,'-.02')
        self.assertEqual(v.risk[1]['net'],D('-.02'))
    def test_sem_heranca_de_lucro(self):
        v=Vida119([]);self.play(v,1,5,1);v.herdar(1,2)
        self.assertEqual(v.risk[2]['net'],0)
