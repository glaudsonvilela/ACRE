"""Cobertura das duas coleções, rotas, tempo, filtros e bloqueio de dados ausentes."""
from pathlib import Path
import tempfile,unittest
from collections import Counter
import acervo,biblioteca as b
from pesquisa import reading,Research
from r111_paper import fixture,validate_tape,digest
from r1115_execution import upgrade,validate
from verificar import verify
from fechamento import verify_lab

class Catalogo(unittest.TestCase):
    def test_fontes_distintas(self):
        self.assertEqual(len({d['fonte'] for d in b.DOCS}|{d['origem'] for d in acervo.DOCS}),84)
        self.assertEqual(len(acervo.source()['rows']),449)
        for d in b.DOCS:
            self.assertFalse(d['ensino'] or d['promovido'])
            self.assertTrue(d['hipotese'] and d['limite'] and d['refutacao'] and d['dados'])
            self.assertIsNone(d['pagina'])
            self.assertEqual(b.search(d['id'],'2026-12-14')[0]['id'],d['id'])
    def test_consulta(self):
        for q,code in [('swing trade','G001'),('day trader','G071'),('negociações','G072'),('blockchain','G031'),
                       ('on-chain MVRV','G061'),('BTC hedge','G022'),('uniswap v3','G042'),('funding','G026'),('sobreajuste','G051')]:
            with self.subTest(q=q):self.assertEqual(acervo.full_search(q,'2026-12-14')[0]['id'],code)
        self.assertEqual(acervo.full_search('swing trade','2026-12-12'),[])
        self.assertEqual(b.search('    ','2026-12-14'),[])
    def test_temporal(self):
        self.assertIsNone(b.choose('fluxo',2,0,b.START-1,'conjunto'))
        self.assertIsNotNone(b.choose('fluxo',2,0,b.START,'conjunto'))
        for mode in ['genius12','genius12_rotativo','sem_busca','sessao','vazio']:
            self.assertIsNone(b.choose('fluxo',2,0,b.START,mode))
        self.assertEqual(b.wording('taxas',1,0,b.START,'genius12'),'taxas')
    def test_alcance(self):
        new=set()
        old=set()
        for topic in b.ANGLES:
            for actor in range(1,101):
                for i in range(12):
                    doc=b.choose(topic,actor,i,b.START,'conjunto')
                    if doc:new.add(doc['id'])
                    else:
                        q=b.wording(topic,actor,i,b.START,'conjunto')
                        old.add(reading(q,'2026-12-14')[0]['id'])
        self.assertEqual(new,set(b.INDEX))
        self.assertEqual(old,{d['id'] for d in acervo.DOCS})
    def test_seguranca_dados(self):
        t=fixture(10);f=t['frames'];specs=t['specs']
        def gate(i,m='spot'):return b.gate(b.INDEX[i],m,upgrade(dict(market=m,signal='momentum1',hold=8)),f,8,specs)
        for code in set(b.INDEX)-b.FILTERS:self.assertIsNone(gate(code))
        self.assertIsNone(gate('G006'))
        self.assertIsNone(gate('G021'))
        self.assertIsNone(gate('G021','cm'))
        self.assertIsNone(gate('G026'))
        for i in [7,8]:f[i]['quotes']['spot'].update(trade_count=i,buy_volume=str(i),sell_volume='0')
        for code in b.FILTERS:
            m='um' if code in ('G021','G026') else 'spot'
            pred=gate(code,m)
            self.assertIsNotNone(pred)
            validate(upgrade(dict(market=m,signal=['if',pred,'momentum1','0'],hold=16)))
        f[8]['quotes']['spot']['asks'].pop()
        for code in ('G016','G019'):self.assertIsNone(gate(code))
    def test_fechamento(self):
        t=fixture(210)
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);e=Research(d,t['specs'],t['frames'],t['commitment'],pop=28,seconds=160,limit=0)
            for i in range(8):e.step(8+20*i,20*i)
            r=e.close(209)
            self.assertTrue(verify(d,t,r)['passed'])
            self.assertTrue(verify_lab(d,r,t)['markets'])
            self.assertGreater(r['biblioteca']['novas_distintas'],0)
            r['biblioteca']['novas_distintas']+=1
            with self.assertRaises(ValueError):verify_lab(d,r,t)
