/* Sequenciador de bateria e samples do acervo. */
window.ORFEULoops=(()=>{
'use strict';
let root=null,p=null,busy=false,undo=[],redo=[],url=null,selected=0,available=[],session=null;
const q=id=>root.querySelector('#lp-'+id),api=()=>window.__ORFEU.API;
const names=['Bumbo','Caixa','Chimbal fechado','Chimbal aberto','Tom','Palmas'];
const clone=x=>JSON.parse(JSON.stringify(x));
const fresh=()=>({bpm:120,compassos:1,swing:0,seed:0,pads:names.map(()=>({passos:Array(16).fill(0),ganho_db:0,balanco:0,mudo:false,sample:null}))});
const key='orfeu-loops-v1';
function msg(s){q('status').textContent=s}
function stop(){if(root)q('audio').pause()}
function invalidate(){stop();q('audio').removeAttribute('src');q('audio').load();url=null;q('wav').hidden=true;q('arrange').disabled=true;}
function persist(){try{localStorage.setItem(key,JSON.stringify(p))}catch(_){}session?.save(p)}
function edit(fn){if(busy)return;const old=clone(p);try{fn();if(JSON.stringify(old)===JSON.stringify(p))return;undo.push(old);undo=undo.slice(-50);redo=[];invalidate();persist();draw()}catch(e){p=old;msg(e.message);draw()}}
function restore(a,b){if(!a.length||busy)return;b.push(clone(p));p=a.pop();invalidate();persist();draw()}
function num(id,lo,hi,int=false){const e=q(id),n=Number(e.value);if(e.value===''||!Number.isFinite(n)||n<lo||n>hi||(int&&!Number.isInteger(n)))throw Error('Valor inválido: '+id);return n}
function node(tag,text){const e=document.createElement(tag);if(text!=null)e.textContent=text;return e}
function draw(){
 q('bpm').value=p.bpm;q('bars').value=p.compassos;q('swing').value=p.swing*100;q('seed').value=p.seed;
 q('undo').disabled=!undo.length;q('redo').disabled=!redo.length;
 const body=q('grid');body.replaceChildren();
 p.pads.forEach((pad,i)=>{
  const row=node('tr'),head=node('th'),b=node('button',names[i]+(pad.sample?' · sample':''));
  b.className='btn sm';b.type='button';b.onclick=()=>{selected=i;draw()};head.append(b);row.append(head);
  const mute=node('input');mute.type='checkbox';mute.checked=pad.mudo;mute.setAttribute('aria-label','Silenciar '+names[i]);mute.onchange=()=>edit(()=>{pad.mudo=mute.checked});const m=node('td');m.append(mute);row.append(m);
  pad.passos.forEach((v,j)=>{
   const td=node('td'),step=node('button',v?String(v):'·');step.type='button';
   step.className='lp-step'+(v?' active':'')+(j%4===0?' beat':'');step.setAttribute('aria-label',names[i]+' passo '+(j+1));step.setAttribute('aria-pressed',String(!!v));step.title=names[i]+' passo '+(j+1)+' · '+v;
   step.onclick=()=>edit(()=>{pad.passos[j]=v?0:num('velocity',1,127,true)});td.append(step);row.append(td);
  });body.append(row)
 });
 const pad=p.pads[selected];q('pad').value=selected;q('gain').value=pad.ganho_db;q('pan').value=pad.balanco;
 q('sample-state').textContent=pad.sample?'Sample: '+pad.sample.url.split('/').pop()+' · '+pad.sample.duracao_ms+' ms':'Instrumento sintético original';
 q('clear-sample').disabled=!pad.sample;q('count').textContent=p.pads.reduce((n,x)=>n+(x.mudo?0:x.passos.filter(Boolean).length),0)+' passos ativos por compasso · '+(p.compassos*240/p.bpm).toFixed(3)+' s';
}
async function task(fn){if(busy)return;busy=true;q('fields').disabled=true;try{await fn()}catch(e){msg('Falha: '+e.message)}finally{busy=false;q('fields').disabled=false;draw()}}
async function sources(){const r=await api().get('/api/biblioteca');available=(r.sons||[]).filter(x=>typeof x.url==='string'&&x.url.startsWith('/gerados/')&&/\.(wav|flac|mp3|ogg|opus|aiff?|m4a|aac)$/i.test(x.url));q('source').replaceChildren(new Option('Escolha áudio do acervo…',''),...available.map(x=>new Option(x.nome||x.url,x.url)))}
async function mount(target){
 if(root)return;root=target;p=fresh();let legacy=null;
 try{const old=JSON.parse(localStorage.getItem(key)||'null');if(old&&Array.isArray(old.pads)&&old.pads.length===6&&old.pads.every(x=>Array.isArray(x.passos)&&x.passos.length===16))legacy=old}catch(_){}
 root.innerHTML='<style>#lp-table{border-collapse:separate;border-spacing:3px;width:max-content;min-width:100%}#lp-table th{text-align:left;font-size:12px;white-space:nowrap}.lp-step{width:32px;height:34px;border-radius:5px;background:#202c40;color:#9aacbf;border:1px solid #38475e;font:11px system-ui;cursor:pointer}.lp-step.beat{border-left:3px solid #7891a9}.lp-step.active{background:#17657c;color:#fff;border-color:#54d4e9}.lp-step:focus-visible{outline:2px solid #ffc35a}</style><div class="panel-t">♫ Samples e loops · bateria de 16 passos</div><fieldset id="lp-fields" class="stack" style="border:0;padding:12px;min-width:0"><div class="row" style="gap:8px;flex-wrap:wrap"><label>BPM <input id="lp-bpm" class="field" type="number" min="40" max="240" step=".1" style="width:90px"></label><label>Compassos <input id="lp-bars" class="field" type="number" min="1" max="8" style="width:72px"></label><label>Swing (%) <input id="lp-swing" class="field" type="number" min="0" max="45" step="1" style="width:78px"></label><label>Semente <input id="lp-seed" class="field" type="number" min="0" max="2147483647" style="width:100px"></label><button id="lp-tempo" class="btn sm">Aplicar</button><button id="lp-preset" class="btn sm">Ritmo básico</button><button id="lp-clear" class="btn sm">Limpar passos</button><button id="lp-undo" class="btn sm">↶</button><button id="lp-redo" class="btn sm">↷</button></div><div class="row" style="gap:8px;flex-wrap:wrap"><label>Intensidade dos novos passos <input id="lp-velocity" class="field" type="number" min="1" max="127" value="100" style="width:75px"></label><span id="lp-count" class="lbl"></span></div><div style="overflow:auto"><table id="lp-table"><thead><tr><th>Pad</th><th>M</th>'+Array.from({length:16},(_,i)=>'<th>'+String(i+1)+'</th>').join('')+'</tr></thead><tbody id="lp-grid"></tbody></table></div><div class="panel" style="padding:10px"><div class="row" style="gap:8px;flex-wrap:wrap"><label>Pad <select id="lp-pad" class="field">'+names.map((n,i)=>'<option value="'+i+'">'+n+'</option>').join('')+'</select></label><label>Ganho dB <input id="lp-gain" class="field" type="number" min="-60" max="6" step=".5" style="width:75px"></label><label>Balanço <input id="lp-pan" class="field" type="number" min="-1" max="1" step=".05" style="width:75px"></label><button id="lp-pad-apply" class="btn sm">Aplicar pad</button></div><div class="row" style="gap:8px;flex-wrap:wrap;margin-top:8px"><select id="lp-source" class="field" style="max-width:270px"></select><button id="lp-reload" class="btn sm">Atualizar acervo</button><label>Início (ms) <input id="lp-offset" class="field" type="number" min="0" value="0" style="width:85px"></label><label>Duração (ms) <input id="lp-duration" class="field" type="number" min="20" max="3000" value="250" style="width:85px"></label><button id="lp-sample" class="btn sm">Aplicar sample</button><button id="lp-clear-sample" class="btn sm">Restaurar instrumento</button></div><div id="lp-sample-state" class="lbl"></div></div><div class="row" style="gap:8px;flex-wrap:wrap"><label><input id="lp-register" type="checkbox" checked> Salvar na Biblioteca</label><button id="lp-render" class="btn pri">Renderizar loop</button><button id="lp-midi" class="btn sm">Exportar MIDI bateria</button><a id="lp-wav" class="btn sm" hidden download>⬇ WAV</a><button id="lp-arrange" class="btn sm" disabled>＋ Enviar ao Arranjador</button></div><audio id="lp-audio" controls loop style="width:100%"></audio><div class="lbl">Seis pads sintéticos ou recortes de áudio do acervo. O padrão 4/4 se repete por 1–8 compassos. Swing atrasa os passos pares; caudas atravessam a emenda circularmente. Render estéreo 48 kHz float32. MIDI exporta o ritmo e velocidades, não os samples. Rascunho local e histórico de sessão.</div></fieldset><div id="lp-status" role="status" class="lbl" style="padding:0 12px 12px"></div>';
 q('tempo').onclick=()=>edit(()=>{p.bpm=num('bpm',40,240);p.compassos=num('bars',1,8,true);p.swing=num('swing',0,45)/100;p.seed=num('seed',0,2147483647,true)});
 q('preset').onclick=()=>edit(()=>{const pats=[[0,8],[4,12],[0,2,4,6,8,10,12,14],[7,15],[],[]];p.pads.forEach((pad,i)=>{pad.passos=Array.from({length:16},(_,j)=>pats[i].includes(j)?(i===2?72:110):0);pad.mudo=false})});
 q('clear').onclick=()=>edit(()=>p.pads.forEach(x=>x.passos.fill(0)));
 q('undo').onclick=()=>restore(undo,redo);q('redo').onclick=()=>restore(redo,undo);
 q('pad').onchange=()=>{selected=Number(q('pad').value);draw()};
 q('pad-apply').onclick=()=>edit(()=>{p.pads[selected].ganho_db=num('gain',-60,6);p.pads[selected].balanco=num('pan',-1,1)});
 q('reload').onclick=()=>task(sources);
 q('sample').onclick=()=>task(async()=>{const u=q('source').value;if(!u)throw Error('Selecione um áudio.');const info=await api().post('/api/arranjo/fonte',{url:u}),a=num('offset',0,1800000,true),d=num('duration',20,3000,true);if(a+d>info.duracao_ms)throw Error('Recorte excede a fonte.');undo.push(clone(p));undo=undo.slice(-50);redo=[];p.pads[selected].sample={url:u,identidade:info.identidade,inicio_ms:a,duracao_ms:d};invalidate();persist();msg('Sample aplicado ao pad.');});
 q('clear-sample').onclick=()=>edit(()=>{p.pads[selected].sample=null});
 q('render').onclick=()=>task(async()=>{msg('Renderizando…');window.ORFEUStopMixer?.();window.ORFEUMidi?.stop();window.ORFEUArranjo?.stop();stop();const r=await api().post('/api/loops/render',{projeto:p,biblioteca:q('register').checked});url=r.url;q('audio').src=url;q('wav').href=url;q('wav').hidden=false;q('arrange').disabled=false;msg('Loop pronto · '+(r.frames/r.taxa_hz).toFixed(3)+' s · '+r.hits+' disparos · ganho global '+r.ganho_global.toFixed(3));});
 q('midi').onclick=()=>task(async()=>{const r=await fetch('/api/loops/midi',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});if(!r.ok)throw Error((await r.json()).erro);const u=URL.createObjectURL(await r.blob()),a=node('a');a.href=u;a.download='ORFEU-loop.mid';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);msg('MIDI de percussão exportado.');});
 q('arrange').onclick=()=>{if(url){stop();window.ORFEUArranjo?.importStems([{url,nome:'Loop de percussão'}]);}};
 q('audio').onplay=()=>{window.ORFEUStopMixer?.();window.ORFEUMidi?.stop();window.ORFEUArranjo?.stop()};
 const disk=document.createElement('div');disk.id='lp-disk';disk.className='lbl';disk.setAttribute('role','status');q('status').after(disk);
 session=window.ORFEUSessao.draft('loops',s=>disk.textContent=s);busy=true;q('fields').disabled=true;
 try{const d=await session.load(legacy);if(d)p=d}
 finally{busy=false;q('fields').disabled=false;draw();task(sources)}

}
return {mount,stop};
})();

