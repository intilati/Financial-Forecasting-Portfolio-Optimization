'use strict'
const $=k=>document.getElementById(k),root=$('root')
const fmt=(v,n=2)=>v==null?'—':v.toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n})
const pct=(v,n=2)=>v==null?'—':fmt(v*100,n)+'%',money=(x,n=0)=>'$'+fmt(x,n),bp=x=>fmt(x,1)+' bp'
const month=s=>new Date(s+'-02T00:00:00Z').toLocaleString('en-US',{month:'short',year:'numeric',timeZone:'UTC'})
const names=['Comparison','Decision replay','Publication audit','Robustness']
const titles=['Portfolio comparison','Inside one decision','Publication audit','Costs and uncertainty']
const base=['v3','v2','v1','momentum','equal'],keys=base.concat(['blend','off','price'])
const colors=['#007568','#526fc5','#9967b2','#cf6a11','#284553','#7d8f37','#b4436f','#957051']
const color=k=>colors[keys.indexOf(k)]
const card=(k,v,t)=>'<article class="box card"><div class="k">'+k+'</div><div class="value">'+v+'</div><small>'+t+'</small></article>'
const box=(h,body)=>'<article class="box"><h2>'+h+'</h2>'+body+'</article>'
const row=(a,b)=>'<div class="row">'+a+b+'</div>'
const line=(a,b)=>'<div class="line"><span>'+a+'</span><b>'+b+'</b></div>'
const tip=t=>'<aside class="tip">'+t+'</aside>'
const grid=(a,b)=>'<div class="split">'+a+b+'</div>'
const table=(cols,body)=>'<div class="scroll"><table><thead><tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+body.map(r=>'<tr class="'+(r[0]==='Strata V3'?'pick':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
const sub=t=>'<div class="sub">'+t+'</div>'
const chart=id=>'<div class="chart" id="'+id+'"></div>'
const axis={fixedrange:true,automargin:true,gridcolor:'#e6eeea',zerolinecolor:'#9ab0aa'}
function draw(id,traces,h,more={}){
 Plotly.newPlot(id,traces,{margin:{t:16,r:20,l:53,b:30},font:{family:'system-ui, sans-serif',color:'#536971',size:11},height:h,showlegend:false,hovermode:'x unified',xaxis:{...axis,showgrid:false},yaxis:axis,...more},{displayModeBar:false,responsive:true,scrollZoom:false})
}
let db,phase='evaluation',f,s,tab=0,which=0,drawdown=false,fee=5
const active=new Set(base)
function overview(){
 const v=f.v3,delta=v.end-f.momentum.end
 const cards=card('V3 net return',pct(v.total),'Cumulative after costs')+card('Ending value',money(v.end),'Started with $100,000')+card('Annual growth',pct(v.growth),'Monthly compounding')+card('Largest decline',pct(v.dd),'From a month-end peak')
 const tools='<div class="tabs"><button id="wealth">Wealth</button><button id="draw">Drawdown</button></div>'
 const choose='<div class="legend">'+keys.map(k=>'<label><input type="checkbox" style="accent-color:'+color(k)+'" value="'+k+'" '+(active.has(k)?'checked':'')+'>'+s.names[k]+'</label>').join('')+'</div>'
 const chartBox=box(row('<span>Growth of $100,000</span>',tools),choose+chart('lines')+row(sub('Monthly marks · 5 bp per dollar traded'),'<button id="image">↓ Plot PNG</button>'))
 const leaders=[...base].sort((a,b)=>f[b].total-f[a].total)
 const bars='<div class="slab">'+leaders.map(k=>row('<span><i class="dot" style="background:'+color(k)+'"></i>'+s.names[k]+'</span>','<b>'+pct(f[k].total)+'</b>')+'<div class="bar"><div style="background:'+color(k)+';width:'+Math.max(1,100*f[k].total/f[leaders[0]].total)+'%"></div></div>').join('')+'</div>'
 const explanation=phase==='evaluation'?'V3 finished '+money(delta,2)+' ahead of momentum. With trading costs set to zero, momentum led.':'V1 monthly led in the development year. The study keeps the same rules for the later evaluation.'
 const summary=box('Cumulative return',sub('Five headline strategies')+bars+'<p>'+explanation+'</p>')
 root.innerHTML='<div class="cards">'+cards+'</div>'+grid(chartBox,summary)+tip('<b>What changed in V3?</b> Only public filings can drive a decision. V1 and V2 are monthly adaptations trained on the same filings. The original daily backtests used different data and dates.')+
 box('After-cost results',sub('The remaining three rows help isolate the contribution of the model and its inputs.')+table(['Strategy','Net return','Annual growth','Worst fall','Sharpe','Annual turnover','Fees','End value'],keys.map(k=>{let r=f[k];return [s.names[k],pct(r.total),pct(r.growth),pct(r.dd),fmt(r.sharpe),fmt(r.turnover)+'×',money(r.fees,2),money(r.end,2)]})))
 function update(){
  $('wealth').classList.toggle('active',!drawdown);$('draw').classList.toggle('active',drawdown)
  const dates=[s.months[0].entry.slice(0,10),...s.months.map(q=>q.exit.slice(0,10))]
  draw('lines',Array.from(active).map(k=>{let peak=100000;const y=[100000,...s.paths[k].map(r=>r.net)].map(x=>{peak=Math.max(peak,x);return drawdown?x/peak-1:x})
  return {x:dates,y,mode:'lines',name:s.names[k],line:{color:color(k),width:k==='v3'?3:1.65},hovertemplate:drawdown?'%{y:.2%}':'%{y:$,.2f}'}
  }),270,{yaxis:{...axis,tickformat:drawdown?'.1%':'$~s'},annotations:active.size?[]:[{text:'Select a strategy above',showarrow:false}]})
 }
 $('wealth').onclick=()=>{drawdown=false;update()};$('draw').onclick=()=>{drawdown=true;update()}
 root.querySelectorAll('input').forEach(t=>t.onchange=()=>{if(t.checked)active.add(t.value);else active.delete(t.value);update()})
 $('image').onclick=()=>Plotly.downloadImage('lines',{format:'png',width:1200,height:640,filename:'Strata-'+phase})
 update()
}
function selector(){return row('<h2>Holding month</h2>','<div class="row"><button id="back" aria-label="Previous month">←</button><select id="choice" aria-label="Holding month">'+s.months.map((o,j)=>'<option value="'+j+'" '+(which===j?'selected':'')+'>'+month(o.month)+'</option>').join('')+'</select><button id="next" aria-label="Next month">→</button></div>')}
function connect(){
 $('choice').onchange=e=>{which=+e.target.value;refresh()}
 $('back').onclick=()=>{which=(which+s.months.length-1)%s.months.length;refresh()}
 $('next').onclick=()=>{which=(which+1)%s.months.length;refresh()}
}
function steps(o){
 return '<div class="steps">'+[['Last reported month',month(o.asof),'All 11 funds'],['Usable from',o.available.slice(0,10),'Publication buffer passed'],['Decision',o.cut.slice(0,10),'18:00 New York'],['Execution',o.entry.slice(0,10),'Month-end NAV assumption']].map(z=>'<div>'+sub(z[0])+'<b>'+z[1]+'</b>'+sub(z[2])+'</div>').join('')+'</div>'
}
function replay(){
 const o=s.months[which],p=s.paths.v3[which]
 const detail=box('Account movement',line('Starting wealth',money(p.start,2))+line('Traded',money(p.turn*p.start,2))+line('Fees',money(p.fee,2))+line('Net return',pct(p.ret))+line('Ending wealth',money(p.net,2))+line('Return disclosed by',o.outcome_available.slice(0,10))+sub('Settled using the realized monthly return. The model never sees these account values.'))
 const state=s.assets.map((t,i)=>[t,db.funds[t][2],fmt(o.rank_estimate[i],3),fmt(o.scores.v3[i]*10000,2),pct(o.targets.v3[i]),pct(o.targets.off[i]),pct(o.outcome[i]),'<a target="_blank" rel="noopener noreferrer" href="https://www.sec.gov/Archives/edgar/data/1064641/'+o.accessions[i].replaceAll('-','')+'/primary_doc.xml">SEC filing ↗</a>'])
 root.innerHTML='<article class="box">'+selector()+steps(o)+'</article>'+grid(box('Target allocation',sub('V3 in green · matched allocation without predictions in gray')+chart('weights')),detail)+
 tip('For every $100, V3 assigns $40 to equal weighting, $40 to momentum and $20 to a constrained model allocation. The score changes the optimizer’s target. It is a preference expressed in basis points, not a forecast of profit.')+
 box('Decision record',sub('SEC links point to the last report used. Realized returns appear only for evaluation.')+table(['Ticker','Sector','Rank estimate','Score (bp)','V3 target','Signal off','Realized','Source'],state))+
 box('What contributed to the score?',row(sub('Select a fund to inspect the strongest linear contributions before clipping.'),'<select id="ticker" aria-label="Fund">'+s.assets.map(t=>'<option>'+t+'</option>').join('')+'</select>')+'<div id="drivers"></div>')
 draw('weights',['v3','off'].map(k=>({type:'bar',x:s.assets,y:o.targets[k],name:s.names[k],marker:{color:k==='v3'?color('v3'):'#bdc9cc'}})),240,{barmode:'group',yaxis:{...axis,tickformat:'.0%'},xaxis:{...axis,showgrid:false,tickangle:-36}})
 function explain(){
 const j=$('ticker').selectedIndex
 const rows=o.components[j].map((v,i)=>[db.columns[i],v,o.inputs[j][i],o.coefficients[i]]).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,5)
 $('drivers').innerHTML=table(['Model input','Raw value','Coefficient','Contribution'],rows.map(a=>[a[0],fmt(a[2],5),fmt(a[3],5),fmt(a[1],5)]))+sub('All contributions plus the intercept give '+fmt(o.rank_estimate[j],5)+'. For units see docs/methods.md.')
 }
 $('ticker').onchange=explain;explain();connect()
}
function audit(){
 const a=db.audit.checks[phase],o=s.months[which]
 root.innerHTML='<div class="cards">'+card('Decisions replayed',s.months.length+' / '+s.months.length,'Truncated filing history')+card('Funds',11,'Fixed initial cohort')+card('Largest weight error',a.max_weight_error.toExponential(1),'Absolute weight fraction')+card('Largest cash error','$'+a.cash_error_usd.toExponential(1),'Independent ledger')+'</div>'+
 '<article class="box">'+selector()+steps(o)+'<p>Only '+a.decisions[which].visible_filings+' of the 319 filings were available. The '+month(o.month)+' return becomes eligible on '+o.outcome_available.slice(0,10)+'. Its value cannot enter this decision.</p></article>'+
 tip('<b>When does information count?</b> Start from the later of the SEC filing date and local acceptance date. Wait a full calendar day. Use the quarter only when all eleven funds are eligible. Training labels pass the same check.')+
 box('Annual model training',sub('The model is refitted for the January holding month. A longer target takes more time to become observable.')+table(['Fit year','Horizon','Training months','Excluded','Last training month','Last label end','Label usable','Fit cutoff'],Object.entries(s.splits).flatMap(([yr,group])=>Object.values(group).map(q=>[yr,q.horizon+' mo',q.months,q.excluded,q.last,q.latest_label,q.available.slice(0,10),q.cutoff.slice(0,10)]))))+
 box('Decision calendar',table(['Holding period','Input history ends','Last release usable','Decision','Entry','Exit','Outcome usable'],s.months.map(q=>[q.month,q.asof,...['available','cut','entry','exit','outcome_available'].map(h=>q[h].slice(0,10))])))+
 tip('These tests verify information timing against the archived filings. They cannot guarantee a future return or establish a tradable fill at net asset value.')
 connect()
}
function robustness(){
 const b=s.comparisons.off[0]
 root.innerHTML=box('Cost sensitivity',row(sub('Fees are applied to both sales and purchases. Targets stay fixed.'),'<div class="tabs">'+[0,5,10,25].map(n=>'<button data-fee="'+n+'" class="'+(fee===n?'active':'')+'">'+n+' bp</button>').join('')+'</div>')+chart('costPlot'))+
 tip('<b>Primary test.</b> Switching on the V3 score changed annualized certainty equivalent by '+bp(b.effect)+'. The paired 95% interval runs from '+bp(b.low)+' to '+bp(b.high)+'. '+(b.low<=0&&b.high>=0?'Both gains and losses are consistent with this sample.':'This is a short historical sample.'))+
 box('V3 relative to each comparator',sub('Annualized utility uses 12 × (mean monthly return − 2.5 × sample variance). Intervals resample paired three-month blocks 5,000 times.')+
 table(['Comparator','Utility difference','95% lower','95% upper','Comparator rank IC'],keys.slice(1).map(k=>{const q=s.comparisons[k][0];return [s.names[k],bp(q.effect),bp(q.low),bp(q.high),fmt(f[k].ic,3)]})))+
 box('Forecast versus outcome',sub('V3 mean rank correlation is '+fmt(f.v3.ic,3)+'. A value near zero indicates weak ranking skill. The model is only one component of the portfolio.')+chart('icPlot'))+
 tip('The study covers one family of US sector ETFs with delayed quarterly reports. It does not test intraday fills, market impact or taxes. Returns are calculated at monthly intervals.')
 root.querySelectorAll('[data-fee]').forEach(t=>t.onclick=()=>{fee=+t.dataset.fee;robustness()})
 draw('costPlot',[{type:'bar',orientation:'h',x:base.map(k=>s.costs[k][fee]),y:base.map(k=>s.names[k]),text:base.map(k=>pct(s.costs[k][fee])),textposition:'auto',marker:{color:base.map(color)},hovertemplate:'%{x:.2%}<extra></extra>'}],225,{xaxis:{...axis,tickformat:'.0%'},yaxis:{...axis,autorange:'reversed'},hovermode:'closest'})
 draw('icPlot',[{type:'bar',x:s.months.map(o=>o.month),y:s.months.map(o=>o.ic.v3),marker:{color:s.months.map(o=>o.ic.v3>0?'#087365':'#ca7244')},name:'Rank IC'}],215,{yaxis:{...axis,range:[-1,1]}})
}
function refresh(){
 s=db.studies[phase];f=s.metrics
 document.querySelector('h1').textContent=titles[tab]
 $('scope').textContent=month(s.months[0].month)+' – '+month(s.months.at(-1).month)+'  ·  '+s.months.length+' monthly decisions  ·  '+(phase==='evaluation'?'Historical evaluation':'Development sample')
 $('run').textContent=s.run
 document.querySelectorAll('nav button').forEach((b,i)=>b.classList.toggle('active',tab===i))
 document.querySelectorAll('[data-p]').forEach(b=>b.classList.toggle('active',b.dataset.p===phase))
 ;[overview,replay,audit,robustness][tab]()
}
try{
 db=JSON.parse($('study').textContent)
 document.querySelector('nav').innerHTML=names.map(n=>'<button>'+n+'</button>').join('')
 document.querySelectorAll('nav button').forEach((b,i)=>b.onclick=()=>{tab=i;refresh()})
 document.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{phase=b.dataset.p;which=0;refresh()})
 $('download').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([db.csv],{type:'text/csv'}));a.download='strata-v3-performance.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)}
 refresh()
}catch(e){root.textContent='Study unavailable. Open the original Dashboard.html in a browser, or rebuild it with python lab.py report.'}
