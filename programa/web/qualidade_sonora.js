/* Bancada de masterizacao: a interface so exibe medicoes devolvidas pela API. */
(function(){
'use strict';
const state={items:new Map(),selected:new Set(),busy:false,stop:false,versions:[],resume:null,batch:null};let batchTimer=null;
const q=id=>document.getElementById('qs-'+id);
const audioExt=/\.(wav|flac|mp3|m4a|aac|ogg|opus|aiff|aif|wma|mp4|m4v|mov|webm|mkv|avi|mpeg|mpg)$/i;
const isAudio=x=>typeof x?.url==='string'&&x.url.startsWith('/gerados/')&&audioExt.test(x.url);
const fmt=(v,unit)=>Number.isFinite(v)?v.toFixed(1)+' '+unit:'—';
function add(x,select=true,redraw=true){
  if(!isAudio(x))return;
  const old=state.items.get(x.url);
  state.items.set(x.url,{...old,...x,nome:x.nome||x.titulo||old?.nome||x.url});
  if(select)state.selected.add(x.url);
  if(redraw&&q('rows'))draw();
}
function visible(){const term=(q('search')?.value||'').toLocaleLowerCase();return [...state.items.values()].filter(x=>x.nome.toLocaleLowerCase().includes(term));}
function button(label,action){const b=document.createElement('button');b.type='button';b.className='btn sm';b.textContent=label;b.onclick=action;return b;}
function td(tr,value){const c=tr.insertCell();if(value instanceof Node)c.append(value);else c.textContent=value;return c;}
const prefKey='orfeu_qualidade_preferencias_v2', batchKey='orfeu_qualidade_lote_v2';
const fields=['profile','mode','target','peak','format'];
function store(key,value){try{localStorage.setItem(key,JSON.stringify(value));}catch(_){}}
function load(key){try{return JSON.parse(localStorage.getItem(key)||'null')}catch(_){return null}}
function prefs(){return Object.fromEntries(fields.map(k=>[k,q(k).value]));}
function applyPrefs(p){if(!p)return;for(const k of fields)if(typeof p[k]==='string')q(k).value=p[k];}
function draw(){
  const rows=q('rows');if(!rows)return;rows.replaceChildren();
  for(const item of visible()){
    const tr=rows.insertRow(),cb=document.createElement('input');cb.type='checkbox';cb.checked=state.selected.has(item.url);cb.disabled=state.busy;cb.setAttribute('aria-label','Selecionar '+item.nome);
    cb.onchange=()=>{if(cb.checked)state.selected.add(item.url);else state.selected.delete(item.url);count();};td(tr,cb);
    const title=document.createElement('span');title.textContent=item.nome;title.style.overflowWrap='anywhere';td(tr,title);
    td(tr,fmt(item.before?.lufs,'LUFS'));td(tr,fmt(item.after?.lufs,'LUFS'));td(tr,fmt(item.after?.true_peak??item.before?.true_peak,'dBTP'));td(tr,item.status||'Aguardando');
    const actions=document.createElement('div');actions.style.display='flex';actions.style.flexWrap='wrap';actions.style.gap='4px';
    actions.append(button('▶ A',()=>window.__ORFEU.tocar(item.url,item.nome)));
    if(item.result){actions.append(button('▶ B',()=>window.__ORFEU.tocar(item.result,item.nome+' · tratado')));const dl=document.createElement('a');dl.className='btn sm';dl.href=item.result;dl.download='';dl.textContent='⬇';dl.setAttribute('aria-label','Baixar versão de '+item.nome);actions.append(dl);}
    actions.append(button('Curva / histórico',()=>inspect(item)));
    td(tr,actions);
  }
  if(!rows.rows.length){const tr=rows.insertRow(),c=tr.insertCell();c.colSpan=7;c.textContent='Nenhum áudio nesta lista. Importe arquivos ou carregue a Biblioteca.';}
  count();
}
function count(){q('count').textContent=state.selected.size+' selecionada(s) · '+state.items.size+' na lista';}
function lock(busy){state.busy=busy;for(const id of ['import','reload','all','none','run','measure','clear','profile','mode','target','peak','format'])q(id).disabled=busy;q('stop').disabled=!busy;q('resume').disabled=busy||!state.resume?.pending?.length;draw();}
async function reload(){const r=await window.__ORFEU.API.get('/api/biblioteca');for(const x of r.sons||[])if(isAudio(x)&&!state.items.has(x.url))add(x,false,false);const h=await window.__ORFEU.API.get('/api/qualidade/historico');state.versions=h.registros||[];for(const v of [...state.versions].reverse()){const x=state.items.get(v.fonte);if(x){x.before=v.antes;x.after=v.depois;x.result=v.url;x.status='Recuperada do histórico';}}draw();}
function reportBatch(){const out=q('progress-summary');if(!out)return;const b=state.batch;if(!b){out.dataset.state='idle';out.textContent='Nenhum lote iniciado nesta sessão.';return}const elapsed=Math.floor(((b.ended||Date.now())-b.started)/1000);const pct=b.total?Math.floor(b.done*100/b.total):0;out.dataset.state=b.status;out.dataset.done=String(b.done);out.dataset.total=String(b.total);out.dataset.ok=String(b.ok);out.dataset.errors=String(b.errors);out.dataset.elapsed=String(elapsed);out.textContent=b.kind+' · '+b.done+'/'+b.total+' contabilizados ('+pct+'%) · '+b.ok+' OK · '+b.errors+' falhas · '+elapsed+' s'+(b.current?' · Atual: '+b.current:'')+(b.status==='interrompido'?' · Interrompido entre arquivos':b.status==='concluido'?' · Lote encerrado':' · Em andamento')+(state.resume?.pending?.length?' · '+state.resume.pending.length+' pendentes de conversão':'');}
function beginBatch(kind,total){if(batchTimer)clearInterval(batchTimer);state.batch={kind,total,done:0,ok:0,errors:0,current:null,started:Date.now(),ended:null,status:'running'};q('progress').max=total;q('progress').value=0;reportBatch();batchTimer=setInterval(reportBatch,1000)}
function updateBatch(done,ok,errors,current=null){Object.assign(state.batch,{done,ok,errors,current});q('progress').value=done;reportBatch()}
function finishBatch(done,ok,errors){if(batchTimer){clearInterval(batchTimer);batchTimer=null}Object.assign(state.batch,{done,ok,errors,current:null,ended:Date.now(),status:state.stop?'interrompido':'concluido'});q('progress').value=done;reportBatch()}
async function run(measureOnly,resuming=false){
  if(state.busy)return;const urls=resuming?[...state.resume.pending]:[...state.selected];if(!urls.length){q('status').textContent='Selecione pelo menos um áudio.';return;}
  const target=Number(q('target').value),peak=Number(q('peak').value);
  if(!measureOnly&&(!q('target').reportValidity()||!q('peak').reportValidity()))return;
  const params={modo:q('mode').value,perfil:q('profile').value,alvo:target,teto:peak,formato:q('format').value};
  if(!measureOnly){state.resume={pending:[...urls],prefs:prefs()};store(batchKey,state.resume);}
  state.stop=false;lock(true);let ok=0,errors=0,done=0;beginBatch(measureOnly?'Medição':'Processamento',urls.length);
  try{for(const url of urls){if(state.stop)break;const item=state.items.get(url);if(!item){errors++;done++;updateBatch(done,ok,errors);continue;}item.status=measureOnly?'Medindo.':'Processando.';draw();q('status').textContent='Faixa '+(done+1)+' de '+urls.length+': '+item.nome;updateBatch(done,ok,errors,item.nome);
    try{const r=await window.__ORFEU.API.post('/api/qualidade/'+(measureOnly?'analisar':'processar'),{url,...params});
      if(measureOnly){item.before=r;item.status='Medida';}else{item.before=r.antes;item.after=r.depois;item.result=r.url;state.versions.unshift({...r,fonte:url,quando:r.quando||Date.now()/1000});state.resume.pending=state.resume.pending.filter(x=>x!==url);store(batchKey,state.resume);item.status=r.avisos?.length?'Concluída com aviso: '+r.avisos.join(' '):'Concluída';}ok++;
    }catch(e){item.status='Falha: '+e.message+(item.result?' (B anterior preservado)':'');errors++;}
    done++;updateBatch(done,ok,errors);draw();
  }}finally{if(!measureOnly&&!state.resume.pending.length){state.resume=null;store(batchKey,null);}lock(false);q('status').textContent=(state.stop?'Interrompido entre faixas. ':'')+done+' de '+urls.length+' contabilizadas · '+ok+' OK · '+errors+' falhas.';finishBatch(done,ok,errors)}
}
async function importFiles(files){if(state.busy||!files.length)return;lock(true);state.stop=false;let ok=0,errors=0,done=0;beginBatch('Importação',files.length);
  try{for(const f of files){if(state.stop)break;q('status').textContent='Importando original: '+f.name;updateBatch(done,ok,errors,f.name);const fd=new FormData();fd.append('arquivo',f);
    try{const response=await fetch('/api/qualidade/importar',{method:'POST',body:fd}),r=await response.json();if(!response.ok||!r.url)throw Error(r.erro||'Falha na importação');add({...r,before:r,status:'Original preservado'});ok++;}catch(e){errors++;q('imports').textContent+=f.name+': '+e.message+'\n';}done++;updateBatch(done,ok,errors);
  }}finally{lock(false);q('status').textContent=done+' de '+files.length+' importações contabilizadas · '+ok+' OK · '+errors+' falhas.';finishBatch(done,ok,errors);window.dispatchEvent(new CustomEvent("orfeu-quality-imported"))}}
let inspectEpoch=0, comparison=null;
function svgNode(tag, attrs){const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);return el;}
function chart(data,target){
  const svg=q('chart');svg.replaceChildren();const w=800,h=240,p=40;
  const maxT=Math.max(data.antes.duracao_medida,data.depois?.duracao_medida||0,.1);
  const x=t=>p+t/maxT*(w-p-10),y=v=>10+(0-Math.max(-70,Math.min(0,v)))/70*(h-35);
  for(const v of [0,-10,-20,-30,-40,-50,-60,-70]){svg.append(svgNode('line',{x1:p,y1:y(v),x2:w-10,y2:y(v),stroke:'var(--line2)'}));const text=svgNode('text',{x:3,y:y(v)+4,fill:'var(--dim)','font-size':11});text.textContent=v;svg.append(text);}
  if(Number.isFinite(target))svg.append(svgNode('line',{x1:p,x2:w-10,y1:y(target),y2:y(target),stroke:'var(--amber)','stroke-dasharray':'6 4'}));
  for(const [curve,color] of [[data.antes,'var(--cyan)'],[data.depois,'var(--green)']]){
    if(!curve)continue;let d='',connected=false,last=0;
    for(const [t,m] of curve.pontos){if(!Number.isFinite(m)){connected=false;continue;}if(t-last>curve.passo_max_s*2+.2)connected=false;d+=(connected?' L':' M')+x(t)+' '+y(m);connected=true;last=t;}
    svg.append(svgNode('path',{d,fill:'none',stroke:color,'stroke-width':1.6}));
  }
  for(const t of [0,maxT/2,maxT]){const label=svgNode('text',{x:x(t),y:h-4,fill:'var(--dim)','font-size':11,'text-anchor':t===0?'start':t===maxT?'end':'middle'});label.textContent=t.toFixed(1)+'s';svg.append(label);}
}
async function inspect(item){
  const epoch=++inspectEpoch;q('detail').hidden=false;q('detail-name').textContent=item.nome;q('chart').replaceChildren();q('detail-status').textContent='Medindo curva real…';
  const a=q('player');a.pause();comparison=null;
  const versions=state.versions.filter(v=>v.fonte===item.url);
  const sel=q('version');sel.replaceChildren();const opt=document.createElement('option');opt.value='';opt.textContent='Somente original';sel.append(opt);
  for(const v of versions){const o=document.createElement('option');o.value=v.url;o.textContent=new Date(v.quando*1000).toLocaleString()+' · '+v.perfil+' · '+v.modo+' · '+fmt(v.depois?.lufs,'LUFS');sel.append(o);}
  if(item.result&&!versions.some(v=>v.url===item.result)){const o=document.createElement('option');o.value=item.result;o.textContent='Última versão desta sessão';sel.append(o);}
  sel.value=item.result||'';
  async function refresh(){
    const rev=++inspectEpoch;const result=sel.value;const v=versions.find(x=>x.url===result);
    comparison={a:item.url,b:result,la:v?.antes?.lufs??item.before?.lufs,lb:v?.depois?.lufs??item.after?.lufs,side:'a'};
    window.dispatchEvent(new CustomEvent('orfeu-master-r40',{detail:{url:item.url,name:item.nome,b:result,aMetrics:v?.antes??item.before??null,bMetrics:result?(v?.depois??item.after??null):null}}));
    a.pause();a.src=item.url;a.volume=1;q('side-b').disabled=!result;q('equal').disabled=!result;applyGain();q('chart').replaceChildren();q('detail-status').textContent='Medindo curva real…';
    try{const data=await window.__ORFEU.API.post('/api/qualidade/curva',{url:item.url,resultado:result||null});if(rev!==inspectEpoch)return;chart(data,v?.alvo_lufs??Number(q('target').value));q('detail-status').textContent='LUFS momentâneo (400 ms) · ciano: A · verde: B · amarelo: alvo. Valores abaixo de -70 ficam no limite do gráfico; silêncio sem linha.';}catch(e){if(rev===inspectEpoch)q('detail-status').textContent='Curva indisponível: '+e.message;}
  }
  sel.onchange=refresh;if(epoch===inspectEpoch)await refresh();
}
function applyGain(){if(!comparison)return;const {la,lb,side}=comparison;const equal=q('equal').checked&&Number.isFinite(la)&&Number.isFinite(lb);const db=equal?Math.min(la,lb)-(side==='a'?la:lb):0;q('player').volume=Math.pow(10,db/20);q('gain-note').textContent=equal?'Atenuação '+db.toFixed(1)+' dB (sem amplificação)':'Volume original da versão; equalização requer LUFS medido em A e B.';}
function switchSide(side){if(!comparison||!comparison[side])return;const a=q('player'),t=a.currentTime||0,play=!a.paused,rev=++switchEpoch;const source=comparison[side];comparison.side=side;a.pause();a.src=source;applyGain();a.addEventListener('loadedmetadata',()=>{if(rev!==switchEpoch||a.getAttribute('src')!==source)return;a.currentTime=Math.min(t,Math.max(0,a.duration-.01));if(play)a.play().catch(()=>{});},{once:true});}
let switchEpoch=0;
function render(){return `<div class="screen-head"><h1>Qualidade sonora</h1><span class="subtitle">Masterização, acabamento analógico e equilíbrio de volume · local</span></div>
<style>#scr-qualidade .qs-grid{display:grid;grid-template-columns:minmax(250px,310px) minmax(0,1fr);gap:14px}#scr-qualidade .qs-table{width:100%;border-collapse:collapse;font-size:12px}#scr-qualidade .qs-table th,#scr-qualidade .qs-table td{text-align:left;padding:9px 6px;border-bottom:1px solid var(--line);vertical-align:top}#scr-qualidade .qs-table th{color:var(--cyan)}#scr-qualidade .qs-ctrl{display:flex;flex-direction:column;gap:5px}#scr-qualidade .qs-ctrl .field{width:100%}#scr-qualidade progress{width:100%;accent-color:var(--cyan)}@media(max-width:1050px){#scr-qualidade .qs-grid{grid-template-columns:1fr}}</style>
<div class="qs-grid"><div class="panel"><div class="panel-t">1 · Régua e perfil</div><div class="stack" style="padding:14px">
<label class="qs-ctrl">Acabamento<select class="field" id="qs-profile"><option value="original">Original / sem coloração</option><option value="hifi">Vinil Hi-Fi · calor suave</option><option value="vintage">Vinil Vintage · oscilação e cor</option></select></label>
<label class="qs-ctrl">Controle de volume<select class="field" id="qs-mode"><option value="uniformizar">Uniformizar músicas entre si</option><option value="nivelar">Equilibrar trechos · suave</option><option value="nivelar_forte">Equilibrar trechos · régua forte</option><option value="nenhum">Sem normalização (somente teto)</option></select></label>
<div class="lbl">Uniformizar usa ganho constante; equilibrar usa ganho variável lento. A régua forte reduz mais a dinâmica e pode realçar ruído. Não amplifica silêncio absoluto.</div>
<label class="qs-ctrl">Volume percebido alvo (LUFS)<input class="field" id="qs-target" type="number" required min="-30" max="-8" step="0.5" value="-16"></label>
<label class="qs-ctrl">Teto de pico verdadeiro (dBTP)<input class="field" id="qs-peak" type="number" required min="-6" max="-1" step="0.5" value="-1.5"></label>
<label class="qs-ctrl">Saída<select class="field" id="qs-format"><option value="wav">WAV 24 bits · sem perdas</option><option value="flac">FLAC 24 bits · sem perdas</option><option value="mp3">MP3 · comprimido</option></select></label>
<div class="lbl">Vinil é uma simulação de timbre, não uma recuperação de frequências perdidas. O limite de pico pode impedir o alvo de volume.</div>
<button class="btn" id="qs-measure">Medir selecionadas</button><button class="btn pri" id="qs-run">▶ Converter selecionadas</button><button class="btn" id="qs-stop" disabled>Parar após a faixa atual</button><button class="btn" id="qs-resume" disabled>Retomar pendências / falhas</button></div></div>
<div class="panel" style="min-width:0"><div class="panel-t">2 · Acervo e resultados medidos</div><div class="stack" style="padding:14px"><div class="row" style="flex-wrap:wrap;gap:6px"><button class="btn" id="qs-import">＋ Importar originais</button><input type="file" id="qs-file" multiple accept="audio/*,video/*,.flac,.aiff,.aif,.wma,.opus,.mp4,.m4v,.mov,.webm,.mkv,.avi,.mpeg,.mpg" hidden><button class="btn" id="qs-reload">Atualizar Biblioteca</button><button class="btn" id="qs-all">Selecionar visíveis</button><button class="btn" id="qs-none">Desmarcar tudo</button><button class="btn" id="qs-clear">Limpar lista</button></div><input class="field" id="qs-search" placeholder="Buscar na lista" aria-label="Buscar na lista"><div class="lbl" id="qs-count"></div><progress id="qs-progress" value="0" max="1"></progress><div id="qs-status" class="lbl" role="status" aria-live="polite">Aguardando arquivos.</div><pre id="qs-imports" style="white-space:pre-wrap;color:var(--red)"></pre><div style="overflow:auto"><table class="qs-table"><thead><tr><th>✓</th><th>Áudio</th><th>Antes</th><th>Depois</th><th>Pico</th><th>Estado</th><th>Escutar / baixar</th></tr></thead><tbody id="qs-rows"></tbody></table></div><div class="lbl">A = original · B = versão tratada. Resultados são novos arquivos na Biblioteca. Sem medição, a régua mostra “—”.</div></div></div></div><div class="panel" id="qs-detail" hidden style="margin-top:14px"><div class="panel-t">3 · Diagnóstico e histórico <span id="qs-detail-name"></span></div><div class="stack" style="padding:14px"><label>Versão <select class="field" id="qs-version"></select></label><div class="row" style="gap:8px;flex-wrap:wrap"><button class="btn" id="qs-side-a">Original A</button><button class="btn" id="qs-side-b">Tratada B</button><label><input type="checkbox" id="qs-equal" checked> Igualar loudness na escuta</label></div><audio controls preload="metadata" id="qs-player" style="width:100%"></audio><div class="lbl" id="qs-gain-note"></div><svg id="qs-chart" viewBox="0 0 800 240" role="img" aria-label="Curva medida de loudness antes e depois" style="width:100%;max-height:300px"></svg><div class="lbl" id="qs-detail-status" role="status"></div></div></div>`;}
function init(){applyPrefs(load(prefKey));for(const k of fields)q(k).addEventListener('change',()=>store(prefKey,prefs()));state.resume=load(batchKey);q('resume').disabled=!state.resume?.pending?.length;q('resume').onclick=()=>{applyPrefs(state.resume.prefs);run(false,true);};q('side-a').onclick=()=>switchSide('a');q('side-b').onclick=()=>switchSide('b');q('equal').onchange=applyGain;q('import').onclick=()=>q('file').click();q('file').onchange=()=>{const files=[...q('file').files];q('file').value='';importFiles(files);};q('reload').onclick=()=>reload().catch(e=>q('status').textContent=e.message);q('search').oninput=draw;q('all').onclick=()=>{for(const x of visible())state.selected.add(x.url);draw();};q('none').onclick=()=>{state.selected.clear();draw();};q('clear').onclick=()=>{state.items.clear();state.selected.clear();draw();};q('measure').onclick=()=>run(true);q('run').onclick=()=>run(false);q('stop').onclick=()=>{state.stop=true;q('status').textContent='Parada solicitada; aguardando a faixa atual.';};draw();reload().catch(e=>q('status').textContent='Biblioteca: '+e.message);}
async function masterSelect(url){
 if(state.busy)throw Error('Aguarde o processamento atual.');if(!state.items.has(url))await reload();const item=state.items.get(url);if(!item)throw Error('Fonte local não encontrada.');
 lock(true);try{item.before=await window.__ORFEU.API.post('/api/qualidade/analisar',{url});item.status='Medida';await inspect(item);return item.before}finally{lock(false)}
}
async function masterProcess(url){
 if(state.busy)throw Error('Aguarde o processamento atual.');const item=state.items.get(url);if(!item?.before)throw Error('Meça o original antes de criar uma cópia.');
 if(!q('target').reportValidity()||!q('peak').reportValidity())throw Error('Alvo ou teto inválido.');const params={modo:q('mode').value,perfil:q('profile').value,alvo:Number(q('target').value),teto:Number(q('peak').value),formato:q('format').value};lock(true);
 try{const r=await window.__ORFEU.API.post('/api/qualidade/processar',{url,...params});if(!r.url||!r.antes||!r.depois)throw Error('Resultado sem recibo de medição.');item.before=r.antes;item.after=r.depois;item.result=r.url;item.status=r.avisos?.length?'Concluída com aviso: '+r.avisos.join(' '):'Concluída';state.versions.unshift({...r,fonte:url,quando:r.quando||Date.now()/1000});await inspect(item);return r;}finally{lock(false)}
}
function masterPlay(side){if(!comparison||!comparison[side])return;const a=q('player');if(comparison.side===side&&!a.paused){a.pause();return}if(comparison.side!==side)switchSide(side);a.play().catch(()=>{});}
function masterSeek(side,ratio){if(!comparison||!comparison[side]||!Number.isFinite(ratio))return;const a=q('player'),r=Math.max(0,Math.min(1,ratio));const seek=()=>{if(Number.isFinite(a.duration))a.currentTime=Math.max(0,Math.min(a.duration-.01,a.duration*r))};if(comparison.side!==side){switchSide(side);a.addEventListener('loadedmetadata',seek,{once:true})}else seek()}
function masterToggle(){if(comparison?.b)switchSide(comparison.side==='a'?'b':'a')}
function masterSide(){return comparison?.side||'a'}
window.ORFEUQualidade={icon:'◉',nome:'Qualidade sonora',render,init,adicionar:add,refreshBatchUI:reportBatch,masterSelect,masterProcess,masterPlay,masterSeek,masterToggle,masterSide,inspecionar:url=>{if(state.items.has(url))return inspect(state.items.get(url))},stopAudio:()=>q('player')?.pause()};
})();


