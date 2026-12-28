/* Central de Projetos; todos os nomes/referências do usuário são renderizados como texto. */
window.ORFEUProjetos=(()=>{
'use strict';
let root,select,active=null,busy=false;
const q=id=>root.querySelector('#pj-'+id);
function node(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e}
function note(s){q('status').textContent=s}
async function api(path,data){
 const r=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const d=await r.json();if(!r.ok)throw Error(d.erro||('HTTP '+r.status));return d;
}
async function task(fn){
 if(busy)return;busy=true;q('fields').disabled=true;note('Processando…');
 try{await fn()}catch(e){note('Falha: '+e.message)}
 finally{busy=false;q('fields').disabled=false;buttons()}
}
function buttons(){
 for(const id of ['rename','delete','add','arrange'])q(id).disabled=active===null;
 q('arrange').disabled=active===null||!q('items').querySelector('input[type=checkbox]');
}
function audioLocal(u){return typeof u==='string'&&u.startsWith('/gerados/')&&/\.(wav|flac|mp3|ogg|opus|aiff?|m4a|aac)$/i.test(u)}
function renderRecent(list){
 const area=document.querySelector('#ini-recentes');if(!area)return;
 area.replaceChildren();
 if(!list.length)area.append(node('div','Sem projetos ainda','lbl'));
 for(const p of list.slice(0,4)){
  const row=node('div',null,'ins');row.append(node('span',null,'dot'),node('span',p.nome,'nm'),node('span',p.criado,'lbl'));area.append(row);
 }
}
async function refresh(preferred){
 const [result,meta]=await Promise.all([api('/api/projetos'),api('/api/projetos/estado')]);
 const list=result.projetos||[];
 select.replaceChildren(new Option('Selecione um projeto',''),...list.map(p=>new Option(p.nome+' · '+p.n+' itens',String(p.id))));
 active=list.some(p=>p.id===preferred)?preferred:(list[0]?.id??null);
 select.value=active===null?'':String(active);
 q('db').textContent=meta.motor+' · '+meta.projetos+' projetos · integridade '+meta.integridade;
 renderRecent(list);await detail();
}
async function detail(){
 const area=q('items');area.replaceChildren();q('name').value='';
 if(active===null){area.append(node('div','Crie ou selecione um projeto.','lbl'));buttons();return}
 const d=await api('/api/projeto?id='+encodeURIComponent(active));q('name').value=d.nome;
 for(const item of d.itens||[]){
  const row=node('div',null,'row');row.style.flexWrap='wrap';
  if(audioLocal(item.url)){
   const cb=node('input');cb.type='checkbox';cb.checked=true;cb.dataset.url=item.url;cb.dataset.nome=item.nome||item.url;row.append(cb);
  }
  const label=node('span',item.nome||item.url,'lbl');label.title=item.url;label.style.flex='1';row.append(label);
  if(audioLocal(item.url)){const play=node('button','▶','btn sm');play.type='button';play.onclick=()=>window.__ORFEU.tocar(item.url,item.nome);row.append(play)}
  const remove=node('button','Retirar referência','btn sm');remove.type='button';remove.onclick=()=>task(async()=>{
   const r=await api('/api/projeto_remove',{id:active,url:item.url});if(!r.ok)throw Error('Projeto não encontrado');
   await refresh(active);note('Referência retirada. O áudio não foi apagado.');
  });row.append(remove);area.append(row);
 }
 if(!d.itens?.length)area.append(node('div','Nenhum áudio associado.','lbl'));buttons();
}
async function sources(){
 const d=await api('/api/biblioteca');q('source').replaceChildren(new Option('Selecione um áudio da biblioteca',''),...(d.sons||[]).filter(x=>audioLocal(x.url)).map(x=>new Option(x.nome||x.url,x.url)));
}
function mount(target){
 if(!target||target===root)return;root=target;
 root.innerHTML=`<fieldset id="pj-fields" class="stack" style="min-width:0;border:0;padding:0">
 <span class="lbl" id="pj-db">Verificando banco…</span>
 <div class="row" style="flex-wrap:wrap"><select class="field" id="pj-select" aria-label="Projetos" style="flex:1;min-width:140px"></select>
 <button class="btn sm" id="pj-refresh" type="button">Atualizar</button><a class="btn sm" href="/api/projetos/exportar" download>Exportar JSON</a></div>
 <div class="row" style="flex-wrap:wrap"><input class="field" id="pj-name" placeholder="Nome do projeto" maxlength="200" style="flex:1;min-width:140px">
 <button class="btn pri sm" id="pj-create" type="button">Criar projeto</button><button class="btn sm" id="pj-rename" type="button">Renomear</button><button class="btn sm" id="pj-delete" type="button">Excluir projeto</button></div>
 <div class="row" style="flex-wrap:wrap"><select class="field" id="pj-source" aria-label="Áudio da biblioteca" style="flex:1;min-width:140px"></select>
 <button class="btn sm" id="pj-add" type="button">Adicionar</button><button class="btn sm" id="pj-sources" type="button">Atualizar biblioteca</button></div>
 <div id="pj-items" class="stack"></div>
 <button class="btn sm" id="pj-arrange" type="button">Enviar áudios marcados ao Arranjador</button>
 </fieldset><div id="pj-status" class="lbl" role="status"></div>`;
 select=q('select');
 select.onchange=()=>task(async()=>{active=select.value?Number(select.value):null;await detail();note('Projeto selecionado.')});
 q('refresh').onclick=()=>task(async()=>{await refresh(active);note('Projetos atualizados.')});
 q('sources').onclick=()=>task(async()=>{await sources();note('Biblioteca atualizada.')});
 q('create').onclick=()=>task(async()=>{const p=await api('/api/projeto_criar',{nome:q('name').value.trim()||'Novo projeto'});await refresh(p.id);note('Projeto criado em SQLite.')});
 q('rename').onclick=()=>task(async()=>{await api('/api/projeto_renomear',{id:active,nome:q('name').value});await refresh(active);note('Projeto renomeado.')});
 q('delete').onclick=async()=>{const target=active;if(target!==null&&await window.ORFEUDialog.confirm('Excluir este projeto? Os áudios da biblioteca serão preservados.' )&&active===target)task(async()=>{const r=await api('/api/projeto_apagar',{id:target});if(!r.ok)throw Error('Projeto não encontrado');await refresh(null);note('Projeto excluído. Áudios preservados.')})};
 q('add').onclick=()=>task(async()=>{const url=q('source').value;if(!url)throw Error('Escolha um áudio da biblioteca');const r=await api('/api/projeto_add',{id:active,url});if(!r.ok)throw Error('Projeto não encontrado');await refresh(active);note('Referência adicionada.')});
 q('arrange').onclick=async()=>{const stems=[...q('items').querySelectorAll('input:checked')].map(x=>({url:x.dataset.url,nome:x.dataset.nome}));if(!stems.length){note('Marque ao menos um áudio.');return}
  window.irPara('mixer');
  // The Arranger first fetches its project/source lists; wait before importing.
  for(let i=0;i<100;i++){
   const fields=document.querySelector('#ar-fields');
   if(fields&&!fields.disabled){await window.ORFEUArranjo.importStems(stems);return}
   await new Promise(r=>setTimeout(r,50));
  }
  window.__ORFEU.toast('Arranjador ocupado. Tente novamente.','err');
 };
 task(async()=>{await refresh(null);await sources();note('Central de Projetos pronta.')});
}
return {mount};
})();
