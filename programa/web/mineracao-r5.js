(()=>{'use strict';
const $=(s,e=document)=>e.querySelector(s),$$=(s,e=document)=>Array.from(e.querySelectorAll(s));let root=null,timer=null,data=null,selected=null,mode='mine',busy=false,banks=null,nativeReview=null,legacyReview=false,reviewSelected=null;
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const importedByUrl=new Map();let incremental=null;let productFlow=null;let mining=null;let recentImports=[],importFailures=[];let historyOpen=false,technicalOpen=false,failuresOpen=false,archiveOpen=false;let batchQueue=[],batchScheduled=false,batchDispatch=false;let requestedNewBatch=null;let groupScope="";let batchScope="";
const safeImportAudio=u=>typeof u==='string'&&/^\/gerados\/[^/?#]+\.(wav|mp3|flac|ogg|opus|m4a|aac|aiff?|wma|mp4|m4v|mov|webm|mkv|avi|mpeg|mpg)$/i.test(u);
const safeImportCover=u=>typeof u==='string'&&/^\/gerados\/[^/?#]+\.(png|jpeg|jpg|webp)$/i.test(u);
function importedRecord(x,prior={}){
 if(!safeImportAudio(x.url))return null;return {...prior,...x,id:'import:'+x.url,url:x.url,name:x.filename||prior.filename||x.name||x.nome||prior.name||'Original importado',imported:true,state:'imported',duration:x.duration??x.duracao??prior.duration,cover:x.capa||x.cover||prior.cover,reference_audio:x.url,group_label:x.group_label||x.source_metadata?.group_label||prior.group_label||((x.tags||[]).find(t=>typeof t==='string'&&t.startsWith('grupo_usuario:'))||'').slice(14)};
}
function rememberImports(rows,failures=[],startNew=false){requestedNewBatch=startNew?rows.map(x=>({url:x.url,sha:x.source_sha256,scope:x.group_label?"group:"+x.group_label:"ungrouped"})):null;recentImports=[];importFailures=failures.slice(0,100);for(const x of rows){const m=importedRecord(x);if(m){importedByUrl.set(m.url,m);recentImports.push(m.url)}}}
async function loadImportedCatalog(){try{const j=await api('/api/r5/catalogo/fluxo');productFlow=j;const live=new Set((j.inputs||[]).map(x=>x.url));for(const k of importedByUrl.keys())if(!live.has(k))importedByUrl.delete(k);for(const x of (j.inputs||[])){if(x.source_kind!=='native_biblioteca'||!Array.isArray(x.tags))continue;const prior=importedByUrl.get(x.url)||{};const rec=importedRecord({...x,name:prior.name||x.nome},prior);if(rec)importedByUrl.set(rec.url,rec)}}catch(_){productFlow=null}}
function importRows(){const statuses=new Map((incremental?.items||[]).map(x=>[x.url,x]));for(const [u,x] of importedByUrl){const q=statuses.get(u);x.tech=q||null;x.mining=(q?mining?.jobs?.[q.sha]:null)||Object.values(mining?.jobs||{}).find(j=>j.url===u)||null;if(q?.metrics){Object.assign(x,q.metrics);x.duration=q.metrics.duration??x.duration}}const recent=recentImports.map(u=>importedByUrl.get(u)).filter(Boolean);return recent.concat([...importedByUrl.values()].filter(x=>!recentImports.includes(x.url)))}
const formatDuration=n=>typeof n==='number'&&Number.isFinite(n)&&n>=0?Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0'):'Duração não publicada';
const btn=(t,c,fn)=>{const b=node('button',t,c);b.type='button';b.onclick=fn;return b};
async function miningCommand(payload){const r=await fetch('/api/r5/mining/command',{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-MINING-CSRF':mining.csrf},body:JSON.stringify({...payload,confirmed:true})});const d=await r.json();if(!r.ok)throw Error(d.error);mining=d;await refresh()}
async function api(path,payload){const r=await fetch(path,payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const j=await r.json();if(!r.ok)throw Error(j.error||j.erro||'HTTP '+r.status);return j}
function status(t){$('#r5-mining-note',root).textContent=t}
function meter(p){const n=node('progress');n.max=100;if(typeof p==='number')n.value=p;else n.removeAttribute('value');return n}
function percent(p){return typeof p==='number'?p.toLocaleString('pt-BR')+'%':'—'}
function cover(record){const e=node('div',undefined,'r5-job-cover');if(safeImportCover(record.cover)){const img=node('img');img.src=record.cover;img.alt='Capa cadastrada de '+record.name;e.append(img)}else{e.append(node('span',record.qa_fixture?'QA':'♪'));if(record.imported)e.title='Capa não cadastrada'}return e}
function play(r){if(r.reference_audio)window.__ORFEU.tocar(r.reference_audio,r.name)}
function choose(id){if(selected!==id){selected=id;const detail=$('#r5-job-detail',root);if(detail)detail.scrollTop=0;}draw()}
function panel(id,title,cls,open,onToggle){
 let d=$('#'+id,root);if(!d){d=node('details',undefined,cls);d.id=id;d.append(node('summary',title));d.open=open;d.ontoggle=()=>onToggle(d.open);}
 else d.querySelector('summary').textContent=title;
 return d;
}
const checkpointStages=['technical','decode','vad','separation','validation'];
function inputUnits(job){
 if(!job)return 0;
 if(job.state==='awaiting_validation'||job.state==='archived')return 5;
 const stage=checkpointStages.indexOf(job.stage);if(stage<0)return 0;
 const completed=Number(job.completed_segments),total=Number(job.total_segments);
 const written=Number(job.decoded_bytes_written),expected=Number(job.expected_decode_bytes);
 const partial=stage===1&&Number.isFinite(written)&&Number.isFinite(expected)&&expected>0?Math.min(1,Math.max(0,written/expected)):stage>=2&&Number.isInteger(total)&&total>0&&Number.isInteger(completed)?Math.min(1,Math.max(0,completed/total)):0;
 return Math.min(4.999,stage+partial);
}
const groupLabel=x=>x.group_label||x.source_metadata?.group_label||((x.tags||[]).find(t=>typeof t==='string'&&t.startsWith('grupo_usuario:'))||'').slice(14)||'';
const groupKey=x=>groupLabel(x)?'group:'+groupLabel(x):'ungrouped';
const groupTitle=k=>k==='ungrouped'?'Sem grupo manual':k.startsWith('group:')?k.slice(6):'Todas as entradas (consulta)';
const sourceKey=x=>x.tech?.sha||x.source_sha256||x.source_metadata?.source_sha256||x.mining?.source_sha256||'';
const validSha=x=>/^[a-f0-9]{64}$/.test(sourceKey(x));
const scopedRows=rows=>groupScope?rows.filter(x=>groupKey(x)===groupScope):rows;
function updateGroupSelector(rows){
 const selector=$('#r28-mining-group',root);if(!selector)return;
 const keys=[...new Set([...rows,...(productFlow?.archived_inputs||[])].map(groupKey))].sort();
 const signature=JSON.stringify(keys);if(selector.dataset.signature!==signature){selector.dataset.signature=signature;selector.replaceChildren(new Option('Todas as entradas • consulta, sem lote',''));for(const k of keys)selector.append(new Option(groupTitle(k),k))}
 if(groupScope&&!keys.includes(groupScope)){groupScope='';batchScheduled=false;batchQueue=[];batchScope=''}
 selector.value=groupScope;
 selector.onchange=()=>{if(groupScope!==selector.value){groupScope=selector.value;batchScheduled=false;batchQueue=[];batchScope='';selected=null;status(groupScope?'Grupo selecionado: '+groupTitle(groupScope)+'. Nenhuma próxima faixa iniciada até autorização.':'Consulta geral; lote não autorizado.');draw()}};
}
function batchInfo(rows){
 const techByUrl=new Map((incremental?.items||[]).map(x=>[x.url,x]));
 const keyOf=x=>sourceKey(x)||techByUrl.get(x.url)?.sha||x.url;
 const hash=h=>typeof h==='string'&&/^[a-f0-9]{64}$/.test(h);
 const archivedRows=scopedRows(productFlow?.archived_inputs||[]),unique=new Map(),archiveKeys=new Set();
 for(const x of [...rows,...archivedRows]){
  const k=keyOf(x),job=hash(k)?mining?.jobs?.[k]||x.mining:x.mining;
  if(!unique.has(k)||(!unique.get(k).mining&&job))unique.set(k,{...x,mining:job});
 }
 for(const x of archivedRows)archiveKeys.add(keyOf(x));
 const all=[...unique.values()],total=all.length;
 const products=(productFlow?.approved||[]).filter(x=>x.product_status==='approved'&&hash(x.approval_receipt));
 const belongs=(p,k)=>hash(k)&&(p.tags||[]).includes('proveniencia:'+k);
 const scopedApproved=new Set(products.filter(p=>[...unique.keys()].some(k=>belongs(p,k))).map(p=>p.url+'|'+p.approval_receipt)).size;
 const extracted=x=>{const j=x.mining;return ['awaiting_validation','archived'].includes(j?.state)&&hash(j.receipt_sha256)&&Array.isArray(j.products)&&j.products.length>0&&j.products.every(p=>hash(p.sha256)&&typeof p.url==='string')};
 const validated=x=>{const k=keyOf(x),j=x.mining;return extracted(x)&&j.state==='archived'&&archiveKeys.has(k)&&j.products.every(p=>products.some(y=>belongs(y,k)&&y.url===p.url&&y.approval_receipt===p.sha256))};
 const finished=all.filter(extracted),approved=all.filter(validated);
 const running=all.filter(x=>x.mining?.state==='running');
 const review=all.filter(x=>extracted(x)&&x.mining.state==='awaiting_validation');
 const blocked=all.filter(x=>x.mining?.state==='blocked');
 const waiting=all.filter(x=>x.mining?.state==='waiting_resources'),paused=all.filter(x=>x.mining?.state==='paused');
 const uncertain=all.filter(x=>archiveKeys.has(keyOf(x))&&!x.mining||x.mining&&(!['running','awaiting_validation','archived','blocked','waiting_resources','paused'].includes(x.mining.state)||(['awaiting_validation','archived'].includes(x.mining.state)&&!extracted(x))||(x.mining.state==='archived'&&!validated(x)))).length;
 const pending=all.filter(x=>!x.mining&&!archiveKeys.has(keyOf(x))).length,eligible=all.filter(x=>!x.mining&&validSha(x)&&!archiveKeys.has(keyOf(x)));
 const units=all.reduce((n,x)=>n+(extracted(x)?5:['running','blocked','waiting_resources','paused'].includes(x.mining?.state)?inputUnits(x.mining):0),0);
 const measured=total?Math.min(finished.length===total?100:99.9,Math.floor(1000*units/(total*5))/10):null;
 const finalized=approved.length,finalPercent=total?Math.floor(1000*finalized/total)/10:null;
 return {total,complete:finished.length,measured,finalized,finalPercent,running,waiting,paused,blocked:blocked.length,uncertain,pending,eligible,review:review.length,archives:archiveKeys.size,approved:scopedApproved,registered:rows.length+archivedRows.length,unknown:[...unique.keys()].filter(k=>!hash(k)).length,all};
}
async function advanceBatch(rows){
 if(!batchScheduled||!batchScope||batchScope!==groupScope||batchDispatch||mode!=='mine'||!mining||!productFlow||mining.running>0||mining.worker_live)return;rows=scopedRows(rows);
 if(rows.some(x=>['waiting_resources','paused'].includes(x.mining?.state)||(x.mining?.state==='blocked'&&x.mining?.resume_available))){batchScheduled=false;batchQueue=[];status('Lote pausado: retome a entrada com checkpoint antes de iniciar outra.');draw();return}
 const candidates=new Map(rows.map(x=>[x.url,x]));
 while(batchQueue.length){const item=batchQueue[0],x=candidates.get(item.url);if(x&&!x.mining){if(groupKey(x)!==batchScope||sourceKey(x)!==item.sha){batchScheduled=false;batchQueue=[];status('Lote suspenso: grupo ou SHA mudou.');draw();return}break}batchQueue.shift()}
 if(!batchQueue.length){batchScheduled=false;status('Lote: nenhuma nova entrada autorizada permanece. Revise os resultados ou bloqueios.');draw();return}
 const url=batchQueue[0].url;const x=candidates.get(url);if(!x||!mining.adapter_available){batchScheduled=false;status('Lote suspenso: motor local indisponível.');draw();return}
 batchDispatch=true;
 try{const r=await fetch('/api/r5/mining/command',{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-MINING-CSRF':mining.csrf},body:JSON.stringify({action:'start_scoped',url,confirmed:true,expected_sha:batchQueue[0].sha,group_scope:batchScope})});const j=await r.json();if(!r.ok)throw Error(j.error||'Entrada recusada');mining=j;batchQueue.shift();selected=x.id;status('Lote: próxima entrada iniciada pelo motor local.');}
 catch(e){batchScheduled=false;status('Lote suspenso: '+e.message+' • original preservado.')}
 finally{batchDispatch=false;draw()}
}
function showBatch(rows){
 const b=batchInfo(rows),p=$('#r5-general-progress',root),pct=$('#r5-general-number',root),meta=$('#r5-mining-meta',root),focus=$('#r5-batch-focus',root);
 const available=!!mining&&!!productFlow;
 const live=available&&b.running.length>0;
 pct.textContent=!available||b.finalPercent==null?'—':percent(b.finalPercent);
 if(!available||b.finalPercent==null){p.removeAttribute('value');p.hidden=true}else{p.hidden=false;p.value=b.finalPercent}
 p.setAttribute('aria-label','Conclusão do lote: fontes validadas e arquivadas');
 meta.textContent=!available?'Estado da mineração indisponível':b.total?('Conclusão: '+b.finalized+' / '+b.total+' fontes validadas e arquivadas'):'Fila sem originais cadastrados';
 const container=p.parentElement;
 let ex=$('#r29-extraction',container);
 if(!ex){ex=node('div',undefined,'r29-extraction');ex.id='r29-extraction';container.append(ex)}
 ex.replaceChildren(node('span',available&&b.total?'Extração técnica: '+b.complete+' / '+b.total+' fontes · '+percent(b.measured)+' (etapas, não duração)':'Extração técnica: indisponível'));
 if(available&&b.measured!==null){const bar=meter(b.measured);bar.setAttribute('aria-label','Extração técnica, por etapas verificadas');ex.append(bar)}
 let liveLine=$('#r29-mining-state',container);
 if(!liveLine){liveLine=node('strong',undefined,'r29-mining-state');liveLine.id='r29-mining-state';liveLine.setAttribute('role','status');container.append(liveLine)}
 let line=!available?'SEM CONSULTA — não é possível confirmar atividade':!b.total?'FILA VAZIA — nenhuma fonte cadastrada':live?('EM EXECUÇÃO REPORTADA · '+b.running.length+' fonte(s) · '+(b.running[0].mining?.stage_label||'etapa sem descrição')+(batchScheduled?' · fila sequencial ativa':' · fila sequencial não agendada')):b.waiting.length?'AGUARDANDO RECURSOS - checkpoint preservado; nenhuma separação em execução':b.paused.length?'PAUSADA - retome a entrada explicitamente':(Number(mining?.running)>0||mining?.worker_live)?'SEM EXECUÇÃO NESTE GRUPO — motor ocupado em outra fonte':b.review?'AGUARDANDO VALIDAÇÃO — nenhuma fonte em processamento':b.uncertain?'REVISÃO NECESSÁRIA — evidência de conclusão incompleta':b.blocked?'BLOQUEADA — nenhuma fonte em processamento':b.finalized===b.total?'LOTE VALIDADO E ARQUIVADO — nenhuma fonte em processamento':batchScheduled?'AGENDADA — iniciando somente quando o motor estiver disponível':'AGUARDANDO INÍCIO — nenhuma fonte em processamento';
 liveLine.dataset.state=!available?'unknown':live?'running':b.finalized===b.total&&b.total?'complete':b.waiting.length||b.paused.length?'blocked':b.review||b.uncertain?'review':b.blocked?'blocked':'idle';
 liveLine.textContent=line;
 const current=b.running[0]||b.waiting[0]||b.paused[0]||rows.find(x=>x.mining?.resume_available)||rows.find(x=>x.mining?.state==='awaiting_validation')||rows.find(x=>!x.mining)||rows[0];
 if(focus){focus.textContent=b.running.length?'Ver faixa em processamento':(b.waiting.length||b.paused.length||rows.some(x=>x.mining?.resume_available))?'Ver checkpoint para retomar':b.review?'Revisar resultado':current&&b.pending?'Selecionar próxima entrada':'Consultar fila';focus.disabled=!current;focus.onclick=()=>{if(current){choose(current.id);$('#r5-job-detail',root)?.scrollIntoView({block:'nearest'})}}}
 const batch=$('#r26-batch-run',root);
 if(batch){
  batch.textContent=batchScheduled?'Pausar após faixa atual':b.running.length?'Continuar com pendentes':'Iniciar lote pendente';
  batch.disabled=!available||!groupScope||batchDispatch||(!batchScheduled&&(!b.eligible.length||!mining.adapter_available||b.waiting.length||b.paused.length||b.all.some(x=>x.mining?.state==='blocked'&&x.mining?.resume_available)));
  batch.onclick=async()=>{
   if(batchScheduled){batchScheduled=false;batchQueue=[];status('Agendamento do lote pausado; a faixa atual termina normalmente.');draw();return}
   const next=b.eligible;if(!groupScope)return;
   if(!next.length)return;
   if(!confirm('Iniciar separação local sequencial de '+next.length+' fontes SHA únicas do grupo '+groupTitle(groupScope)+'? A lista atual será congelada; nenhum outro grupo será iniciado. Originais preservados; estimativas aguardam aprovação. Sem clonagem, geração ou treino. A sequência pausa ao sair da tela; a faixa em curso termina.'))return;
   batchScope=groupScope;batchQueue=next.map(x=>({url:x.url,sha:sourceKey(x)}));batchScheduled=true;status('Lote autorizado: '+batchQueue.length+' fontes do grupo '+groupTitle(batchScope)+'.');draw();await advanceBatch(rows);
  }
 }
 const bline=$('#r5-flow-stage',root);
 if(bline){
  bline.replaceChildren(node('div',undefined,'r26-batch-counts'));
  const counts=bline.firstElementChild;
  for(const [label,n] of [['Aguardando início',b.pending],['Em processamento',b.running.length],['Aguardando recursos',b.waiting.length],['Pausadas',b.paused.length],['Para validar',b.review],['Validadas',b.finalized],['Bloqueadas',b.blocked]]){const k=node('span',undefined,'r26-count');k.append(node('strong',available?String(n):'—'),node('small',label));counts.append(k)}
  bline.append(node('small',!available?'Nenhuma conclusão presumida.':b.total?(b.registered+' entradas registradas; '+b.total+' fontes'+(b.unknown?' (inclui '+b.unknown+' sem SHA publicado)':' únicas por SHA')+'. '+b.approved+' resultados aprovados com recibo; '+b.archives+' fontes no histórico.'+(b.uncertain?' · '+b.uncertain+' fonte(s) com evidência incompleta — revisar.':'')+(batchScheduled?' · sequência ativa enquanto nesta tela.':'')):'Fila ativa vazia; adicione originais locais.'));

 }
 if(mode==='mine'){if(available&&b.running.length&&b.measured!==null)window.chrome?.webview?.postMessage('orfeu:mine-progress:'+Math.floor(b.measured));else window.chrome?.webview?.postMessage('orfeu:mine-idle')}
}

function drawNativeReview(){
 const queue=$('#r5-jobs',root),detail=$('#r5-job-detail',root),save=$('#r5-review-save',root);
 const legacy=$('#r33-legacy-review',root)||btn('Histórico anterior','outline',()=>{legacyReview=true;draw()});legacy.id='r33-legacy-review';if(!legacy.isConnected)$('#r5-mining-meta',root).parentElement.append(legacy);
 legacy.textContent='Histórico anterior';legacy.onclick=()=>{legacyReview=true;draw()};
 $('#r5-general-progress',root).hidden=true;$('#r5-general-number',root).textContent='';$('#r5-mining-meta',root).textContent='Revisão por fonte e por pista';
 const old=$('#r5-product-validation',root);if(old)old.remove();
 const inputs=nativeReview.sources||[];if(!inputs.some(x=>x.source_sha===reviewSelected))reviewSelected=inputs[0]?.source_sha||null;
 queue.replaceChildren();detail.replaceChildren();
 for(const x of inputs){const q=node('button',undefined,'r5-job-card'+(x.source_sha===reviewSelected?' on':''));q.type='button';q.append(node('span','♫','r5-abstract-icon'));const txt=node('div');txt.append(node('strong',x.title),node('span','Em revisão · '+x.tracks.length+' estimativas'));q.append(txt);q.onclick=()=>{reviewSelected=x.source_sha;drawNativeReview()};queue.append(q)}
 const selected=inputs.find(x=>x.source_sha===reviewSelected);if(!selected){detail.append(node('p','Nenhuma fonte com pistas verificadas para revisar.','r5-note'));save.disabled=true;return}
 const h=node('div',undefined,'r5-job-head');h.append(node('h2',selected.title),node('span',formatDuration(selected.duration),'r5-job-badge'));detail.append(h);
 const decisions=[];
 const vocal=node('section',undefined,'r33-review-section'),inst=node('section',undefined,'r33-review-section');
 vocal.append(node('h2','Possível correspondência vocal'),node('p','Identidade não confirmada automaticamente; escolha o perfil ou decida depois.','r5-note'));
 inst.append(node('h2','Estimativas de instrumentos e ritmos'));
 for(const x of selected.tracks){
  const row=node('section',undefined,'r33-review-track');row.dataset.assetId=x.asset_id;const top=node('div',undefined,'r33-review-track-top');top.append(btn('▶','mint r5-round',()=>window.__ORFEU.tocar(x.url,x.label)),node('strong',x.label==='vocals'?'Voz extraída (estimativa)':({drums:'Percussão',bass:'Baixo',guitar:'Guitarra',piano:'Teclas',other:'Outros sons'}[x.label]||x.label)),node('span',Number.isFinite(x.rms_dbfs)?x.rms_dbfs.toFixed(1)+' dBFS':'Sem nível medido','r5-job-badge'));
  if(x.descriptor?.tempo_bpm_estimated!=null)top.append(node('span',x.descriptor.tempo_bpm_estimated+' BPM estimados','r5-job-badge'));if(x.rms_dbfs<-50)top.append(node('small','Sinal baixo · não confirma instrumento','r5-note'));row.append(top);
  const ctl=node('div',undefined,'r33-review-actions'),act=node('select'),prof=node('select'),label=node('input');act.setAttribute('aria-label','Decisão '+x.label);prof.setAttribute('aria-label','Perfil existente '+x.label);label.placeholder=x.kind==='voz'?'Nome da nova voz':'Nome do novo instrumento';
  for(const [v,t] of [['defer','Decidir depois'],['link_profile','Vincular ao perfil'],['new_profile','Criar novo perfil']]){const o=node('option',t);o.value=v;act.append(o)}
  prof.append(new Option('Selecionar perfil',''));for(const z of (nativeReview.profiles||[]).filter(z=>z.kind===x.kind))prof.append(new Option(z.name,z.id));
  act.value=x.profile_id?'link_profile':'defer';prof.value=x.profile_id||'';if(x.profile_id)top.append(node('span','Vínculo salvo · em validação','r5-job-badge'));
  const auth=node('input');auth.type='checkbox';const au=node('label',' Uso autorizado');au.prepend(auth);const speech=node('input');speech.type='checkbox';const sp=node('label',' Fala exclusiva sem fundo/canto');sp.prepend(speech);sp.hidden=x.kind!=='voz';
  const compare=node('div',undefined,'r33-review-comparison');
  function preview(){compare.replaceChildren();if(x.kind!=='voz')return;const z=(nativeReview.profiles||[]).find(p=>p.id===prof.value);const sample=z?.samples?.[0];compare.append(node('span','Voz da biblioteca · '+(z?.name||'selecione perfil'),'r5-note'));if(sample){compare.append(btn('▶ Ouvir amostra','outline',()=>window.__ORFEU.tocar(sample.url,sample.name||z.name)));let flip=false;compare.append(btn('⇄ Alternar A/B','outline',()=>{flip=!flip;window.__ORFEU.tocar(flip?x.url:sample.url,flip?'Voz extraída':sample.name)}))}else compare.append(node('small','Sem amostra vinculada para comparar. Não há correspondência presumida.','r5-note'))}
  function toggle(){prof.hidden=act.value!=='link_profile';label.hidden=act.value!=='new_profile';au.hidden=act.value==='defer';sp.hidden=x.kind!=='voz'||act.value==='defer';preview()}act.onchange=toggle;prof.onchange=preview;toggle();
  ctl.append(act,prof,label,au,sp);row.append(ctl);if(x.kind==='voz')row.append(compare);else row.classList.add('r33-inst-row');(x.kind==='voz'?vocal:inst).append(row);
  decisions.push(()=>({asset_id:x.asset_id,action:act.value,profile_id:prof.value,label:label.value,authorized:auth.checked,speech_exclusive:speech.checked}));
 }
 detail.append(vocal,inst);save.disabled=false;save.onclick=async()=>{try{const r=await fetch('/api/r33/review',{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-PROFILE-CSRF':nativeReview.csrf},body:JSON.stringify({source_sha:selected.source_sha,decisions:decisions.map(f=>f())})});const j=await r.json();if(!r.ok)throw Error(j.error);status('Revisão registrada. Perfis e amostras aguardam validação de qualidade; não significa treino concluído.');nativeReview=await api('/api/r33/review');drawNativeReview()}catch(e){status(e.message)}}
}
function draw(){
 if(!root||!data)return;
 if(mode==='review'&&nativeReview?.sources&&!legacyReview){drawNativeReview();return}
 if(mode==='review'&&legacyReview){const b=$('#r33-legacy-review',root);if(b){b.textContent='Revisão por pista';b.onclick=()=>{legacyReview=false;draw()}}}

 const bs=$('#r32-bank-phase',root);if(bs){
  bs.replaceChildren();
  if(banks){
   const phases=[['Mineração',banks.sources_receipt_verified+' fontes / '+banks.tracks_receipt_verified+' pistas'],['Treinando',banks.training_state==='awaiting_profile_validation'?'Aguarda validação':banks.training_state],['Clonando',banks.clone_state==='rodando'?'Em execução'+(Number.isFinite(banks.clone_progress)?' · '+banks.clone_progress+'%':' · progresso não publicado'):banks.clone_state==='fila'?'Na fila':'Nenhuma execução ativa'],['Testando',(banks.quality_receipts||0)+' testes registrados · sem execução ativa'],['Biblioteca',banks.learned_voices+' vozes · '+banks.learned_instruments+' instrumentos · '+banks.learned_rhythms+' ritmos · '+banks.learned_melodies+' melodias aprovados']];
   for(const [title,detail] of phases){const chip=node('div',undefined,'r33-stage-chip');chip.append(node('strong',title),node('small',detail));bs.append(chip)}
   bs.title='Acervo geral: '+(banks.aggregate_descriptors||0)+' descritores, '+(banks.estimated_tempos||0)+' tempos estimados; sem inferência de identidade.';
  }else bs.append(node('span','Acervo: status indisponível; nenhum progresso presumido.'));
 }
 const t=data.training||{},rs=data.records||[],jobs=data.technical_jobs||[];
 const queue=$('#r5-jobs',root),detail=$('#r5-job-detail',root);const priorScroll=queue.scrollTop,detailScroll=detail.scrollTop;const kept=new Map([...queue.querySelectorAll('.r5-job-card[data-job-id]')].map(e=>[e.dataset.jobId,e]));for(const e of [...queue.children])if(!e.matches('.r5-job-card[data-job-id]'))e.remove();
 if(mode==='mine'){
   let failure=$('#r26-import-failures',root);
   if(importFailures.length){
    failure=panel('r26-import-failures',importFailures.length+' falhas na importação','r26-collapsible r26-failures',failuresOpen,v=>failuresOpen=v);
    if(!failure.isConnected)$('.r5-mining-side',root).insertBefore(failure,queue);
    while(failure.children.length>1)failure.lastElementChild.remove();
    const lines=node('div',undefined,'r26-failure-lines');for(const f of importFailures)lines.append(node('p',f.name+': '+f.error));failure.append(lines,node('small','Os demais originais foram preservados.'));
   }else if(failure)failure.remove();
 }
 const ext=data.rms_checkpoint||{},ctl=data.rms_control||{},extPrimary=mode==='mine'&&ext.available&&t.state!=='rodando';
 const pct=$('#r5-general-number',root),p=$('#r5-general-progress',root);
 const labels={running:'Processando (worker confirmado)',paused:'Pausada',complete:'Concluída',complete_with_quarantine:'Concluída com quarentena',idle:'Parada',unconfirmed:'Sem confirmação de execução',pause_requested:'Pausa solicitada; concluindo item',draining:'Encerrando processo',external_worker:'Worker externo',startup_pending:'Início pendente',stale:'Estado não confirmado',stale_worker:'Worker sem heartbeat',stale_launch:'Inicialização não confirmada',error:'Erro de controle'};const actual=ctl.state&&labels[ctl.state]?ctl.state:ext.state;
 const meta=$('#r5-mining-meta',root);if(mode==='review'){meta.textContent='Validação dos resultados locais';p.hidden=true;pct.textContent=''}
 let history=null,historyBody=null,technical=null,technicalBody=null;
 if(mode==='mine'){
  history=panel('r26-history','Histórico técnico anterior (somente leitura)','r26-collapsible r26-history',historyOpen,v=>historyOpen=v);
  technical=panel('r26-technical','Medições técnicas RMS / pico — detalhe','r26-collapsible r26-technical',technicalOpen,v=>technicalOpen=v);
  let technicalDrawer=$('#r33-technical-drawer',root);
  if(!technicalDrawer){technicalDrawer=node('details',undefined,'r33-technical-drawer');technicalDrawer.id='r33-technical-drawer';technicalDrawer.append(node('summary','Detalhes técnicos e históricos (RMS / pico)'));root.insertBefore(technicalDrawer,$('.r5-mining-grid',root))}
  if(!history.isConnected)technicalDrawer.append(history);
  if(!technical.isConnected)technicalDrawer.insertBefore(technical,history);
  historyBody=$('.r26-panel-body',history);if(!historyBody){historyBody=node('div',undefined,'r26-panel-body');history.append(historyBody)}
  technicalBody=$('.r26-panel-body',technical);if(!technicalBody){technicalBody=node('div',undefined,'r26-panel-body');technical.append(technicalBody)}
 }
 let badge=$('#r5-rms-checkpoint',root);if(mode==='mine'&&!badge){badge=node('div',undefined,'r5-rms-checkpoint');badge.id='r5-rms-checkpoint';historyBody.append(badge)}
 if(badge){badge.replaceChildren();badge.dataset.state=ext.available?actual:'unavailable';if(ext.available){badge.append(node('strong','RMS · '+ext.complete_total+' / '+ext.total_short+' · '+labels[actual]),node('span',ext.pending+' pendentes · '+ext.blocked+' bloqueadas'+(ctl.approved_quarantine?' · '+ctl.approved_quarantine+' em quarentena aprovada':'')+(ext.current_index?' · item '+ext.current_index:'')),node('small','Checkpoint '+ext.updated_utc+'; inclui '+ext.prior_complete+' anteriores. '+(ctl.read_only===false?'Controle RMS separado, disponível conforme estado.':'Supervisor externo · somente leitura; gate de instalação não aprovado.')));if(ctl.can_pause===true||ctl.can_resume===true){const op=ctl.can_pause?'pausar':'retomar';badge.append(btn(ctl.can_pause?'Pausar RMS':'Retomar RMS','outline',async()=>{if(!window.confirm(op==='retomar'?'Retomar a fila RMS existente do checkpoint, sem reprocessar concluídas?':'Solicitar pausa no limite do item corrente?'))return;try{const res=await fetch('/api/rms-controle/'+op,{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-RMS-CSRF':ctl.csrf},body:JSON.stringify({confirmed:true})});const j=await res.json();if(!res.ok)throw Error(j.error||'controle recusado');status('Pedido RMS registrado; aguarde o novo estado real.');await refresh()}catch(e){status(e.message)}}));}}else badge.append(node('small',ext.reason||'Checkpoint externo não configurado; nenhuma atividade presumida.'))}

 if(mode==='mine'&&incremental?.history?.available&&badge){const h=incremental.history.tiers.short;badge.replaceChildren(node('strong','Histórico RMS curto · '+h.done+' / '+(h.done+h.blocked)+' · concluído'),node('span',h.blocked+' em quarentena · 0 pendentes'),node('small','Recibo terminal '+h.sha256.slice(0,12)+' · somente leitura'));badge.dataset.state='complete';}
 if(mode==='mine'){
  let area=$('#r5-rms-longs',root);if(!area){area=node('div',undefined,'r5-rms-longs');area.id='r5-rms-longs';area.setAttribute('aria-label','Filas longas independentes, somente leitura');historyBody.append(area)}area.replaceChildren();
  for(const [tier,q] of [['A',data.rms_long_a_checkpoint],['B',data.rms_long_b_checkpoint]]){
   const card=node('section',undefined,'r5-rms-checkpoint r5-long-status');card.id='r5-rms-long-'+tier;card.dataset.state=q?.available?q.state:'unavailable';
   card.append(node('strong','RMS longas '+tier+' • série separada'));
   if(q?.available){const name=labels[q.state]||q.state;card.append(node('span',q.done+' / '+q.total+' medidas • '+name+' • '+q.pending+' pendentes • '+q.blocked+' bloqueadas'+(q.active_item?' • item em medição':'')),meter(q.percent_measured),node('small','Somente leitura • checkpoint '+q.checkpoint_sha256.slice(0,12)+' • '+Math.round(q.checkpoint_age_s)+'s'+(q.worker_live&&q.worker_pid?' • worker '+q.worker_pid:'')));}
   else card.append(node('small','Checkpoint indisponível; nenhuma atividade presumida.'));
   area.append(card)
  }
  const hist=incremental?.history;const separate=node('small',hist?.available?'Histórico verificado: '+hist.done+' medições; '+hist.blocked+' quarentena. C1/C2/C3: '+['C1','C2','C3'].map(k=>k+' '+hist.tiers[k].done).join(' · '):'Histórico independente indisponível.','r5-note');separate.id='r5-rms-long-C1-unverified';area.append(separate);
 }
 if(mode==='mine'){
 const allRows=importRows();updateGroupSelector(allRows);const rows=scopedRows(allRows),done=allRows.filter(x=>x.tech?.state==='complete').length;
 const unique=new Map(allRows.filter(x=>x.tech).map(x=>[x.tech.sha,x.tech]));
 const c={};for(const x of unique.values())c[x.state]=(c[x.state]||0)+1;
 const u=allRows.filter(x=>!x.tech).length;
 technical.querySelector('summary').textContent='Medições técnicas RMS / pico • '+done+' / '+allRows.length+' originais vinculados (acervo inteiro)';
 technicalBody.replaceChildren(node('p','Apenas análise de áudio: '+(c.complete||0)+' fontes únicas concluídas; '+(c.running||0)+' em análise; '+(c.pending||0)+' pendentes; '+(c.quarantine||0)+' em quarentena; '+u+' entradas ainda sem recibo. Não produz pistas.'));
 const pause=btn('Iniciar medições técnicas','outline',async()=>{try{const r=await fetch('/api/r5/incremental/command',{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-TECH-CSRF':incremental.csrf},body:JSON.stringify({action:incremental.mode==='running'?'pause':'start'})});const v=await r.json();if(!r.ok)throw Error(v.error);incremental=v;await refresh()}catch(e){status(e.message)}});pause.id='r5-pause';
 const m=incremental?.mode;pause.textContent=m==='running'?'Pausar medições técnicas':m==='pausing'?'Pausando após faixa atual':m==='paused'||m==='resource_wait'?'Retomar medições técnicas':'Iniciar medições técnicas';pause.disabled=!incremental||incremental.foreign_owner||m==='pausing'||(m!=='running'&&!u&&!(incremental?.counts?.pending>0));
 technicalBody.append(pause);
 let b=$('#r5-flow-stage',root);if(!b){b=node('div',undefined,'r5-flow-stage r26-batch-summary');b.id='r5-flow-stage';$('.r5-mining-sticky',root).append(b)}
 showBatch(rows);
 }
 if(mode==='review'&&productFlow){let v=$('#r5-product-validation',root);if(!v){v=node('section',undefined,'r5-flow-stage');v.id='r5-product-validation';$('.r5-mining-sticky',root).append(v)}v.replaceChildren(node('strong','Resultados locais aguardando validação: '+productFlow.awaiting_validation.length));for(const x of productFlow.awaiting_validation){const row=node('div',undefined,'r5-validation-row');row.append(node('span',x.nome),btn('Aprovar resultado existente','outline',async()=>{if(!window.confirm('Confirmar aprovação deste resultado produzido localmente?'))return;try{const r=await fetch('/api/r5/catalogo/validar-resultado',{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-RESULT-CSRF':productFlow.csrf},body:JSON.stringify({id:x.candidate_id,confirmed:true})});const d=await r.json();if(!r.ok)throw Error(d.error);status('Resultado aprovado e publicado na biblioteca.');await loadImportedCatalog();draw()}catch(e){status(e.message)}}));v.append(row)}if(!productFlow.awaiting_validation.length)v.append(node('small','Nenhum resultado produzido aguarda aprovação. Registros RMS são somente técnicos.'));}
 const list=mode==='review'?rs:groupScope?[]:rs.concat(t.current?[{id:'current',name:t.current,state:t.state,stage:t.stage,qa_fixture:data.qa_fixture}]:[]);
 if(mode==='mine'){if(!groupScope)for(const j of jobs)list.push({...j,id:'job:'+j.id,qa_fixture:data.qa_fixture,technical:true});list.unshift(...scopedRows(importRows()))}
 if(!list.some(r=>r.id===selected))selected=list.find(r=>r.mining?.state==='running')?.id||list[0]?.id||null;
 for(const [i,x] of list.entries()){const existing=kept.get(String(x.id));const article=existing||node('button',undefined,'r5-job-card');article.className='r5-job-card'+(selected===x.id?' on':'');article.dataset.jobId=String(x.id);article.type='button';article.onclick=()=>choose(x.id);const sig=JSON.stringify([x.name,x.cover,x.qa_fixture,x.imported,x.mining?.stage_label,x.mining?.completed_segments,x.mining?.total_segments,x.mining?.decoded_bytes_written,x.mining?.expected_decode_bytes,x.mining?.receipt_sha256,x.tech?.state,x.technical,x.state,x.duration,x.group_label,x.percent,x.stage]);if(article.dataset.signature!==sig){article.dataset.signature=sig;const c=cover(x),body=node('div');body.append(node('strong',x.name),node('span',x.imported?(x.mining?.stage_label||({'pending':'Pendente','running':'Em análise','complete':'Técnica concluída','quarantine':'Quarentena'}[x.tech?.state]||'Aguardando inclusão')+' · Original preservado'):x.imported?'Original importado • sem análise de pistas':x.technical?'Fila técnica · '+x.state:x.state==='ok'?'Concluído / a revisar':x.state));if(x.imported){const j=x.mining;const valid=j&&['awaiting_validation','archived'].includes(j.state)&&/^[a-f0-9]{64}$/.test(j.receipt_sha256||'')&&j.products?.length===6&&j.products.every(z=>/^[a-f0-9]{64}$/.test(z.sha256||''));const val=valid?100:j?.state==='running'||j?.state==='blocked'?Math.floor(inputUnits(j)*200)/10:0;const prog=node('div',undefined,'r33-source-progress');prog.append(meter(val),node('small',percent(val)+(valid?' · extração verificada':j?.state==='running'?' · etapas verificadas':j?.state==='blocked'?' · bloqueada':' · fila')));body.append(prog);body.append(node('small',formatDuration(x.duration)),node('small',safeImportCover(x.cover)?'Capa cadastrada':'Capa não cadastrada'));if(x.group_label)body.append(node('small','Grupo: '+x.group_label))}else if(x.technical)body.append(meter(x.percent),node('small',percent(x.percent)));else if(x.id==='current')body.append(node('small','Etapa: '+(x.stage||'—')+' · percentual individual não publicado'));else body.append(node('small',x.state==='ok'?'Resultado registrado':'Sem resultado concluído'));article.replaceChildren(c,body)}if(queue.children[i]!==article)queue.insertBefore(article,queue.children[i]||null);kept.delete(String(x.id))}for(const e of kept.values())e.remove();
 if(!list.length&&mode==='mine')queue.append(node('p','Fila ativa vazia. Originais finalizados estão no histórico, resultados aprovados na biblioteca.','r5-job-empty'));else if(!list.length)queue.append(node('p',mode==='review'?'Nenhum resultado disponível nesta raiz.':(ext.available?(ext.active?'Fila nativa independente vazia; mineração RMS ativa acima.':'Fila nativa independente vazia; status RMS acima.'):'Fila nativa vazia; nenhum motor nativo foi iniciado.'),'r5-job-empty'));
 if(mode==='mine'&&(data.technical_receipt?.available||data.historical_r6?.available)){const previous=$('.r5-historic-compact',historyBody);if(previous)previous.remove();const r=data.technical_receipt,h=data.historical_r6,summary=node('details',undefined,'r5-receipt-summary r5-historic-compact');summary.append(node('summary','Históricos separados: '+(r?.available?'R4 '+r.unique_processed:'')+' '+(h?.available?'· R5/R6 '+h.completed_non_bmo:'')));if(r?.available)summary.append(node('p','R4: '+r.unique_processed+' / '+r.verified_sha+' verificadas; '+r.duplicates_linked+' links duplicados reconciliados. Auditoria '+r.audit_sha256.slice(0,12)+'.'));if(h?.available)summary.append(node('p','R5/R6: '+h.completed_non_bmo+' / '+h.eligible_non_bmo+' · '+h.reused_from_frozen_plan+' reutilizadas, '+h.new_r5+' R5, '+h.new_r6+' R6.'));summary.append(node('small','Históricos somente leitura. Não somar aos itens RMS nem declarar treinamento.'));historyBody.append(summary)}
 if(mode==='mine'){const old=$('#r26-legacy-pending',historyBody);if(old)old.remove();if(Number(t.total)>Number(t.processed)){const lp=node('p',Math.max(0,Number(t.total)-Number(t.processados||t.processed||0))+' itens legados sem nomes publicados.','r5-note');lp.id='r26-legacy-pending';historyBody.append(lp)}}
 if(mode==='mine'&&productFlow?.archived_inputs?.length){let h=$('#r15-archive',root);if(!h){h=node('details',undefined,'r15-archive');h.id='r15-archive';h.open=archiveOpen;h.ontoggle=()=>archiveOpen=h.open;historyBody.append(h)}h.replaceChildren(node('summary','Histórico de originais arquivados ('+productFlow.archived_inputs.length+')'));for(const a of productFlow.archived_inputs){const r=node('div',undefined,'r15-output');r.append(node('span',a.nome),btn('Consultar original','outline',()=>window.__ORFEU.tocar(a.url,a.nome)));h.append(r)}}
 queue.scrollTop=priorScroll;requestAnimationFrame(()=>{if(detail.isConnected)detail.scrollTop=detailScroll});
 const x=list.find(z=>z.id===selected);const detailSig=JSON.stringify([mode,x||null,mining?.adapter_available,mining?.running,productFlow?.counts?.approved,mode==='review'?data.reviews?.[x?.id]:null]);if(detail.dataset.signature===detailSig)return;detail.dataset.signature=detailSig;detail.replaceChildren();if(!x){detail.append(node('h2',mode==='review'?'Selecione um resultado':ext.available?'Estado técnico RMS: '+labels[actual]:'Nenhuma música em análise'),node('p',ext.available?'Não há faixa nativa selecionada. O checkpoint RMS publica agregados técnicos, não pistas, identidade vocal ou percentuais individuais.':'A tela consulta os estados reais. Não preenche voz, instrumento, BPM ou progresso fictício.','r5-note'));if(mode==='review')$('#r5-review-save',root).disabled=true;return}
 const heading=node('div',undefined,'r5-job-head');heading.append(cover(x),node('h2',x.name));if(x.qa_fixture)heading.append(node('span','QA · sintético','r5-job-badge'));detail.append(heading);
 if(mode==='mine'&&x.imported){
  const job=x.mining;
  if(x.group_label||x.manual_group)detail.append(node('span','Grupo indicado pelo usuário: '+(x.group_label||x.manual_group),'r26-group'));if(/\.(mp4|m4v|mov|webm|mkv|avi|mpeg|mpg)$/i.test(x.url))detail.append(node('small','Vídeo original preservado • análise da trilha de áudio local.','r5-note'));detail.append(node('strong','Entrada preservada · '+(job?.stage_label||'resultado ainda não produzido pela fila técnica')));
  const stage=node('section',undefined,'r15-stage');stage.setAttribute('aria-label','Etapa da faixa selecionada');
  if(job){
   stage.append(node('strong',job.stage_label),node('span',job.state==='awaiting_validation'?'Extração técnica concluída; aguardando sua validação. Nenhum processamento em curso nesta fonte.':job.error||'Etapa confirmada pelo motor local.'));
   if(['running','waiting_resources','paused','blocked'].includes(job.state)){if(Number.isInteger(job.total_segments)&&job.total_segments>0){stage.append(meter(100*(job.completed_segments||0)/job.total_segments),node('small',(job.completed_segments||0)+' / '+job.total_segments+' unidades da etapa verificadas'))}else stage.append(meter(null),node('small',job.state==='running'?'Operação em execução; sem percentual inferido.':'Checkpoint preservado; sem percentual inferido.'))}
   if(['running','waiting_resources'].includes(job.state)&&mining?.worker_live&&['vad','separation'].includes(job.stage)){const pause=btn(job.pause_requested?'Pausa solicitada':'Pausar após segmento atual','outline',async()=>{try{await miningCommand({action:'pause_source',sha:job.source_sha256});status('Pausa solicitada. O segmento atual termina normalmente.')}catch(e){status(e.message)}});pause.disabled=job.pause_requested===true;stage.append(pause)}
   if(job.resume_available&&!mining?.worker_live){const resume=btn('Verificar e retomar checkpoint','mint',async()=>{if(!confirm('Retomar somente os segmentos faltantes, revalidando os recibos e o SHA original? Falhas ficam registradas.'))return;try{await miningCommand({action:'resume_scoped',sha:job.source_sha256,group_scope:groupKey(x)});status('Retomada solicitada; conferindo recibos e recursos.')}catch(e){status(e.message)}});stage.append(resume,node('small','A retomada não aprova resultados nem treina modelos; recibos prévios devem continuar válidos.'))}
   if(job.state==='awaiting_validation'){stage.append(node('strong',job.products.length+' estimativas de pistas reais, com recibo verificado; não são identidades confirmadas.'));for(const a of job.products){const row=node('div',undefined,'r15-output');row.append(node('span',a.title),btn('Ouvir estimativa','outline',()=>window.__ORFEU.tocar(a.url,a.title)),node('small','SHA '+a.sha256.slice(0,12)+' · '+a.duration_s.toFixed(2)+' s · RMS '+(20*Math.log10(a.rms)).toFixed(1)+' dBFS'+(20*Math.log10(a.rms)<-50?' · sinal muito baixo, não confirma instrumento':'')));stage.append(row)}stage.append(btn('Validar resultados e arquivar entrada','mint',async()=>{if(!confirm('Aprovar as estimativas locais verificadas e arquivar o original na fila histórica?'))return;try{await miningCommand({action:'approve',sha:x.tech.sha});status('Resultados aprovados; original preservado no histórico.')}catch(e){status(e.message)}}))}
  }else{const start=btn('Iniciar mineração','mint',async()=>{if(!confirm('Autoriza separar estimativas de pistas deste original local? O arquivo original será preservado. Sem clonagem, geração ou treino.'))return;try{await miningCommand({action:'start',url:x.url});status('Mineração explicitamente solicitada.')}catch(e){status(e.message)}});start.id='r15-start-mining';start.disabled=!mining?.adapter_available||mining?.running>0||mining?.worker_live;stage.append(start,node('small','Etapas: análise técnica, conversão, VAD, separação estimada, validação. Duração integral até 600 s; segmentos de até 4,5 s verificáveis, sem truncamento silencioso.'))}
  detail.append(stage);
  detail.append(node('p',formatDuration(x.duration),'r5-note'),node('strong','Original preservado • pronto para consulta técnica'));
  if(x.tech?.error)detail.append(node('p',x.tech.error,'r5-note'));if(x.tech?.metrics?.reused)detail.append(node('p','Recibo histórico reutilizado; nenhuma nova medição.','r5-note'));
  const chips=node('div',undefined,'r5-job-chips');for(const [k,label,unit] of [['rms_mean_dbfs_s16','RMS',' dBFS'],['sample_peak_dbfs_s16','Pico de amostra',' dBFS'],['lufs','Loudness',' LUFS'],['true_peak','Pico verdadeiro',' dBTP'],['lra','Faixa dinâmica',' LU'],['taxa_hz','Taxa',' Hz']])if(typeof x[k]==='number'&&Number.isFinite(x[k]))chips.append(node('span',label+': '+x[k]+unit));if(chips.children.length)detail.append(chips);
  detail.append(node('h3','Prévia das pistas'),node('p','Importação preserva o original. A separação local produz estimativas de pistas; identidade vocal exige validação independente.','r5-note'));
  const row=node('div',undefined,'r5-job-track');row.append(btn('▶ Ouvir original','mint',()=>play(x)),node('strong',x.name),node('span','Áudio original autorizado'));detail.append(row);
  if(false){const a=node('audio');a.preload='metadata';a.src=x.url;a.hidden=true;a.addEventListener('loadedmetadata',()=>{if(Number.isFinite(a.duration)&&a.duration>=0&&x.duration==null){x.duration=a.duration;const saved=importedByUrl.get(x.url);if(saved)saved.duration=a.duration;if(root&&data&&selected===x.id)draw()}},{once:true});detail.append(a)}
  detail.append(btn('Voltar à biblioteca','outline r5-job-review',()=>window.ORFEUFlow.go('biblioteca','biblioteca')));return;
 }
 if(mode==='mine'){
  detail.append(node('p',x.technical?'Fila técnica: '+x.state:'Estado: '+x.state));if(x.technical){detail.append(meter(x.percent),node('strong',percent(x.percent)),node('p',x.message||'Sem mensagem'))}else{detail.append(node('p',x.stage||'Percentual individual não publicado.', 'r5-note'));const chips=node('div',undefined,'r5-job-chips');chips.append(node('span',x.style?'Estilo: '+x.style:'Estilo: —'),node('span',x.bpm?'Ritmo: '+x.bpm+' BPM':'Ritmo: —'),node('span',x.duration?'Duração: '+x.duration+' s':'Duração: —'));detail.append(chips)}
  detail.append(node('h3','Prévia das pistas'),node('p','Pistas identificadas não disponíveis no contrato atual.','r5-note'));if(x.reference_audio){const row=node('div',undefined,'r5-job-track');row.append(btn('▶','mint',()=>play(x)),node('strong','Referência registrada'),node('span','Sem correspondência confirmada'));detail.append(row)}detail.append(btn('Revisar resultados','mint r5-job-review',()=>{window.ORFEUFlow.go('biblioteca','revisao')}));return
 }
 const review=data.reviews?.[x.id];const h=node('section',undefined,'r5-review-panel');h.append(node('h3','Possível correspondência vocal'));
 const compare=node('div',undefined,'r5-review-compare');const left=node('div',undefined,'r5-review-sample'),right=node('div',undefined,'r5-review-sample');const listen=btn('▶','mint',()=>play(x));listen.disabled=!x.reference_audio;left.append(listen,node('strong','Referência extraída'),node('span',x.reference_audio?'Arquivo registrado':'Sem áudio disponível'));right.append(node('strong','Voz da biblioteca'),node('span','Nenhuma correspondência comprovada'));compare.append(left,right);h.append(compare);const decisions=node('div',undefined,'r5-review-decisions');const link=btn('○ Vincular voz','outline',()=>{});link.disabled=true;link.title='Vinculação não homologada';const create=btn('○ Criar nova voz','outline',()=>{});create.disabled=true;create.title='Nenhuma autorização ou evidência de voz';const defer=btn('◉ Decidir depois','mint',()=>status('Decisão local: adiar, sem aprender'));decisions.append(link,create,defer);h.append(decisions);detail.append(h);
 const instruments=node('section',undefined,'r5-review-panel');instruments.append(node('h3','Instrumentos identificados'),node('p','Nenhum vínculo de instrumento publicado no contrato atual.','r5-note'));detail.append(instruments);
 const note=node('textarea');note.id='r5-review-note';note.placeholder='Anotação consultiva opcional';note.value=review?.note||'';note.maxLength=1000;detail.append(note);
 const save=$('#r5-review-save',root);save.disabled=false;save.onclick=async()=>{try{await api('/api/r5/revisao',{id:x.id,decision:'decidir_depois',note:note.value});status('Revisão consultiva salva; nenhum aprendizado ou vínculo aplicado.');await refresh()}catch(e){status('Falha: '+e.message)}};
}
async function refresh(){if(busy)return;busy=true;try{data=await api('/api/r5/mineracao');try{banks=await api('/api/r32/banks/status')}catch(_){banks=null}if(mode==='review'){try{nativeReview=await api('/api/r33/review')}catch(_){nativeReview=null}}await loadImportedCatalog();try{mining=await api('/api/r5/mining/status')}catch(_){mining=null}if(mode==='mine'){try{incremental=await api('/api/r5/incremental/status')}catch(_){incremental=null}try{data.rms_control=await api('/api/rms-controle/status')}catch(_){data.rms_control=null}}if(mode==='mine'&&requestedNewBatch&&mining&&productFlow){const rows=importRows(),eligible=requestedNewBatch.filter(t=>/^[a-f0-9]{64}$/.test(t.sha)&&rows.some(x=>x.url===t.url&&sourceKey(x)===t.sha&&groupKey(x)===t.scope));if(eligible.length&&eligible.length===requestedNewBatch.length&&eligible.every(t=>t.scope===eligible[0].scope)){groupScope=eligible[0].scope;batchScope=groupScope;batchQueue=[...new Map(eligible.map(t=>[t.sha,{url:t.url,sha:t.sha}])).values()];batchScheduled=true;requestedNewBatch=null;}}draw();if(mode==='mine')await advanceBatch(importRows())}catch(e){mining=null;productFlow=null;if(data)draw();status('Sem consulta: '+e.message)}finally{busy=false}}
function stop(){if(timer){clearInterval(timer);timer=null}batchScheduled=false;batchQueue=[];batchScope=''}
function init(which){stop();mode=which;legacyReview=false;reviewSelected=null;root=$('#scr-'+(mode==='mine'?'mineracaoR5':'revisaoR5')+' .r5-mining');selected=null;if(mode==='review')window.ORFEUSeparation?.mount($('.r5-mining-grid',root),{selectSource:()=>window.pywebview.api.select_hybrid_source()});
 $('#r5-back',root).onclick=()=>window.ORFEUFlow.go('biblioteca',mode==='mine'?'biblioteca':'mineracao');const add=$('#r5-add-jobs',root);if(add)add.onclick=()=>window.ORFEUFlow.go('biblioteca','importar');$('#r5-refresh-jobs',root).onclick=()=>{refresh();if(mode==='mine')loadImportedCatalog()};refresh();if(mode==='mine')loadImportedCatalog();if(mode==='mine')timer=setInterval(()=>{if(!root?.closest('.screen')?.classList.contains('active'))stop();else refresh()},1000)}
function render(which){const review=which==='review';return ['<div class="r5-mining '+(review?'r26-review':'r26-mine')+'"><div class="r5-mining-sticky"><button class="r5-back" id="r5-back">← '+(review?'Voltar à mineração':'Voltar à biblioteca')+'</button><header class="r5-mining-head"><h1>'+(review?'Revisar resultados':'Mineração de músicas')+'</h1><div class="r5-mining-progress"><span id="r5-mining-meta"></span><strong id="r5-general-number"></strong><progress id="r5-general-progress" max="100" value="0"></progress></div>',review?'<button class="mint" id="r5-review-save" disabled>Salvar revisão</button>':'<div class="r26-batch-actions"><button class="mint" id="r26-batch-run" disabled>Iniciar lote pendente</button><button class="outline" id="r5-batch-focus" disabled>Consultar fila</button></div>','</header><div id="r32-bank-phase" class="r5-note" role="status"></div></div><div class="r5-mining-grid"><section class="r5-mining-side"><h2>'+(review?'Músicas analisadas':'Fila de músicas')+'</h2><div id="r5-jobs"></div><span class="r5-spacer"></span>',review?'':'<label class="r28-group-label">Grupo de mineração<select id="r28-mining-group" aria-label="Grupo de mineração"><option value="">Todas as entradas • consulta, sem lote</option></select></label><p class="r5-note">Selecione uma entrada para iniciar mineração ou consultar o histórico.</p><button class="mint" id="r5-add-jobs">＋ Adicionar músicas</button>','<button class="outline" id="r5-refresh-jobs">Atualizar estado</button></section><section class="r5-mining-detail" id="r5-job-detail"></section></div><div id="r5-mining-note" role="status"></div></div>'].join('')}
window.ORFEUMineracaoR5={mine:{icon:'▤',nome:'Mineração',render:()=>render('mine'),init:()=>init('mine')},review:{icon:'✓',nome:'Revisão',render:()=>render('review'),init:()=>init('review')},stop,rememberImports};
})();
