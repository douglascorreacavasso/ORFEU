(()=>{'use strict';
let dialog=null,state=null,job=null,timer=null,busy=false,epoch=0,group='',picked=new Set(),preview=null,onPublished=null;let triTimer=null,triBusy=false;
const n=(tag,text,cls)=>{const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x},q=s=>dialog?.querySelector(s);
const btn=(t,fn,cls='outline')=>{const b=n('button',t,cls);b.type='button';b.onclick=fn;return b};
const inp=(type,id,placeholder)=>{const x=n('input');x.type=type;x.id=id;if(placeholder)x.placeholder=placeholder;return x};
function label(text,control){const l=n('label',text);l.append(control);return l}
function msg(t){const x=q('#r27-speech-status');if(x)x.textContent=t}
async function api(path,body){const res=await fetch('/api/r27/voice/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-ORFEU-VOICE-CSRF':state.csrf},body:JSON.stringify(body)});const j=await res.json();if(!res.ok)throw Error(j.error||'Falha '+res.status);return j}
function audio(url){const a=n('audio');a.controls=true;a.preload='none';a.src=url;a.setAttribute('aria-label','Ouvir recorte ou resultado local');return a}
function close(){if(busy)return;epoch++;clearTimeout(timer);clearInterval(triTimer);triTimer=null;if(dialog){dialog.close();dialog.remove();dialog=null}}
function groupValue(){return q('#r27-target-group')?.value.trim()||''}
function sources(){const select=q('#r27-source-file'),g=groupValue(),old=select.value;select.replaceChildren(new Option('Selecione o original',''));for(const x of state.sources.filter(s=>!s.group||s.group===g)){const t=x.name+(x.group?' • grupo '+x.group:' • sem grupo'),o=new Option(t,x.url);select.append(o)}if([...select.options].some(x=>x.value===old))select.value=old;group=g;preview=null;q('#r27-preview').replaceChildren();drawRefs();drawResults()}
function drawRefs(){const box=q('#r27-ref-list');if(!box)return;box.replaceChildren();const refs=state.references.filter(x=>x.group===groupValue());if(!refs.length)box.append(n('p','Nenhum recorte registrado neste grupo. Prepare, ouça e aprove fala limpa.','r5-note'));for(const r of refs){const row=n('article',undefined,'r27-ref');const check=inp('checkbox','');check.checked=picked.has(r.id);check.disabled=!r.approved;check.onchange=()=>{if(check.checked){if(picked.size>=3){check.checked=false;msg('Máximo 3 recortes.');return}picked.add(r.id)}else picked.delete(r.id)};row.append(label(r.source_name+' • '+r.start.toFixed(2)+'–'+r.end.toFixed(2)+' s',check),n('small',r.approved?'Aprovado como fala limpa pelo usuário; identidade não certificada':'Aguardando escuta e aprovação'),btn('Revisar recorte',()=>showPreview(r)));box.append(row)}}
function showPreview(r){preview=r;const box=q('#r27-preview');box.replaceChildren(n('h3','Recorte separado do original'),n('p',r.source_name+' • '+r.start.toFixed(2)+'–'+r.end.toFixed(2)+' s • SHA '+r.clip_sha256.slice(0,12)),audio('/api/r27/voice/reference/'+r.id+'/audio'),n('small','A extração não identifica o locutor nem exclui automaticamente música.'),);if(r.approved){box.append(n('strong','Fala exclusiva confirmada pelo usuário; amostra autorizada.'));return}const clean=inp('checkbox','r27-confirm-clean'),authorized=inp('checkbox','r27-confirm-authorized');box.append(label('Ouvi o trecho: somente a voz-alvo falando, sem outra voz, música ou canto.',clean),label('Tenho autorização para usar esta referência condicionando fala original.',authorized),btn('Aprovar recorte',async()=>{if(!clean.checked||!authorized.checked){msg('Confirme as duas condições depois de ouvir.');return}try{busy=true;const result=await api('approve',{id:r.id,confirmed_clean_exclusive:true,authorized:true});await reload();picked.add(result.id);showPreview(result);drawRefs();msg('Recorte aprovado e preservado; nenhuma fala gerada.')}catch(e){msg(e.message)}finally{busy=false}},'mint'))}
function drawResults(){const box=q('#r27-results');if(!box)return;box.replaceChildren();for(const r of state.results.filter(x=>x.group===groupValue()).reverse()){const c=n('article',undefined,'r27-ref');c.append(n('strong',r.approved_output?'Resultado aprovado na biblioteca':'Resultado XTTS • aguardando avaliação'),n('p',r.text),n('small',r.receipt.device+' • '+r.receipt.duration_s.toFixed(2)+' s • '+(r.receipt.phrase_count||1)+' frase(s) • SHA '+r.receipt.output_sha256.slice(0,12)+' • similaridade interna '+Number(r.receipt.internal_embedding_cosine).toFixed(3)+' (não autentica identidade)'),audio(r.preview_url));if(!r.approved_output){const ok=inp('checkbox','');c.append(label('Ouvi a saída e aprovo a fala estimada para a biblioteca.',ok),btn('Aprovar na biblioteca',async()=>{if(!ok.checked){msg('Ouça e confirme o resultado.');return}try{await api('publish',{id:r.id,confirmed:true});await reload();if(onPublished)await onPublished();msg('Resultado local aprovado; biblioteca atualizada.')}catch(e){msg(e.message)}},'mint'))}box.append(c)}if(!box.children.length)box.append(n('p','Nenhuma fala produzida neste grupo.','r5-note'))}
async function reload(){state=await api('status');if(!dialog)return;q('#r27-available').textContent=state.configured?'XTTS local configurado: pesos e worker verificados a cada síntese.':'XTTS indisponível: '+state.reason;q('#r27-render').disabled=!state.configured||!!job;drawRefs();drawResults()}
async function poll(token){if(!dialog||token!==epoch||!job)return;try{const r=await api('job/'+job);msg(r.estado+' • '+(r.mensagem||'')+(r.estado==='ok'?' • recibo verificado':''));const meter=q('#r28-voice-progress');if(meter){meter.hidden=false;meter.value=Number(r.progresso)||0;}if(['ok','erro','cancelado'].includes(r.estado)){job=null;await reload();return}}catch(e){msg('Consulta interrompida: '+e.message);return}timer=setTimeout(()=>poll(token),1000)}
function triText(v,d=2){return typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('pt-BR',{maximumFractionDigits:d,minimumFractionDigits:d}):'—'}
function triMetric(label,val){const a=n('div',undefined,'r30-metric');a.append(n('small',label),n('strong',val));return a}
function triDownload(d){
 if(d.state==='existing_engine')return 'Motor existente; não é novo download.';
 if(d.state==='receipt_complete')return (d.verified_files+' / '+d.planned_files+' arquivos com recibo de download ('+triText(d.verified_bytes/1e9,2)+' GB).'+(d.vae_state==='receipt_complete'?' VAE com recibo.':''));
 if(d.state==='awaiting_receipt')return ((d.planned_files||0)+' arquivos planejados · '+triText(d.planned_bytes/1e9,2)+' GB. Aguardando recibo; percentual atual não confirmado.'+(d.vae_state==='receipt_complete'?' VAE verificado por recibo.':''));
 return 'Download sem comprovante verificável.';
}
function triInference(x){
 if(x.state==='existing_engine')return 'Execução XTTS independente; ver controles abaixo.';
 if(x.state==='generated_receipt')return 'Inferência local registrada · '+triText(x.duration_s)+' s de fala · '+triText(x.latency_s,1)+' s de execução.';
 if(x.state==='blocked_reported')return 'Bloqueio reportado no último checkpoint'+(x.error_type?' ('+x.error_type+')':'')+'.';
 if(x.state==='checkpoint_only')return 'Último checkpoint: '+x.checkpoint+'. Trabalhador atual não confirmado.';
 if(x.state==='invalid_receipt')return 'Recibo de execução não verificável.';
 return 'Nenhuma inferência comprovada nesta rodada.';
}
function triRender(s){
 const box=q('#r30-tri-body');if(!box)return;box.replaceChildren();
 if(!s||s.schema!=='orfeu-tri-voice-status/1'||!Array.isArray(s.engines)||s.engines.length!==3||new Set(s.engines.map(x=>x.engine)).size!==3||!['XTTS','Qwen3-TTS','VoxCPM2'].every(x=>s.engines.some(m=>m.engine===x))||s.approved!==0||s.identity_certified!==false||s.weights_updated!==false){
  box.append(n('p','COMPARAÇÃO INDISPONÍVEL — nenhum estado anterior será mantido como atual.','r30-warning'));return;
 }
 const headline=n('div',undefined,'r30-summary');headline.append(n('strong',(s.round?'Rodada R'+s.round:'Sem rodada verificada')+' · '+s.compared+' / 3 motores comparados'),n('strong','0 aprovados', 'r30-warning'),n('span',s.case_count?'1 caso reservado · mesma tarefa falada, referência autorizada; alvo independente não usado no condicionamento.':'Nenhum caso verificado.'));box.append(headline);
 const cards=n('div',undefined,'r30-cards');
 for(const x of s.engines){
  const card=n('article',undefined,'r30-engine');card.setAttribute('data-engine',x.engine);card.append(n('h3',x.engine));
  card.append(n('small','1. Download / importação'),n('p',triDownload(x.download)),n('small','2. Execução'),n('p',triInference(x.inference)));
  const c=x.comparison;card.append(n('small','3. Comparação independente MOTRIZ'));
  if(c){
   card.append(n('strong',c.state==='rejected_or_insufficient'?'REPROVADO / INSUFICIENTE':'AGUARDA ESCUTA HUMANA','r30-warning'));
   const m=c.metrics;const metrics=n('div',undefined,'r30-metrics');
   metrics.append(triMetric('Duração / alvo',triText(m.duration_candidate_s)+' / '+triText(m.duration_ref_s)+' s'),triMetric('Razão de duração',triText(m.duration_ratio)+'×'),triMetric('Erro palavras (WER)',(m.wer===null?'—':triText(100*m.wer,1)+'%')),triMetric('Diferença F0',triText(m.f0_delta_st)+' semitons'),triMetric('Proxy timbre (0–1)',triText(m.timbre_proxy,3)),triMetric('Correlação alinhada',triText(m.alignment_corr,3)));
   card.append(metrics,n('small','Diagnóstico: '+(c.errors.length?c.errors.join(' · '):'sem falha automática; escuta obrigatória')),n('small','Recibo '+c.receipt+' · ASR independente'),n('small','Não certifica identidade nem fidelidade.'));
  }else card.append(n('strong','SEM COMPARAÇÃO COMPROVADA','r30-muted'));
  cards.append(card);
 }
 box.append(cards);
 const memory=s.memory;
 const mem=n('section',undefined,'r30-memory');mem.append(n('h3','Memória de hipóteses — não é treino'));
 if(memory&&memory.state==='receipts_verified'){
  mem.append(n('p',memory.experiences+' experiências · '+memory.cases_distinct+' caso(s) distinto(s) · '+memory.hypotheses+' hipóteses · '+memory.human_labels+' rótulos humanos · recibos R'+memory.round+'.'),n('strong','Treino bloqueado · pesos intactos · nenhuma promoção.','r30-warning'));
  const detail=n('details');detail.append(n('summary','Ver hipóteses a investigar em casos novos'));
  const ul=n('ul');for(const h of memory.hypothesis_examples||[])ul.append(n('li',h));detail.append(ul);mem.append(detail);
 }else mem.append(n('p','Memória sem recibo verificável. Não inferir aprendizado.'));
 box.append(mem);
 for(const w of s.warnings||[])box.append(n('p',w,'r30-warning'));
}
async function triReload(token){
 if(!dialog||token!==epoch||triBusy)return;triBusy=true;
 try{
  const r=await fetch('/api/r30/voice/tri/status',{cache:'no-store'});if(!r.ok)throw Error('indisponível');
  const s=await r.json();if(dialog&&token===epoch)triRender(s);
 }catch(_){if(dialog&&token===epoch)triRender(null)}
 finally{triBusy=false}
}
function triPanel(token){
 const area=n('section',undefined,'r30-tri-panel');area.id='r30-tri-panel';
 const top=n('div',undefined,'r30-top');top.append(n('h3','Comparação híbrida — 3 motores, mesma tarefa'),btn('Atualizar recibos',()=>triReload(token)));
 const body=n('div',undefined,'r30-tri-body');body.id='r30-tri-body';body.setAttribute('aria-live','polite');body.append(n('p','Consultando recibos locais…'));
 const run=btn('Executar os 3 em sequência',()=>{},'outline');run.disabled=true;run.id='r30-run-tri';
 const foot=n('div',undefined,'r30-contract');foot.append(run,n('small','Comando da fila integrada aguardando homologação. A síntese XTTS existente permanece disponível abaixo; Qwen e Vox não são acionados deste painel.'));
 area.append(top,body,foot);return area;
}


