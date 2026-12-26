/* Opt-in additive panel. No media element, no playback, no automatic ingestion. */
window.ORFEUReviewLocal=(()=>{
'use strict';
const E=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
const BASE='/api/biblioteca/revisao-local';
async function api(url,body){const r=await fetch(url,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let d;try{d=await r.json()}catch(_){throw Error('Recurso desativado ou indisponivel.')}if(!r.ok){const e=Error(d.erro||'HTTP '+r.status);e.status=r.status;throw e}return d;}
function button(label,fn){const b=E('button',label);b.type='button';b.onclick=fn;return b}
function mount(host){if(!(host instanceof HTMLElement))throw Error('Host invalido');host.replaceChildren();host.classList.add('review-local');
 const title=E('h2','Revisao e posicionamento');const scope=E('p','Etiquetas consultivas de metadados autorizados. Nao move arquivos, nao inicia mineracao e nao certifica qualidade musical.');const status=E('p');status.setAttribute('role','status');
 const bar=E('div');bar.className='review-local-bar';const filter=E('select');filter.setAttribute('aria-label','Filtrar estado');
 for(const [v,t] of [['','Todos'],['pending','Pendentes'],['confirmed','Confirmados'],['corrected','Corrigidos']]){const o=E('option',t);o.value=v;filter.append(o)}
 let offset=0,active=null,version=0,detailVersion=0,busy=false;const list=E('div'),main=E('section');list.className='review-local-list';main.className='review-local-detail';const split=E('div');split.className='review-local-split';split.append(list,main);const prev=button('Anterior',()=>{offset=Math.max(0,offset-50);load()});const next=button('Proxima',()=>{offset+=50;load()});const refresh=button('Atualizar',()=>load());bar.append(filter,prev,next,refresh);
 filter.onchange=()=>{offset=0;load()};host.append(title,scope,bar,status,split);
 function announce(t){status.textContent=t}
 async function load(){const ticket=++version;announce('Consultando metadados ja autorizados...');try{const d=await api(BASE+'?limit=50&offset='+offset+(filter.value?'&state='+encodeURIComponent(filter.value):''));if(ticket!==version)return;list.replaceChildren();prev.disabled=offset===0;next.disabled=d.items.length<50;
 for(const item of d.items){const b=button((item.aliases[0]?.origin||'Origem')+' / '+(item.aliases[0]?.source_id||'ID')+' — '+item.state+' · '+item.aliases.length+' origem(ns)',()=>detail(item.asset_key));b.className='review-local-item';list.append(b)}
 announce(d.items.length+' itens exibidos; apenas registros reais.');if(!d.items.length)list.append(E('p','Nenhum registro no filtro atual.'));
 }catch(e){if(ticket!==version)return;list.replaceChildren();main.replaceChildren();announce(e.message);}}
 async function detail(key){const ticket=++detailVersion;active=key;main.replaceChildren();try{const d=await api(BASE+'/'+encodeURIComponent(key));if(active!==key||ticket!==detailVersion)return;const x=d.item;
 main.append(E('h3','Identidade e evidencias'),E('p',x.sha256?'SHA-256: '+x.sha256:'Hash nao disponivel; revisar identidade'),E('p','Revisao '+x.revision+' · '+x.state));
 for(const a of x.aliases){const box=E('article');box.className='review-local-evidence';box.append(E('strong',a.origin+' / '+a.source_id),E('p','Recibo '+a.receipt.producer+' / '+a.receipt.id+' · '+a.status),E('code',a.receipt.sha256),E('pre',JSON.stringify(a.metrics,null,2)));main.append(box)}
 main.append(E('h3','Sugestoes de etiquetas'),E('p',x.suggested_destinations.join(' · ')||'Nenhum destino suggerido'));
 const opts=E('fieldset');const legend=E('legend','Etiquetas para correcao');opts.append(legend);const checks=[];for(const tag of x.suggested_tags){const l=E('label'),c=E('input');c.type='checkbox';c.checked=x.state==='pending'||x.confirmed_tags.includes(tag);l.append(c,E('span',tag));opts.append(l);checks.push([tag,c])}
 const custom=E('input');custom.type='text';custom.placeholder='Etiqueta humana adicional (opcional, 80 caracteres)';custom.maxLength=80;custom.setAttribute('aria-label','Etiqueta humana adicional');const note=E('textarea');note.placeholder='Motivo da correcao';note.maxLength=500;note.setAttribute('aria-label','Motivo da correcao');
 const manual=x.confirmed_tags.filter(t=>t.startsWith('usuario:'));if(manual.length){opts.append(E('p','Etiquetas humanas mantidas: '+manual.join('; ')));const drop=E('input');drop.type='checkbox';const lb=E('label');lb.append(drop,E('span','Remover todas as etiquetas humanas anteriores'));opts.append(lb);custom.dataset.dropId='drop';custom._drop=drop}
 const confirm=button('Confirmar sugestoes',()=>send('confirm'));const correct=button('Salvar correcao',()=>{const labels=checks.filter(([,c])=>c.checked).map(([t])=>t);if(!custom._drop?.checked)labels.push(...manual);if(custom.value.trim())labels.push('usuario:'+custom.value.trim());send('correct',[...new Set(labels)],note.value.trim())});const undo=button('Desfazer ultima revisao',()=>send('undo'));undo.disabled=!x.last_review;
 async function send(decision,labels,noteValue){if(busy)return;busy=true;for(const b of [confirm,correct,undo])b.disabled=true;try{const body={revision:x.revision,decision};if(labels!==undefined)body.labels=labels;if(noteValue!==undefined)body.note=noteValue;await api(BASE+'/'+encodeURIComponent(key),body);announce('Revisao registrada; sugestoes e historico preservados.');await load();await detail(key)}catch(e){announce(e.status===409?'Revisao desatualizada. Atualize antes de continuar.':e.message);confirm.disabled=false;correct.disabled=false;undo.disabled=!x.last_review}finally{busy=false}}
 main.append(opts,custom,note,confirm,correct,undo,E('h3','Decisao atual'),E('p',x.confirmed_tags.join(' · ')||'Nenhuma etiqueta confirmada'),E('p',x.confirmed_destinations.join(' · ')||'Nenhum destino confirmado'),E('h3','Historico local'));
 for(const h of d.history){main.append(E('p','r'+h.revision+' · '+h.kind+' · '+h.created));}
 }catch(e){if(ticket!==detailVersion)return;announce(e.message)}}
 load();return {refresh:load};
}
return {mount};
})();
