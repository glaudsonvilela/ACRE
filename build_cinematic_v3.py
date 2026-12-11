"""Reproducible overlay of original R6 Cinematic (no replacing original HTML)."""
from pathlib import Path
import argparse, hashlib
EXPECTED=''
def build(source,dest):
    s=source.read_text()
    def rep(old,new):
        nonlocal s
        if old not in s:raise ValueError('R6 source mismatch: '+old[:120])
        s=s.replace(old,new)
    rep('Research campus · edição de apresentação · telemetria ATHENA ST040 R6 · METIS','Research campus · AGORA V3 · laboratório PAIDEIA / economia fiscal')
    rep('<option value="neutral">Área comum</option>','<option value="neutral">Área comum</option><option value="agora">AGORA · Leilões</option><option value="fiscal">Tesouro · Fiscal</option>')
    rep("{id:'neutral',name:'Área comum · sem pesquisa no ciclo',x:35,z:62,w:93,d:39,c:0x6d7d89}","{id:'neutral',name:'Área comum · sem atividade',x:35,z:62,w:29,d:39,c:0x6d7d89},{id:'agora',name:'AGORA · Bolsa de inteligência',x:67,z:62,w:29,d:39,c:0xd7ba76},{id:'fiscal',name:'Tesouro · Administração fiscal',x:99,z:62,w:29,d:39,c:0x60bfa9}")
    rep("const acts={instrument:","const acts={auction:'agora',tax:'fiscal',instrument:")
    rep("const anames={instrument:","const anames={auction:'Lance / consulta adjudicada',tax:'Fechamento fiscal',instrument:")
    rep("function northDoors(r){return r.id==='neutral'?[{x:r.x+15.75,w:6.5},{x:r.x+61.75,w:6.5}]:r.id==='hiring'?[{x:r.x+r.w*.31,w:r.w*.38}]:[];}","const southRow=id=>['hiring','agora','fiscal'].includes(id);function northDoors(r){return r.id==='neutral'?[{x:r.x+r.w*.31,w:r.w*.38}]:southRow(r.id)?[{x:r.x+r.w*.31,w:r.w*.38}]:[];}")
    # Only within script (the string `id==='hiring'` is not used in the old replay data).
    rep("if(id==='hiring')wall", "if(southRow(id))wall")
    rep("else if(id==='hiring'){add(x+.42", "else if(southRow(id)){add(x+.42")
    rep("if(r.id==='neutral'||r.id==='hiring')", "if(r.id==='neutral'||southRow(r.id))")
    rep("r.id==='hiring'?2.0", "southRow(r.id)?2.0")
    rep("r.id==='hiring'?17.6", "southRow(r.id)?17.6")
    rep("r.id==='hiring'?r.z+r.d-6.4", "southRow(r.id)?r.z+r.d-6.4")
    rep("if(id==='hiring'){for(const door", "if(southRow(id)){for(const door")
    rep("id==='hiring'?5.25:3.80", "southRow(id)?5.25:3.80")
    rep("if(id!=='hiring')box", "if(!southRow(id))box")
    rep("id==='hiring'?2:6.5", "southRow(id)?2:6.5")
    rep("id==='hiring'?d-19.5:d-8.5", "southRow(id)?d-19.5:d-8.5")
    rep("id==='hiring'?2.05:6.55", "southRow(id)?2.05:6.55")
    rep("zz=id==='hiring'?z+d-4.45:z+1.95", "zz=southRow(id)?z+d-4.45:z+1.95")
    rep("r.id==='neutral'?142:60", "r.id==='neutral'?70:60")
    # Resize lounge furniture to stay within existing building and obstacle geometry.
    rep("for(let j=0;j<4;j++){let bx=r.x+2+j*23", "for(let j=0;j<1;j++){let bx=r.x+2+j*23")
    rep("for(let j=0;j<4;j++)add(x+2+j*23", "for(let j=0;j<1;j++)add(x+2+j*23")
    rep("sign(x+42,z+.48,29,'ATHENA','CIÊNCIA · CONHECIMENTO · INOVAÇÃO',0x70b9ad,2.7);", "")
    rep("for(let j=0;j<4;j++){let bx=x+2+j*23", "for(let j=0;j<1;j++){let bx=x+2+j*23")
    rep("for(let j=0;j<4;j++){let bx=x+5+j*21.3", "for(let j=0;j<1;j++){let bx=x+5+j*21.3")
    rep("for(let j=0;j<4;j++)box(x+4+j*22.0", "for(let j=0;j<1;j++)box(x+4+j*22.0")
    rep("sign(x+7.5,z+.48,14,tt[0],tt[1],c,1.8)", "sign(x+w/2,z+.48,w-1.6,tt[0],tt[1],c,3.8)")
    rep("hiring:['09 · CONTRATAÇÃO','SYNERGY / ACORDOS TEMPORÁRIOS','dag'],neutral:", "hiring:['09 · CONTRATAÇÃO','SYNERGY / ACORDOS TEMPORÁRIOS','dag'],agora:['10 · AGORA','LEILÃO / COMMIT-REVEAL / ESCROW','graph'],fiscal:['11 · TESOURO','IMPOSTO / LIQUIDEZ / FUNDOS','formula'],neutral:")
    rep("else if(id==='oracle'){for(let i=0;i<3;i++)rack", "else if(id==='agora'||id==='fiscal'){const titles=id==='agora'?['LANCES','CLEARING','ESCROW']:['PESQUISA','GERAÇÕES','ACESSO'];for(let j=0;j<3;j++)desk(x+1+j*9.4,z+d-5,8.2,2,c,titles[j],j===1?'graph':'formula');let tx=x+w/2,tz=z+d-12;box(tx-4,tz-1.8,8,3.6,.25,woodMat,1.1);ring(tx,tz,3.0,c,.28,.07);panel(tx,2.8,tz,7,3,id==='agora'?'MERCADO DE INTELIGÊNCIA':'FUNDO FISCAL',id==='agora'?'SEGUNDO PREÇO · DADOS NO PAINEL':'40 / 30 / 20 / 10 · REGRA',c,id==='agora'?'code':'formula');}else if(id==='oracle'){for(let i=0;i<3;i++)rack")
    # Real links and state-only economic areas; no fake science from scene décor.
    rep("buildTeams(v);for(const cs", "if(v.agora_v3){links=[];for(const q of v.agora_v3.links||[])if(positions.has(q.from)&&positions.has(q.to))links.push({a:q.from,b:q.to,c:0x62ffe3});for(const p of positions.values()){if(p.room==='agora')links.push({a:p.a.id,room:'agora',c:0xffd176});if(p.room==='fiscal')links.push({a:p.a.id,room:'fiscal',c:0x62cbb0});}}buildTeams(v);for(const cs")
    rep("function refreshUI(){if(!f)return;", "function refreshUI(){if(!f)return;refreshAgoraV3();")
    rep("['Créditos digitais',num(a.credits)]", "['Créditos digitais',num(a.credits)]")
    rep("const team=teamGroups.get(teamOwner())||[];if(team.length)pairs.push", "if(a.v3)for(const [k,v] of Object.entries(a.v3))pairs.push([{balance:'Saldo (energia)',paid:'Custo API',tax:'Imposto pago',reward:'Recompensas',wins:'Participações vencedoras',loss:'Perdas compensáveis',checks:'Verificações em ações'}[k]||k,num(v)]);const team=teamGroups.get(teamOwner())||[];if(team.length)pairs.push")
    rep("<aside class=\"side\"><section", '''<aside class="side"><section class="section" id="agoraV3Panel" hidden><h2>AGORA V3 · observatório econômico</h2><div class="muted" id="v3mode">Aguardando telemetria fiscal</div><div class="detail" id="v3numbers"></div><div class="chartlabel">Liquidez / oferta total</div><canvas class="chart" id="v3liq"></canvas><div class="chartlabel">Gini das carteiras</div><canvas class="chart" id="v3gini"></canvas><div class="chartlabel">Tarifa indicativa (energia)</div><canvas class="chart" id="v3price"></canvas><div class="chartlabel">Impostos acumulados</div><canvas class="chart" id="v3tax"></canvas><div class="chartlabel">PoK aprovados acumulados</div><canvas class="chart" id="v3pok"></canvas><h2 style="margin-top:15px">Bolsa de inteligência · última rodada</h2><div id="v3auction" class="detail"></div><h2 style="margin-top:15px">Fundos fiscais</h2><div class="detail" id="v3funds"></div><h2 style="margin-top:15px">Ranking · carteiras reais</h2><div id="v3wallets"></div><p class="foot">PoK = validação no banco finito; ACI-C não avaliado neste laboratório. Mérito operacional não equivale a criatividade. As salas são representação visual dos eventos; não condicionam o acesso nem a pesquisa. ATHENA R6 e replay histórico preservados.</p></section><section''')
    rep("function refreshEconomy(){", '''function refreshAgoraV3(){const e=f?.agora_v3,root=$('agoraV3Panel');root.hidden=!e;document.body.classList.toggle('v3active',!!e);if(!e)return;const fmt=x=>Number.isFinite(x)?x.toLocaleString('pt-BR',{maximumFractionDigits:2,minimumFractionDigits:2}):'—';const timefmt=x=>Math.floor(x/60)+':'+String(Math.floor(x%60)).padStart(2,'0');function rows(id,items){const el=$(id);el.replaceChildren();for(const [k,v] of items){const a=document.createElement('span'),b=document.createElement('b');a.textContent=k;b.textContent=String(v);el.append(a,b)}}text('v3mode',f.mode+' · população fixa · SOCRATES congelado · '+e.phase);rows('v3numbers',[['Tempo',timefmt(e.elapsed)+' / '+timefmt(e.duration)],['Liquidez',pct(e.liquid)],['Gini',Number(e.gini).toFixed(4)],['Tesouro',fmt(e.treasury)],['Oferta monetária',fmt(e.total)],['Escrow',fmt(e.escrow)],['Preço indicativo',fmt(e.price)],['Oferta (teto/min)',num(e.supply)],['Demanda última rodada',num(e.demand)],['Consultas',num(e.calls)+' / '+num(e.api_quota)],['Produtivas',num(e.productive)],['PoK aprovados',num(e.pok)+' / '+num(e.completed)],['Verificações concluídas',num(e.checks)],['Experimentos locais com mérito',num(e.local_probes)],['Ações',num(e.actions)],['Maior participação no acesso',pct(e.top_win_share)],['Imposto acumulado',fmt(e.tax)],['Fechamentos fiscais',num(e.tax_period)],['Próximo fechamento',timefmt(e.next_fiscal)],['Último imposto',fmt(e.last_tax?.collected/100)],['Energia conservada',e.conserved?'SIM':'NÃO']]);const a=e.auction;rows('v3auction',a?[['ID',a.id],['Estado',a.status],['Problema',a.scope],['Tipo',a.kind],['Vencedoras',a.winner.map(x=>'#'+x).join(', ')],['Preço',fmt(a.price)],['Reserva',fmt(a.reserve)],...a.bids.slice(0,5).map(b=>[b.scope+' · '+b.members.map(x=>'#'+x).join(','),fmt(b.bid)])]:[['Estado','Sem leilão liquidado/adjudicado']]);rows('v3funds',[['Pesquisa 40%',fmt(e.funds.research)],['Gerações 30%',fmt(e.funds.birth)],['Acesso 20%',fmt(e.funds.access)],['Emergência 10%',fmt(e.funds.emergency)]]);const w=$('v3wallets');w.replaceChildren();const max=Math.max(1,...f.ants.map(a=>a.v3?.balance||0));for(const a of [...f.ants].sort((a,b)=>b.v3.balance-a.v3.balance||a.id-b.id)){let r=document.createElement('div'),label=document.createElement('span'),b=document.createElement('b'),bar=document.createElement('div'),fill=document.createElement('i');r.className='v3wallet';label.textContent='#'+a.id+' · '+a.v3.wins+' vitória(s)';b.textContent=fmt(a.v3.balance);bar.append(fill);fill.style.width=100*a.v3.balance/max+'%';r.append(label,b,bar);r.onclick=()=>{selected=a.id;$('search').value=a.id;inspect()};w.append(r)}for(const [id,key,c,ratio] of [['v3liq','liquidity','#75d6b5',true],['v3gini','gini','#dbb477',true],['v3price','price','#d2ad66',false],['v3tax','tax','#a6a6e6',false],['v3pok','pok','#78c9b1',false]])chart(id,e.history||[],key,c,ratio);}
function refreshEconomy(){''')
    # Label unsupported original indicators instead of treating absent data as 0.
    rep("</style></head>", '''.v3wallet{display:grid;grid-template-columns:1fr auto;gap:5px;padding:7px 0;border-bottom:1px solid #304650;cursor:pointer;font-size:11px}.v3wallet div{grid-column:1/-1;height:5px;border-radius:3px;background:#2e4552;overflow:hidden}.v3wallet i{display:block;height:100%;background:#65c7b4}.v3wallet b{color:#d4f0e8}.v3active .side section:has(#synergyProfile),.v3active .side section:has(#hephaestusProfile),.v3active .side section:has(#geniusProfile),.v3active .side section:has(#metisProfile){display:none}.v3active .side section:has(#chUseful){display:none}.v3active .teamControls{display:none}.v3active .metric:has(#useful),.v3active .metric:has(#cases){display:none}.v3active .metrics{grid-template-columns:repeat(4,minmax(0,1fr))}.v3active #agoraV3Panel .detail{margin-top:10px}.v3active #agoraV3Panel b{max-width:160px;overflow-wrap:anywhere;text-align:right}.v3active #activity{font-size:13px}.v3active #activity:after{content:' (não avaliado)';font-size:9px}</style></head>''')
    dest.write_text(s)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('dest',type=Path);a=p.parse_args();build(a.source,a.dest)