async function open(refreshLibrary){close();picked.clear();job=null;onPublished=typeof refreshLibrary==='function'?refreshLibrary:null;const token=++epoch;dialog=n('dialog',undefined,'r27-voice-dialog r5-import');dialog.id='r27-voice-dialog';const head=n('header');head.append(n('h2','Estúdio de voz por referência'),btn('Fechar',close),btn('Ferramentas legadas',()=>{close();window.irPara('voz')}));const info=n('p','A referência deve ser uma fala limpa, autorizada e sem música. O XTTS gera texto original falado, não treina um modelo nem comprova identidade.');const cap=n('p','Consultando motor local');cap.id='r27-available';const status=n('output','Consultando referências…');status.id='r27-speech-status';status.setAttribute('aria-live','polite');
 const panel=triPanel(token);const grid=n('div',undefined,'r27-voice-grid'),left=n('section'),right=n('section');
 const grp=inp('text','r27-target-group','Nome manual do grupo de referência');grp.maxLength=80;const suggestions=n('datalist');suggestions.id='r27-groups';grp.setAttribute('list',suggestions.id);grp.onchange=()=>{picked.clear();sources()};
 const source=n('select');source.id='r27-source-file';const start=inp('number','r27-start'),end=inp('number','r27-end');for(const x of [start,end]){x.min=0;x.step=.1}start.value=0;end.value=6;
 const previewBox=n('div');previewBox.id='r27-preview';const refs=n('div');refs.id='r27-ref-list';
 left.append(n('h3','1. Grupo e recortes'),label('Grupo ou nome informado',grp),suggestions,label('Original importado',source),label('Início (s)',start),label('Fim (s)',end),btn('Preparar recorte de 3–18 s',async()=>{if(!groupValue()||!source.value){msg('Informe grupo e selecione um original.');return}try{busy=true;msg('Extraindo localmente a trilha selecionada…');const r=await api('prepare',{url:source.value,group:groupValue(),start:Number(start.value),end:Number(end.value)});await reload();showPreview(r);msg('Escute e confirme somente fala limpa.')}catch(e){msg(e.message)}finally{busy=false}},'mint'),previewBox,n('h3','2. Recortes aprovados (1–3)'),refs);
 const text=n('textarea');text.id='r27-spoken-text';text.maxLength=9500;text.placeholder='Uma frase original por linha (até 60), em português';const device=n('select');device.id='r27-device';device.append(new Option('Automático — GPU se houver memória','auto'),new Option('CPU — teste local','cpu'));const conf=inp('checkbox','r27-confirm-dialogue');const submit=btn('Gerar fala de teste XTTS',async()=>{if(job||busy)return;if(!conf.checked||!picked.size||!text.value.trim()){msg('Selecione recortes aprovados e confirme o diálogo original.');return}try{busy=true;submit.disabled=true;const r=await api('synthesize',{group:groupValue(),ids:[...picked],sentences:text.value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean),confirmed_original_dialogue:true,device:device.value});job=r.job_id;msg('Fila local recebeu a geração explícita.');poll(token)}catch(e){msg(e.message);submit.disabled=false}finally{busy=false}},'mint');submit.id='r27-render';submit.disabled=true;
 const results=n('div');results.id='r27-results';const prog=n('progress');prog.id='r28-voice-progress';prog.max=100;prog.value=0;prog.hidden=true;prog.setAttribute('aria-label','Frases verificadas');right.append(n('h3','3. Nova fala original'),label('Texto falado: 1–60 frases, uma por linha (até 180 caracteres cada)',text),label('Dispositivo',device),label('Confirmo diálogo original falado, sem letra musical, música ou canto.',conf),submit,prog,n('small','Montagem em ordem com pausas de 250 ms; máximo 360 s. Nenhum resultado parcial é anunciado como completo.'),n('h3','4. Ouvir e validar'),results);
 grid.append(left,right);dialog.append(head,info,cap,status,panel,grid);document.body.append(dialog);dialog.showModal();triReload(token);triTimer=setInterval(()=>triReload(token),5000);dialog.addEventListener('cancel',e=>{if(busy)e.preventDefault()});try{await reload();for(const g of [...new Set(state.sources.map(x=>x.group).filter(Boolean))])suggestions.append(new Option(g,g));if(suggestions.options.length===1){grp.value=suggestions.options[0].value;sources()}else sources();if(state.active_job){job=state.active_job;submit.disabled=true;poll(token)}}catch(e){msg(e.message)}}
window.ORFEUVoiceR27={open};
})();

