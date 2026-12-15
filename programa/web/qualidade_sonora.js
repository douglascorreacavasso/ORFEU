/* Bancada de masterizacao: a interface so exibe medicoes devolvidas pela API. */
(function(){
'use strict';
const state={items:new Map(),selected:new Set(),busy:false,stop:false};
const q=id=>document.getElementById('qs-'+id);
const audioExt=/\.(wav|flac|mp3|m4a|aac|ogg|opus|aiff|aif|wma)$/i;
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
    td(tr,actions);
  }
  if(!rows.rows.length){const tr=rows.insertRow(),c=tr.insertCell();c.colSpan=7;c.textContent='Nenhum áudio nesta lista. Importe arquivos ou carregue a Biblioteca.';}
  count();
}
function count(){q('count').textContent=state.selected.size+' selecionada(s) · '+state.items.size+' na lista';}
function lock(busy){state.busy=busy;for(const id of ['import','reload','all','none','run','measure','clear','profile','mode','target','peak','format'])q(id).disabled=busy;q('stop').disabled=!busy;draw();}
async function reload(){const r=await window.__ORFEU.API.get('/api/biblioteca');for(const x of r.sons||[])if(isAudio(x)&&!state.items.has(x.url))add(x,false,false);draw();}
async function run(measureOnly){
  if(state.busy)return;const urls=[...state.selected];if(!urls.length){q('status').textContent='Selecione pelo menos um áudio.';return;}
  const target=Number(q('target').value),peak=Number(q('peak').value);
  if(!measureOnly&&(!q('target').reportValidity()||!q('peak').reportValidity()))return;
  const params={modo:q('mode').value,perfil:q('profile').value,alvo:target,teto:peak,formato:q('format').value};
  state.stop=false;lock(true);let ok=0,errors=0,done=0;
  q('progress').max=urls.length;q('progress').value=0;
  try{for(const url of urls){if(state.stop)break;const item=state.items.get(url);item.status=measureOnly?'Medindo…':'Processando…';draw();q('status').textContent='Faixa '+(done+1)+' de '+urls.length+': '+item.nome;
    try{const r=await window.__ORFEU.API.post('/api/qualidade/'+(measureOnly?'analisar':'processar'),{url,...params});
      if(measureOnly){item.before=r;item.status='Medida';}else{item.before=r.antes;item.after=r.depois;item.result=r.url;item.status=r.avisos?.length?'Concluída com aviso: '+r.avisos.join(' '):'Concluída';}ok++;
    }catch(e){item.status='Falha: '+e.message+(item.result?' (B anterior preservado)':'');errors++;}
    done++;q('progress').value=done;draw();
  }}finally{lock(false);q('status').textContent=(state.stop?'Interrompido entre faixas. ':'')+done+' de '+urls.length+' contabilizadas · '+ok+' OK · '+errors+' falhas.';}
}
async function importFiles(files){if(state.busy||!files.length)return;lock(true);state.stop=false;let ok=0,errors=0,done=0;q('progress').max=files.length;q('progress').value=0;
  try{for(const f of files){if(state.stop)break;q('status').textContent='Importando original: '+f.name;const fd=new FormData();fd.append('arquivo',f);
    try{const response=await fetch('/api/qualidade/importar',{method:'POST',body:fd}),r=await response.json();if(!response.ok||!r.url)throw Error(r.erro||'Falha na importação');add({...r,before:r,status:'Original preservado'});ok++;}catch(e){errors++;q('imports').textContent+=f.name+': '+e.message+'\n';}done++;q('progress').value=done;
  }}finally{lock(false);q('status').textContent=done+' de '+files.length+' importações contabilizadas · '+ok+' OK · '+errors+' falhas.';}}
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
<button class="btn" id="qs-measure">Medir selecionadas</button><button class="btn pri" id="qs-run">▶ Converter selecionadas</button><button class="btn" id="qs-stop" disabled>Parar após a faixa atual</button></div></div>
<div class="panel" style="min-width:0"><div class="panel-t">2 · Acervo e resultados medidos</div><div class="stack" style="padding:14px"><div class="row" style="flex-wrap:wrap;gap:6px"><button class="btn" id="qs-import">＋ Importar originais</button><input type="file" id="qs-file" multiple accept="audio/*,.flac,.aiff,.aif,.wma,.opus" hidden><button class="btn" id="qs-reload">Atualizar Biblioteca</button><button class="btn" id="qs-all">Selecionar visíveis</button><button class="btn" id="qs-none">Desmarcar tudo</button><button class="btn" id="qs-clear">Limpar lista</button></div><input class="field" id="qs-search" placeholder="Buscar na lista" aria-label="Buscar na lista"><div class="lbl" id="qs-count"></div><progress id="qs-progress" value="0" max="1"></progress><div id="qs-status" class="lbl" role="status" aria-live="polite">Aguardando arquivos.</div><pre id="qs-imports" style="white-space:pre-wrap;color:var(--red)"></pre><div style="overflow:auto"><table class="qs-table"><thead><tr><th>✓</th><th>Áudio</th><th>Antes</th><th>Depois</th><th>Pico</th><th>Estado</th><th>Escutar / baixar</th></tr></thead><tbody id="qs-rows"></tbody></table></div><div class="lbl">A = original · B = versão tratada. Resultados são novos arquivos na Biblioteca. Sem medição, a régua mostra “—”.</div></div></div></div>`;}
function init(){q('import').onclick=()=>q('file').click();q('file').onchange=()=>{const files=[...q('file').files];q('file').value='';importFiles(files);};q('reload').onclick=()=>reload().catch(e=>q('status').textContent=e.message);q('search').oninput=draw;q('all').onclick=()=>{for(const x of visible())state.selected.add(x.url);draw();};q('none').onclick=()=>{state.selected.clear();draw();};q('clear').onclick=()=>{state.items.clear();state.selected.clear();draw();};q('measure').onclick=()=>run(true);q('run').onclick=()=>run(false);q('stop').onclick=()=>{state.stop=true;q('status').textContent='Parada solicitada; aguardando a faixa atual.';};draw();reload().catch(e=>q('status').textContent='Biblioteca: '+e.message);}
window.ORFEUQualidade={icon:'◉',nome:'Qualidade sonora',render,init,adicionar:add};
})();
