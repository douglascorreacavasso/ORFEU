'use strict';
const A=Autotelic,$=id=>document.getElementById(id),canvas=$('world'),ctx=canvas.getContext('2d');
const storageKey='cain-autotelic-v1';let s=freshState(),running=false,eraser=false,mode='learn',yaw=.65,pitch=.35,zoom=1,drag=null,projected=[],lastTick=0,lastPaint=0,lastSave=0;
let saveBlocked=false,recoveryRaw=null,batchEnd=null,sessionRevision=0,lastPulse=0;
const INPUT_LIMIT=120,INPUT_BYTES=20*1024*1024,INPUT_TURNS=25;let inboxQueue=[],inboxBusy=false,flight=null,flightFlash=0;
function freshState(){const next=A.state(Date.now());next.scienceEnabled=true;return next;}
function protection(message){saveBlocked=true;$('saveStatus').textContent=message+' · Sessão protegida. Exporte o conteúdo anterior ou importe uma cópia válida.';$('recover').hidden=recoveryRaw===null;$('run').disabled=true;$('step').disabled=true;$('more').disabled=true;$('batch100').disabled=true;}
function unlock(){saveBlocked=false;recoveryRaw=null;$('recover').hidden=true;$('run').disabled=false;$('step').disabled=false;$('more').disabled=false;$('batch100').disabled=false;}
function restoreSession(raw){
 const next=A.restore(raw);
 if(!Number.isSafeInteger(next.seed)||next.seed<1||next.seed>4294967295)throw Error('Semente inválida.');
 for(const k of Object.keys(A.state().stats))if(!Number.isSafeInteger(next.stats?.[k])||next.stats[k]<0)throw Error('Contador inválido: '+k);
 if(!Number.isSafeInteger(next.more)||next.more<0||next.more>500)throw Error('Impulso inválido.');
 if(next.goal&&(!Number.isInteger(next.goal.axis)||next.goal.axis<0||next.goal.axis>=A.DIM||!Number.isFinite(next.goal.progress)))throw Error('Meta inválida.');
 if(next.stimulus&&!A.setStimulus({},{...next.stimulus.features}))throw Error('Estímulo inválido.');
 if(next.trace.some(t=>!t||typeof t.key!=='string'||typeof t.reason!=='string'))throw Error('Registro inválido.');
 if(!Array.isArray(next.inbox)||next.inbox.length>INPUT_LIMIT)throw Error('Histórico de entradas inválido.');
 const ids=new Set();
 for(const row of next.inbox){
  if(!row||!Number.isSafeInteger(row.id)||row.id<1||ids.has(row.id)||typeof row.name!=='string'||row.name.length>180||!Number.isSafeInteger(row.bytes)||row.bytes<0||row.bytes>INPUT_BYTES||!['queued','reading','flying','ready','metadata','error','interrupted'].includes(row.status)||!Number.isSafeInteger(row.exposures)||row.exposures<0)throw Error('Entrada inválida.');
  ids.add(row.id);
  if(row.enabled===undefined)row.enabled=true;if(typeof row.enabled!=='boolean')throw Error('Estado de estímulo inválido.');
  for(const k of ['evaluated','decisionChanges']){if(row[k]===undefined)row[k]=0;if(!Number.isSafeInteger(row[k])||row[k]<0||row[k]>row.exposures)throw Error('Contador de entrada inválido.');}if(row.decisionChanges>row.evaluated)throw Error('Contador de decisão inválido.');
  if(row.preview&&(!/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(row.preview)||row.preview.length>20000))throw Error('Miniatura inválida.');
  if(row.text!==undefined&&(typeof row.text!=='string'||row.text.length>6000))throw Error('Texto de entrada inválido.');
  if(row.visual!==undefined&&!A.validVisual(row.visual))throw Error('Mapa visual inválido.');
  if(row.status==='ready'){
   if(row.kind==='image'&&!A.setStimulus({},row.features))throw Error('Imagem de entrada inválida.');
   if(row.kind==='text'&&(!Array.isArray(row.signal)||row.signal.length!==2||!row.signal.every(x=>Number.isFinite(x)&&x>=0&&x<=1)))throw Error('Sinal de entrada inválido.');
   if(!['image','text'].includes(row.kind))throw Error('Tipo de entrada inválido.');
  }
  if(['queued','reading','flying'].includes(row.status)){row.status='interrupted';row.detail='Recepção interrompida ao fechar ou trocar a sessão; envie o arquivo novamente.';}
 }
 if(!next.inbox.some(x=>x.id===next.activeInput&&x.status==='ready'&&x.enabled)){next.activeInput=null;next.inputSignal=null;if(next.inbox.some(x=>x.status==='ready')){next.stimulus=null;next.visualRef=null;}}
 if(next.inputSignal!==null&&(!Array.isArray(next.inputSignal)||next.inputSignal.length!==2||!next.inputSignal.every(x=>Number.isFinite(x)&&x>=0&&x<=1)))throw Error('Sinal inválido.');
 return next;
}
try{recoveryRaw=localStorage.getItem(storageKey);if(recoveryRaw!==null)s=restoreSession(JSON.parse(recoveryRaw));recoveryRaw=null;}catch(e){protection('Sessão anterior não carregada: '+e.message);}
function save(){if(saveBlocked)return false;try{localStorage.setItem(storageKey,JSON.stringify(s));$('saveStatus').textContent='Memória gravada localmente · ciclo '+s.cycle;return true;}catch(e){$('saveStatus').textContent='Não foi possível gravar: exporte JSON. '+e.message;return false;}}
// Grafo de aprendizado: operação anterior --operação--> aceita/bloqueada, com a avaliação da pessoa como acerto ou erro.
let graph=null;try{graph=new GrafoAprendizado('CAIN-Autotelic');}catch(e){}
function operationOf(row){return row&&row.action&&typeof row.action==='object'?String(row.action.op||'acao'):null;}
function learnFeedback(sign){
 try{
  const row=s.trace[s.trace.length-1],op=operationOf(row);if(!graph||!op)return;
  const before=operationOf(s.trace[s.trace.length-2])||'inicio';
  graph.registrar(before,op,row.ok?'aceita':'bloqueada',sign>0,1,{ciclo:s.cycle});graphHint();
 }catch(e){}
}
function graphHint(){
 const el=$('graphHint'),row=s.trace[s.trace.length-1];if(!graph||!el)return;
 const best=graph.sugerir(operationOf(row)||'inicio',1)[0];el.hidden=!best;
 if(best)el.textContent='Depois desta operação, a mais bem avaliada é "'+best.acao+'" ('+best.acertos+' de '+(best.acertos+best.erros)+').';
}
window.cainGraph={sugerir:o=>graph?graph.sugerir(o):[],exportarMnemos:()=>graph?graph.exportarMnemos():[]};
function start(v){if(v&&saveBlocked)return;if(!v)batchEnd=null;running=v;$('run').textContent=v?'Ⅱ Pausar':'▶ Iniciar';$('status').textContent=v?'EXPLORANDO':'PAUSADO';if(!v)save();}
function tick(){
 const entry=prepareInput(),result=A.tick(s,mode);if(entry&&result.inputAudit?.evaluated){entry.evaluated++;if(result.inputAudit.changed)entry.decisionChanges++;}if(entry&&(entry.exposures===1||entry.exposures%INPUT_TURNS===0))renderInbox();lastPulse=performance.now();if(s.more>0)s.more--;
 if(batchEnd!==null&&s.cycle>=batchEnd){start(false);update();renderInbox();return;}
 if(s.cycle%5===0){update();if(s.inbox.length)renderInbox();}
}
function batch(count){
 if(saveBlocked)return;
 start(false);batchEnd=s.cycle+count;start(true);update();
}
function actionText(row){
 if(!row)return 'Nenhuma experiência realizada.';
 const action=row.action;
 const names={new:'Criar corpo',copy:'Duplicar corpo',edit:'Alterar corpo',erase:'Retirar corpo',world:'Alterar ambiente',skill:'Operação aprendida'};
 if(!action)return '#'+row.cycle+' · '+row.reason;
 const describe=x=>!x||typeof x!=='object'?'ação não identificada':(names[x.op]||String(x.op||'ação'))+(x.field?' · '+x.field:'')+(Number.isFinite(x.delta)?' '+x.delta.toFixed(3):'')+(x.id?' · corpo #'+x.id:'');
 let out='#'+row.cycle+' · '+describe(action)+' · '+(row.ok?'aceita':'bloqueada')+'\n'+row.reason;
 if(Array.isArray(action.steps))out+='\n'+action.steps.map(describe).join(' → ');
 if(Number.isFinite(row.progress))out+='\nGanho em relação à melhor distância anterior: '+row.progress.toFixed(4);
 if(row.skill?.recalled)out+='\nRecuperada da memória histórica.';
 if(row.skill&&Number.isFinite(row.skill.gain)&&Number.isFinite(row.skill.controlGain))out+='\nGanho da sequência: '+row.skill.gain.toFixed(4)+' · alternativa: '+row.skill.controlGain.toFixed(4);
 return out;
}
function update(){
 const st=s.stats,metrics=[['Ciclos',s.cycle],['Objetos',s.objects.length+'/'+A.MAX],['Aceitos',st.accepted],['Bloqueados',st.blocked],['Alterações do mundo',st.roomChanges],['Metas atingidas',st.goalHits],['Relações',Object.keys(s.model).length],['Feedback',st.feedback],['Operações aprendidas',s.skills.length],['Sequências executadas',s.skillStats.executed],['Novas composições',s.skillStats.composed],['Compostas executadas',s.skillStats.compoundExecuted],['Passos físicos',s.skillStats.physicalSteps],['Memória histórica',s.skillMemory.length+'/'+A.MEMORY_LIMIT],['Recuperações testadas',s.skillStats.recallTrials],['Recuperações úteis',s.skillStats.recallWins]];
 $('metrics').replaceChildren(...metrics.map(([label,value])=>{const d=document.createElement('div');d.className='metric';const b=document.createElement('strong');b.textContent=value;d.append(b,document.createTextNode(label));return d;}));
 const labels=['quantidade','ocupação','diversidade','dispersão','tonalidade','altura','escala','extensão','gravidade'];
 $('batchStatus').textContent=batchEnd===null?'Sem lote em andamento.':'Lote: faltam '+Math.max(0,batchEnd-s.cycle)+' ciclos.';$('actionDetail').textContent=actionText(s.last);
 const g=s.goal;$('goal').textContent=g?'Meta interna #'+g.id+' · dimensão '+labels[g.axis]+' · distância '+A.distance(A.observe(s),g.vector).toFixed(3)+' · progresso '+g.progress.toFixed(3):'Ainda não há objetivo autogerado.';
 $('model').textContent=Object.entries(s.model).sort((a,b)=>b[1].n-a[1].n).slice(0,12).map(([k,v])=>k+' · '+v.n+' ensaios · '+Math.round(v.success*100)+'% · erro '+v.error.toFixed(3)).join('\n')||'Aguardando experiências.';
 $('skills').textContent=s.skills.slice(-8).reverse().map(x=>x.steps.map(t=>t.op+(t.field?':'+t.field:'')).join(' → ')+' · nível '+(x.depth||1)+' · origem #'+x.origin.join('/#')+' · '+x.wins+'/'+x.tests+' retestes').join('\n')||'Aguardando sequências úteis descobertas pelo agente.';
 $('memoryDetail').textContent='Ativas: '+s.skills.length+' · históricas: '+s.skillMemory.length+' · descartes por limite: '+s.skillStats.memoryEvictions+'\n'+s.skillMemory.slice(-6).reverse().map(x=>'Origem #'+x.origin.join('/#')+' · '+x.steps.length+' passos · '+x.wins+'/'+x.tests+' retestes').join('\n');
 $('log').textContent=s.trace.slice(-18).reverse().map(t=>'#'+t.cycle+' '+(t.ok?'✓':'×')+' '+t.key+' · '+t.reason).join('\n');
 $('room').textContent=[s.world.x,s.world.y,s.world.z].map(x=>(2*x).toFixed(1)).join(' × ')+' · g '+s.world.gravity.toFixed(1);
 $('gravity').value=s.world.gravity;$('gval').textContent='Atual: '+s.world.gravity.toFixed(1);
 $('scienceEnabled').checked=s.scienceEnabled;renderVisualReference();$('visualStatus').textContent=s.visualRef?'Semelhança frontal: '+(100*A.visualScore(s)).toFixed(1)+'% · '+(s.activeInput===null?'referência científica sem rótulo':'imagem enviada'):'Sem mapa espacial ativo.';
 const active=s.inbox.find(x=>x.id===s.activeInput);$('stimulus').textContent=active?'Entrada ativa: '+active.name+' · '+active.exposures+' ciclos de exposição':s.stimulus?'Imagem anterior: características visuais incorporadas.':'Sem estímulo ativo. O agente pode explorar sozinho.';
}
function renderVisualReference(){
 const ref=s.visualRef,c=$('visualMap'),g=c.getContext('2d');g.clearRect(0,0,128,128);g.fillStyle='#091421';g.fillRect(0,0,128,128);
 if(!ref){c.hidden=true;return;}c.hidden=false;
 for(let i=0;i<64;i++){const hue=ref.hues[i],v=ref.mass[i];g.fillStyle=hue<0?'rgba(220,240,255,'+v+')':'hsla('+hue+',85%,55%,'+v+')';g.fillRect(i%8*16,Math.floor(i/8)*16,15,15);}
}
function project(x,y,z,W,H){
 const xx=x*Math.cos(yaw)-z*Math.sin(yaw),zz=x*Math.sin(yaw)+z*Math.cos(yaw);
 const yy=y*Math.cos(pitch)-zz*Math.sin(pitch),depth=y*Math.sin(pitch)+zz*Math.cos(pitch);
 const scale=Math.min(W,H)*.7/(Math.max(s.world.x,s.world.y,s.world.z)*2)*zoom;
 return {x:W/2+xx*scale,y:H/2-yy*scale,depth,scale};
}
// CAIN is the visible avatar of the global decision engine, not an erasable body.
// The avatar stays at the stage origin. A line indicates the last actual target
// when that target still exists; it does not simulate a physical hand.
function paintCain(P,W,H){
 const p=P(0,0,0),r=Math.max(28,Math.min(58,Math.min(W,H)*.082));
 const last=s.last,active=running&&performance.now()-lastPulse<650;
 const accent=saveBlocked?'#ff9eae':running?(last&&!last.ok?'#ffd18a':'#6ef9ff'):'#79dce7';
 const action=last?.action,terminal=action?.steps?.at(-1)||action;
 let target=null;
 if(terminal?.id){const o=s.objects.find(v=>v.id===terminal.id);if(o)target=P(o.x,o.y,o.z);}
 else if(terminal?.op==='new'&&terminal.object&&['x','y','z'].every(k=>Number.isFinite(terminal.object[k])))target=P(terminal.object.x,terminal.object.y,terminal.object.z);
 ctx.save();
 if(active&&target&&Math.hypot(target.x-p.x,target.y-p.y)>r+8){
  ctx.strokeStyle=accent;ctx.globalAlpha=.65;ctx.lineWidth=1.5;ctx.setLineDash([5,5]);ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(target.x,target.y);ctx.stroke();ctx.setLineDash([]);ctx.globalAlpha=1;
  ctx.beginPath();ctx.arc(target.x,target.y,7,0,Math.PI*2);ctx.stroke();
 }
 ctx.translate(p.x,p.y);
 const halo=ctx.createRadialGradient(0,0,r*.55,0,0,r*1.8);halo.addColorStop(0,'rgba(78,227,244,.24)');halo.addColorStop(1,'rgba(78,227,244,0)');
 ctx.fillStyle=halo;ctx.beginPath();ctx.arc(0,0,r*1.8,0,Math.PI*2);ctx.fill();
 ctx.strokeStyle=accent;ctx.lineWidth=1.2;ctx.globalAlpha=.52;ctx.beginPath();ctx.ellipse(0,0,r*1.35,r*.70,-.35,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
 const glow=ctx.createRadialGradient(-r*.32,-r*.37,r*.04,0,0,r);glow.addColorStop(0,'#e6ffff');glow.addColorStop(.23,'#7debf4');glow.addColorStop(.65,'#167d9e');glow.addColorStop(1,'#07334f');
 ctx.fillStyle=glow;ctx.strokeStyle=accent;ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.fill();ctx.stroke();
 // Two orbit arcs and a central core make the identity visually distinct from creations.
 ctx.strokeStyle='rgba(224,255,255,.65)';ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(0,0,r*.68,r*.92,.56,0,Math.PI*2);ctx.stroke();
 ctx.beginPath();ctx.ellipse(0,0,r*.91,r*.36,-.24,0,Math.PI*2);ctx.stroke();
 ctx.fillStyle='#d9ffff';ctx.beginPath();ctx.arc(0,0,r*.19,0,Math.PI*2);ctx.fill();
 if(flightFlash>performance.now()){ctx.strokeStyle='#e0ffff';ctx.lineWidth=3;ctx.beginPath();ctx.arc(0,0,r+10,0,Math.PI*2);ctx.stroke();}
 if(active){ctx.strokeStyle=accent;ctx.globalAlpha=.55;ctx.beginPath();ctx.arc(0,0,r+5+8*Math.min(1,(performance.now()-lastPulse)/650),0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;}
 const label=flight?'RECEBENDO DADOS':running?'EXPLORANDO · #'+s.cycle:saveBlocked?'SESSÃO PROTEGIDA':'PAUSADO · #'+s.cycle;
 ctx.font='bold 15px system-ui';ctx.textAlign='center';ctx.fillStyle='#071625';ctx.fillRect(-74,r+12,148,44);ctx.strokeStyle='#34798b';ctx.strokeRect(-74,r+12,148,44);
 ctx.fillStyle='#d9ffff';ctx.fillText('CAIN',0,r+30);ctx.font='10px system-ui';ctx.fillStyle=accent;ctx.fillText(label,0,r+45);ctx.restore();
 canvas.dataset.cainCycle=String(s.cycle);
}
function paint(){
 const W=canvas.clientWidth,H=canvas.clientHeight,dpr=Math.min(2,devicePixelRatio||1);if(W<10||H<10)return;
 if(canvas.width!==Math.round(W*dpr)||canvas.height!==Math.round(H*dpr)){canvas.width=Math.round(W*dpr);canvas.height=Math.round(H*dpr);}
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);ctx.fillStyle='#080e19';ctx.fillRect(0,0,W,H);
 const w=s.world,P=(x,y,z)=>project(x,y,z,W,H);
 ctx.lineWidth=1;ctx.strokeStyle='#18374d';
 const line=(a,b)=>{ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();};
 for(let i=0;i<=10;i++){const x=-w.x+2*w.x*i/10,z=-w.z+2*w.z*i/10;line(P(x,-w.y,-w.z),P(x,-w.y,w.z));line(P(-w.x,-w.y,z),P(w.x,-w.y,z));}
 ctx.strokeStyle='#3c8294';for(const x of [-w.x,w.x])for(const y of [-w.y,w.y])for(const z of [-w.z,w.z]){if(x<0)line(P(x,y,z),P(w.x,y,z));if(y<0)line(P(x,y,z),P(x,w.y,z));if(z<0)line(P(x,y,z),P(x,y,w.z));}
 projected=s.objects.map(o=>({...P(o.x,o.y,o.z),o})).sort((a,b)=>a.depth-b.depth);
 for(const p of projected){const {x,y,o,scale}=p,r=o.r*scale;ctx.save();ctx.translate(x,y);ctx.strokeStyle='hsl('+o.hue+' 85% 75%)';ctx.fillStyle='hsl('+o.hue+' 65% 48%)';ctx.lineWidth=1.5;ctx.beginPath();
  if(o.kind==='sphere'){const g=ctx.createRadialGradient(-r*.3,-r*.35,0,0,0,r);g.addColorStop(0,'hsl('+o.hue+' 90% 85%)');g.addColorStop(1,'hsl('+o.hue+' 65% 28%)');ctx.fillStyle=g;ctx.arc(0,0,r,0,Math.PI*2);ctx.fill();ctx.stroke();}
  else if(o.kind==='ring'){ctx.lineWidth=Math.max(2,r*.35);ctx.ellipse(0,0,r*.78,r*.55,.35,0,Math.PI*2);ctx.stroke();}
  else if(o.kind==='cube'){ctx.rect(-r*.58,-r*.58,r*1.16,r*1.16);ctx.fill();ctx.stroke();ctx.beginPath();ctx.moveTo(-r*.58,-r*.58);ctx.lineTo(0,-r*.9);ctx.lineTo(r*.88,-r*.58);ctx.lineTo(r*.58,r*.58);ctx.stroke();}
  else{ctx.moveTo(0,-r);ctx.lineTo(r*.8,r*.65);ctx.lineTo(-r*.8,r*.65);ctx.closePath();ctx.fill();ctx.stroke();}
  ctx.restore();
 }
 paintCain(P,W,H);paintIncoming(W,H);
 ctx.fillStyle='#6a9aaf';ctx.font='12px system-ui';ctx.fillText('UNIVERSO / '+s.objects.length+' criações · projeção 3D',14,21);
}
canvas.addEventListener('pointerdown',e=>{if(eraser){const box=canvas.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;const center=project(0,0,0,canvas.clientWidth,canvas.clientHeight),avatarR=Math.max(28,Math.min(58,Math.min(canvas.clientWidth,canvas.clientHeight)*.082));if(Math.hypot(x-center.x,y-center.y)<=avatarR+3)return;const p=projected.slice().reverse().find(p=>Math.hypot(p.x-x,p.y-y)<=Math.max(6,p.o.r*p.scale));if(p){A.erase(s,p.o.id);update();save();}return;}drag={x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);});
canvas.addEventListener('pointermove',e=>{if(drag){yaw+=(e.clientX-drag.x)*.008;pitch=Math.max(-1.4,Math.min(1.4,pitch+(e.clientY-drag.y)*.008));drag={x:e.clientX,y:e.clientY};}});
for(const name of ['pointerup','pointercancel'])canvas.addEventListener(name,()=>drag=null);
canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(.4,Math.min(3,zoom*Math.exp(-e.deltaY*.001)));},{passive:false});
$('run').onclick=()=>{start(!running);update();};$('batch100').onclick=()=>batch(100);$('step').onclick=()=>{if(saveBlocked)return;start(false);tick();update();save();};
$('erase').onclick=()=>{eraser=!eraser;$('erase').setAttribute('aria-pressed',String(eraser));canvas.classList.toggle('erasing',eraser);};
$('resetView').onclick=()=>{yaw=.65;pitch=.35;zoom=1;paint();};$('frontView').onclick=()=>{yaw=0;pitch=0;zoom=1;paint();};$('multiverse').onclick=()=>{start(false);if(saveBlocked){if(!confirm('Sessão original protegida. Abrir multiverso separado?'))return;}else if(!save()&&!confirm('Falha ao salvar a sessão original. Continuar?'))return;location.href='multiverse.html';};
$('yes').onclick=()=>{A.feedback(s,1);learnFeedback(1);update();save();};$('no').onclick=()=>{A.feedback(s,-1);learnFeedback(-1);update();save();};
$('more').onclick=()=>{if(saveBlocked)return;batchEnd=null;s.more=Math.min(500,s.more+100);start(true);save();};
$('gravity').oninput=()=>{s.world.gravity=Number($('gravity').value);s.episodes=[];update();save();};
$('mode').onchange=()=>{start(false);mode=$('mode').value;s.episodes=[];save();update();};
// Local receipt pipeline. One file is decoded and animated at a time.
function renderInbox(){
 const query=$('receiptSearch').value.trim().toLocaleLowerCase(),filter=$('receiptFilter').value;
 const rows=s.inbox.filter(row=>(!query||row.name.toLocaleLowerCase().includes(query))&&(filter==='all'||(filter==='enabled'?row.status==='ready'&&row.enabled:filter==='disabled'?row.status==='ready'&&!row.enabled:row.status!=='ready')));const box=$('receipts');
 const scroll=box.scrollTop,openIds=new Set(Array.from(box.querySelectorAll('details[open]'),d=>d.parentElement.dataset.receiptId));
 box.replaceChildren(...rows.map(row=>{
  const d=document.createElement('div');d.className='receipt';d.dataset.receiptId=String(row.id);d.dataset.status=row.status;d.dataset.enabled=String(row.enabled);
  if(row.preview){const im=document.createElement('img');im.src=row.preview;im.alt='Miniatura de '+row.name;d.append(im);}
  const b=document.createElement('b');b.textContent='#'+row.id+' · '+row.name;
  const small=document.createElement('small');const labels={queued:'NA FILA',reading:'LENDO',flying:'EM TRANSFERÊNCIA',ready:'INCORPORADO',metadata:'SOMENTE METADADOS',error:'FALHA',interrupted:'INTERROMPIDO'};
  small.textContent=(labels[row.status]||row.status)+' · '+(row.detail||'')+(row.status==='ready'?' · '+row.exposures+' ciclos expostos · '+row.evaluated+' decisões comparadas · '+row.decisionChanges+' escolhas alteradas':'');
  d.append(b,small);
  if(row.status==='ready'){const toggle=document.createElement('button');toggle.textContent=row.enabled?'Desativar':'Reativar';toggle.className='receiptToggle';toggle.disabled=saveBlocked;toggle.onclick=()=>setInputEnabled(row.id,!row.enabled);d.append(toggle);if(s.activeInput===row.id&&row.enabled){const flag=document.createElement('span');flag.className='activeInput';flag.textContent='EM USO';d.append(flag);}}
  if(row.text){const details=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');summary.textContent='Trecho extraído';pre.textContent=row.text;details.open=openIds.has(String(row.id));details.append(summary,pre);d.append(details);}
  return d;
 }));
 box.scrollTop=scroll;
 $('inboxStatus').textContent=s.inbox.length+' / '+INPUT_LIMIT+' entradas · '+s.inbox.filter(x=>['queued','reading','flying'].includes(x.status)).length+' na fila · '+s.inbox.filter(x=>x.status==='ready'&&x.enabled).length+' ativas · '+s.inbox.filter(x=>x.status==='ready'&&!x.enabled).length+' desativadas · '+rows.length+' exibidas';
}
function clearActiveInput(){
 s.activeInput=null;s.inputSignal=null;s.stimulus=null;s.visualRef=null;s.episodes=[];
}
function setInputEnabled(id,enabled){
 if(saveBlocked)return false;
 const row=s.inbox.find(x=>x.id===id&&x.status==='ready');if(!row||typeof enabled!=='boolean')return false;
 row.enabled=enabled;if(!enabled&&s.activeInput===id)clearActiveInput();
 renderInbox();update();save();return true;
}
function setAllInputs(enabled){
 if(saveBlocked)return;
 for(const row of s.inbox)if(row.status==='ready')row.enabled=enabled;
 if(!enabled)clearActiveInput();renderInbox();update();save();
}
function enqueue(files){
 if(saveBlocked){$('inboxStatus').textContent='Restaure a sessão antes de enviar.';return;}
 let id=Math.max(0,...s.inbox.map(x=>x.id)),accepted=0,refused=0;
 for(const file of files){
  if(s.inbox.length>=INPUT_LIMIT||file.size>INPUT_BYTES){refused++;continue;}
  const row={id:++id,name:String(file.name||'Texto livre').slice(0,180),mime:String(file.type||'application/octet-stream').slice(0,120),bytes:file.size,status:'queued',detail:'Aguardando leitura.',enabled:true,exposures:0,evaluated:0,decisionChanges:0};
  s.inbox.push(row);inboxQueue.push({row,file,revision:sessionRevision});accepted++;
 }
 renderInbox();if(refused)$('inboxStatus').textContent+=' · '+refused+' recusadas (limite de 120 entradas ou 20 MB/arquivo).';
 if(accepted){save();processInbox();}
}
function textSignal(text){
 const tokens=text.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
 return [tokens.length?Math.min(1,new Set(tokens).size/tokens.length):0,Math.min(1,Math.log1p(tokens.length)/Math.log(1001))];
}
async function decodeInput(file,row){
 const bytes=await file.arrayBuffer();if(bytes.byteLength!==file.size)throw Error('Leitura incompleta.');
 if(globalThis.crypto?.subtle){const hash=await crypto.subtle.digest('SHA-256',bytes);row.fingerprint=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');}
 const ext=(row.name.split('.').pop()||'').toLowerCase();
 if(/^image\/(png|jpeg|webp|gif|bmp|avif|x-icon|vnd.microsoft.icon)$/.test(row.mime)||/^(png|jpe?g|jfif|webp|gif|bmp|avif|ico)$/.test(ext)){
  const url=URL.createObjectURL(file);
  try{
   const im=new Image();await new Promise((resolve,reject)=>{im.onload=resolve;im.onerror=()=>reject(Error('Imagem não decodificada.'));im.src=url;});
   const preview=document.createElement('canvas');const scale=Math.min(1,120/Math.max(im.naturalWidth,im.naturalHeight));preview.width=Math.max(1,Math.round(im.naturalWidth*scale));preview.height=Math.max(1,Math.round(im.naturalHeight*scale));preview.getContext('2d').drawImage(im,0,0,preview.width,preview.height);
   const thumb=preview.toDataURL('image/jpeg',.65);if(thumb.length<=20000)row.preview=thumb;
   const c=document.createElement('canvas');c.width=c.height=16;const x=c.getContext('2d');x.drawImage(im,0,0,16,16);const d=x.getImageData(0,0,16,16).data;
   let warm=0,brightness=0,counts=[0,0,0];for(let i=0;i<d.length;i+=4){const [r,g,b]=[d[i],d[i+1],d[i+2]];warm+=(1+(r-b)/255)/2;brightness+=(r+g+b)/765;counts[r>=g&&r>=b?0:g>=b?1:2]++;}
   const diversity=counts.reduce((a,n)=>a+(n?-n/256*Math.log(n/256):0),0)/Math.log(3);
   row.kind='image';row.features={warm:warm/256,brightness:brightness/256,diversity};row.visual=A.visualFromPixels(d);row.detail='Pixels: mapa espacial 8×8, tonalidade local, luminosidade e diversidade.';return;
  }finally{URL.revokeObjectURL(url);}
 }
 let text='';
 if(row.mime.startsWith('text/')||/^(txt|md|json|jsonl|csv|tsv|xml|html|htm|js|py|sql|log|yaml|yml|ini|rtf)$/.test(ext)){
  const data=new Uint8Array(bytes);const encoding=data[0]===255&&data[1]===254?'utf-16le':data[0]===254&&data[1]===255?'utf-16be':'utf-8';
  text=new TextDecoder(encoding).decode(data.slice(0,24000)).trim();if(text.includes('\u0000'))throw Error('Conteúdo não textual.');
 }else if(/^(pdf|docx|xlsx|pptx)$/.test(ext)){
  const response=await fetch('/extract',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-CAIN-Format':ext},body:bytes,signal:AbortSignal.timeout(30000)});
  if(!response.ok)throw Error('Extração local não disponível ('+response.status+').');
  const data=await response.json();text=typeof data.text==='string'?data.text.trim():'';
  if(!text){row.kind='metadata';row.detail=data.detail||'Nenhum texto extraível.';return;}
 }
 if(text){row.kind='text';row.text=text.slice(0,6000);row.signal=textSignal(row.text);row.detail='Trecho textual e descritores de diversidade lexical/densidade extraídos.';return;}
 row.kind='metadata';row.detail='Arquivo recebido; formato sem interpretação de conteúdo nesta versão.';
}
async function processInbox(){
 if(inboxBusy||flight||!inboxQueue.length||saveBlocked)return;
 const task=inboxQueue.shift(),row=task.row;inboxBusy=true;row.status='reading';row.detail='Lendo localmente…';renderInbox();save();
 try{
  await decodeInput(task.file,row);
  if(task.revision!==sessionRevision)return;
  row.status='flying';flight={row,start:performance.now(),revision:task.revision};if(row.preview){flight.image=new Image();flight.image.src=row.preview;}renderInbox();save();
 }catch(e){
  if(task.revision===sessionRevision){row.status='error';row.detail=String(e.message).slice(0,250);renderInbox();save();}
 }finally{
  inboxBusy=false;if(!flight)processInbox();
 }
}
function advanceInbox(t){
 if(!flight||t-flight.start<1150)return;
 const {row,revision}=flight;flight=null;
 if(revision===sessionRevision){row.status=row.kind==='metadata'?'metadata':'ready';flightFlash=t+400;renderInbox();save();update();}
 processInbox();
}
function prepareInput(){
 if(mode!=='learn')return;
 const ready=s.inbox.filter(x=>x.status==='ready'&&x.enabled);
 if(!ready.length){if(s.activeInput!==null||s.inbox.some(x=>x.status==='ready')&&(s.inputSignal||s.stimulus||s.visualRef))clearActiveInput();if(s.scienceEnabled&&!s.inbox.some(x=>x.status==='ready')){if(s.cycle%200===0)s.episodes=[];s.visualRef=A.scienceRef(Math.floor(s.cycle/200)%A.SCIENCE_COUNT);}else s.visualRef=null;return;}
 let row=ready.find(x=>x.id===s.activeInput);
 if(!row||row.exposures%INPUT_TURNS===0){row=ready.slice().sort((a,b)=>a.exposures-b.exposures||a.id-b.id)[0];}
 if(s.activeInput!==row.id)s.episodes=[];
 s.activeInput=row.id;
 if(row.kind==='image'){A.setStimulus(s,row.features);s.inputSignal=null;s.visualRef=row.visual||null;}
 else{s.stimulus=null;s.inputSignal=row.signal.slice();s.visualRef=null;}
 row.exposures++;
 return row;
}
function paintIncoming(W,H){
 if(!flight){delete canvas.dataset.incoming;delete canvas.dataset.flightProgress;return;}
 const r=Math.max(28,Math.min(58,Math.min(W,H)*.082)),p=Math.max(0,Math.min(1,(performance.now()-flight.start)/1150)),ease=p*p*(3-2*p);
 canvas.dataset.incoming=String(flight.row.id);canvas.dataset.flightProgress=String(p);
 const startX=W*.12,endX=W/2-r-82*.45/2,x=startX+(endX-startX)*ease,y=H*.28+(H*.5-H*.28)*ease-Math.sin(p*Math.PI)*Math.min(40,H*.12);
 const row=flight.row,w=82*(1-.55*ease),h=68*(1-.55*ease);
 ctx.save();ctx.translate(x,y);ctx.fillStyle='#112d40';ctx.strokeStyle='#67eef7';ctx.lineWidth=2;ctx.fillRect(-w/2,-h/2,w,h);ctx.strokeRect(-w/2,-h/2,w,h);
 if(flight.image?.complete&&flight.image.naturalWidth){ctx.drawImage(flight.image,-w/2+3,-h/2+3,w-6,h-6);}
 else{ctx.fillStyle='#d5ffff';ctx.font='bold 12px system-ui';ctx.textAlign='center';ctx.fillText((row.name.split('.').pop()||'DADO').slice(0,5).toUpperCase(),0,4);}
 ctx.fillStyle='#d5ffff';ctx.font='11px system-ui';ctx.textAlign='center';ctx.fillText(row.name.slice(0,28),0,-h/2-8);ctx.restore();
}
function resetIntake(){inboxQueue=[];flight=null;flightFlash=0;renderInbox();}
$('scienceEnabled').onchange=()=>{if(saveBlocked)return;s.scienceEnabled=$('scienceEnabled').checked;if(s.activeInput===null)s.visualRef=null;s.episodes=[];save();update();};
$('receiptSearch').oninput=renderInbox;$('receiptFilter').onchange=renderInbox;$('disableInputs').onclick=()=>setAllInputs(false);$('enableInputs').onclick=()=>setAllInputs(true);
$('exportInputs').onclick=()=>downloadText(JSON.stringify({cycle:s.cycle,entries:s.inbox.map(({preview,text,...row})=>row)},null,2),'CAIN-estimulos-'+s.cycle+'.json');
$('image').onchange=e=>{const files=Array.from(e.target.files||[]);e.target.value='';enqueue(files);};
$('dropzone').ondragover=e=>{e.preventDefault();$('dropzone').classList.add('dragging');};
$('dropzone').ondragleave=()=>$('dropzone').classList.remove('dragging');
$('dropzone').ondrop=e=>{e.preventDefault();$('dropzone').classList.remove('dragging');enqueue(Array.from(e.dataTransfer.files||[]));};
canvas.addEventListener('dragover',e=>e.preventDefault());canvas.addEventListener('drop',e=>{e.preventDefault();enqueue(Array.from(e.dataTransfer.files||[]));});
$('sendText').onclick=()=>{const value=$('freeText').value.trim();if(!value)return;if(saveBlocked||s.inbox.length>=INPUT_LIMIT){$('inboxStatus').textContent='Envio indisponível: restaure a sessão ou libere espaço em uma nova sessão.';return;}enqueue([new File([value],'Texto livre.txt',{type:'text/plain'})]);$('freeText').value='';};
$('save').onclick=()=>{save();const url=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='CAIN-Autotelic-'+s.cycle+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function downloadText(raw,name){const url=URL.createObjectURL(new Blob([raw],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('capture').onclick=()=>{start(false);update();paint();const capturedCycle=s.cycle;canvas.toBlob(blob=>{if(!blob){$('saveStatus').textContent='Captura indisponível.';return;}const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='CAIN-universo-'+capturedCycle+'.png';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);},'image/png');};
$('recover').onclick=()=>{if(recoveryRaw!==null)downloadText(recoveryRaw,'CAIN-sessao-anterior.json');};
$('import').onclick=()=>$('sessionFile').click();
$('sessionFile').onchange=async()=>{
 const input=$('sessionFile'),file=input.files[0];input.value='';if(!file)return;
 start(false);
 try{
  if(file.size>10*1024*1024)throw Error('Arquivo acima de 10 MB.');
  const next=restoreSession(JSON.parse(await file.text()));
  if(!confirm('Carregar esta sessão no lugar da atual? Exporte a sessão atual antes de substituir.'))return;
  const raw=JSON.stringify(next);
  localStorage.setItem(storageKey,raw); // Commit only after successful validation and storage.
  s=next;sessionRevision++;resetIntake();unlock();$('preview').hidden=true;update();save();
 }catch(e){$('saveStatus').textContent='Importação recusada; memória anterior preservada. '+e.message;}
};
$('clear').onclick=()=>{if(confirm('Iniciar um novo experimento? Exporte a sessão atual antes de apagar a memória.')){start(false);try{const next=freshState();localStorage.setItem(storageKey,JSON.stringify(next));s=next;sessionRevision++;resetIntake();unlock();$('preview').hidden=true;save();update();}catch(e){$('saveStatus').textContent='Não foi possível criar uma nova sessão. '+e.message;}}};
window.addEventListener('pagehide',save);renderInbox();update();paint();
function frame(t){advanceInbox(t);if(running&&t-lastTick>= (s.more>0?40:Number($('pace').value))){lastTick=t;tick();}if(t-lastPaint>=33){lastPaint=t;paint();}if(t-lastSave>=5000){lastSave=t;if(running)save();}requestAnimationFrame(frame);}
requestAnimationFrame(frame);
