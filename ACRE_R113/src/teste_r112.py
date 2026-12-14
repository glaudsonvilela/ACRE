"""Ensaios reprodutíveis sem credenciais, captura, fork ou treino."""
import contextlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal as D
import torch
import acervo,agora,conjunto,olimpo,protocolo,fechamento
from campanha import run_one,compare_dirs
from colonia import make_policy
from economia import tape,simulate,fromzip,screen
from pesquisa import Research,family,behavior,reading
from r111_paper import features,canonical,digest
from verificar import lines
from painel import snapshot

class Contrato(unittest.TestCase):
    def setUp(self):
        self.p=make_policy('um','momentum1',20)
    def wire(self,**edits):
        return canonical(dict(hypothesis='Hipótese de teste',market_policy=dict(self.p,**edits)))
    def test_linguagem(self):
        for m in ('spot','um','cm'):
            s=protocolo.extension(dict(market=m))
            body=s.split('Exemplo sintático ')[1].splitlines()[0]
            self.assertEqual(agora.parse(body,'stop',m)['policy']['market'],m)
    def test_diagnostico(self):
        for field,edits in [('budget',{'budget':12.01}),('budget',{'budget':'1000.00000000000000001'}),
            ('market',{'market':'cm'}),('wait',{'wait':True}),('hold',{'hold':121}),
            ('signal',{'signal':['add','1']}),('exit',{'exit':'volume_rate'}),('entry_ticks',{'entry_ticks':0})]:
            raw=self.wire(**edits)
            with self.subTest(field=field),self.assertRaises(ValueError) as ctx:agora.parse(raw,'stop','um')
            diag=protocolo.summarize(raw,'stop','um',ctx.exception)
            self.assertEqual(diag['field'],field)
            self.assertNotIn('Hipótese de teste',str(diag))
    def test_privacidade(self):
        raw=self.wire(chave_privada='SEGREDO')
        with self.assertRaises(ValueError) as ctx:agora.parse(raw,'stop','um')
        d=protocolo.summarize(raw,'stop','um',ctx.exception)
        self.assertEqual(d['code'],'extra')
        self.assertNotIn('SEGREDO',str(d));self.assertNotIn('chave_privada',str(d))
        self.assertEqual(len(d['sha256']),64)
        self.assertNotIn('root',protocolo.summarize('a'*65537,'length','um'))
    def test_duplicata_e_truncamento(self):
        for raw,finish in [('{"hypothesis":"falsa",'+self.wire()[1:],'stop'),(self.wire(),'length'),
                           (self.wire()[:-1],'stop'),(self.wire().replace('"momentum1"','NaN'),'stop')]:
            with self.assertRaises(ValueError):agora.parse(raw,finish,'um')
    def test_politicas_historicas(self):
        jobs=[j for j in fromzip('propostas') if j.get('api')]
        self.assertEqual(len(jobs),23)
        for j in jobs:
            raw=canonical(dict(hypothesis='Corpo reconstruído',market_policy=j['policy']))
            self.assertEqual(agora.parse(raw,'stop',j['policy']['market'])['policy'],j['policy'])
    def test_fontes(self):
        self.assertEqual(len(acervo.DOCS),12)
        self.assertEqual(reading('fluxo','2026-12-12'),[])
        for topic in ('fluxo','funding','pares'):
            hits=reading(topic,'2026-12-14')
            self.assertTrue(hits)
            for h in hits:
                self.assertFalse(h['promovido'] or h['ensino'])
                self.assertIn('#page=',h['fonte'])
    def test_arvore(self):
        p=make_policy('um',['add','momentum1','0.50'],20)
        q=dict(p,budget='500',signal=['add','0.5','momentum1'])
        self.assertEqual(family(p),family(q))
        self.assertNotEqual(family(p),family(dict(q,hold=45)))

class Integracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t,cls.ks=tape()
        cls.nets=conjunto.Ensemble()
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup);self.work=Path(tmp.name)
    def engine(self,frames=None,**kw):
        return Research(self.work/'origem',self.t['specs'],frames or self.t['frames'],self.t['chronos']['session_id'],
                        pop=12,minds=self.nets,**kw)
    def test_pesos(self):
        self.assertEqual(self.nets.report['parameters'],36500000)
        self.assertEqual(set(self.nets.nets),set(olimpo.NAMES)|{'chaos'})
        self.assertFalse(any(p.requires_grad for m in self.nets.nets.values() for p in m.parameters()))
        x=torch.zeros((3,8,43))
        for i in range(3):x[i,:,i]=1
        net=self.nets.nets['daedalus']
        with torch.inference_mode():
            self.assertEqual(olimpo.generate(net,x,olimpo.MARKETS),conjunto.rollout(net,x,olimpo.MARKETS)[1])
    def test_veto(self):
        import g3
        x=torch.zeros(3,8,43);x[:,:,0]=1;x[:,:,32]=1
        c=torch.zeros(3,6,23);c[:,:,0]=1;c[:,:,10]=1;c[:,:,17]=1
        self.assertTrue(g3.eligible(x,c).all())
        x[0,:,32]=.06;x[1,:,33]=1;x[2,:,34]=1
        self.assertTrue(all(y['acao']=='abster' and not y['executar'] for y in g3.shadow(self.nets.nets['chaos'],x,c)))
    def test_sem_futuro(self):
        frames=self.t['frames']
        class Prefix:
            def __len__(self):return 8
            def __getitem__(self,i):
                if not 0<=i<=7:raise AssertionError('fora do prefixo')
                return frames[i]
        e=self.engine(Prefix(),limit=0)
        e.step(7,0);v=snapshot(e,'running');r=e.close(7)
        self.assertEqual(len(v['lab112']['atores']),12)
        self.assertEqual(r['counts']['mv43'],12)
        self.assertFalse(r['orders_real'] or r['online_training'])
        self.assertGreater(r['counts']['embargo'],0)
        self.assertFalse(r['counts'].get('literature_read'))
    def test_financeiro(self):
        j=next(j for j in fromzip('propostas') if j['id']==6357)
        r=simulate(self.t,j,'original')
        self.assertEqual(r,next(x['result'] for x in fromzip('resultados') if x['id']==6357))
        self.assertFalse(r['valid']);self.assertEqual(D(r['unresolved']['qty']),D('0.00279'))
        x=features(self.t['frames'],7,'spot',self.t['specs'])
        self.assertGreater(D(screen('spot',x,20)['cost']),D(x['spread']))
    def test_arquivo_e_selo(self):
        e=self.engine(limit=1)
        for k in self.ks[:5]:e.step(k,k)
        end=self.ks[5]
        r=fechamento.closed(e,end,self.t,dict(mode='replay',branch='conjunto',started_ms=fechamento.now_ms(),source='b4c0720'))
        self.assertIsNone(r['audit'])
        p=e.out/'provisorio.json'
        p.write_text(p.read_text()+' ')
        with self.assertRaisesRegex(ValueError,'recibo'):fechamento.finalize(e.out,self.t)
        self.assertFalse((e.out/'relatorio.json').exists())
    def test_contexto_vencido(self):
        e=self.engine(limit=0)
        a=e.agents[1];e.k=101
        e.agora.rows[1]=dict(project=a.project['id'],market=a.market,asof=7,frame=7,state='queued')
        a.suggestion=(1,{})
        e.prepare_turn(a,{})
        self.assertIsNone(a.suggestion)
        self.assertEqual(e.agora.rows[1]['state'],'unapplied')
        e.close(e.k)
    def test_pareamento_sem_entrada(self):
        from campanha import evolution
        agents={str(i):dict(id=i,market='spot',account={'turns':4}) for i in [1,2,3]}
        agents['3']['account']['scheduled']=1
        (self.work/'cientistas.json').write_text(canonical(agents))
        (self.work/'selecao.json').write_text(canonical([dict(child=1,parents=[2,3])]))
        row=evolution(self.work)['matches'][0]
        self.assertEqual(row['peers'],[2]);self.assertEqual(row['scheduled'],0)
    def test_relogios_diferentes(self):
        p=self.work/'hf2_comum';ks=self.ks[:3]
        run_one(p,'hf2_comum',self.t,ks,ks[-1],pop=12,pack=False)
        with self.assertRaisesRegex(ValueError,'instantes|relógio'):
            compare_dirs({'hf2_comum':p},self.t,[7,32,ks[-1]],ks[-1])
    def crash(self,where):
        ks=self.ks[:6];src=self.work/'origem'
        def interrupt(tag):
            if tag==where:raise KeyboardInterrupt()
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(KeyboardInterrupt):
            run_one(src,'conjunto',self.t,ks,self.ks[6],pop=12,hook=interrupt,scope={'minds':self.nets})
        self.assertFalse((self.work/'RESULTADOS_origem.zip').exists())
        return src
    def test_antes_e_depois_do_selo(self):
        for where in ['antes_selo','depois_selo']:
            src=self.crash(where)
            with self.assertRaisesRegex(ValueError,'Faltam'):fechamento.recover(src,self.work/'dest')
            self.assertFalse((src/'relatorio.json').exists());src.rename(self.work/where)
    def test_recuperar_interrupcoes(self):
        # Usa a própria fita já validada no início da classe, sem repetir sua leitura em cada falha.
        for where in ['depois_close','durante_auditoria','durante_zip']:
            src=self.crash(where);dest=self.work/(where+'_recuperado')
            before={p.name:fechamento.sha(p) for p in src.iterdir() if p.is_file()}
            with patch('fechamento.recorded',return_value=(self.t,self.ks)),patch('agora.invoke',side_effect=AssertionError('reenvio')),contextlib.redirect_stdout(io.StringIO()):
                r=fechamento.recover(src,dest)
            self.assertTrue(r['audit']['passed'] and r['recovered'])
            self.assertEqual(r['status'],'reconstruido_offline')
            self.assertEqual(before,{p.name:fechamento.sha(p) for p in src.iterdir() if p.is_file()})
            for key in ['oracle.jsonl','episodios.jsonl','agendados.jsonl','contratos.json','api.json']:
                self.assertEqual(before[key],fechamento.sha(dest/key))
            with zipfile.ZipFile(dest.parent/('RESULTADOS_'+dest.name+'.zip')) as z:self.assertIsNone(z.testzip())
            src.rename(self.work/where)
