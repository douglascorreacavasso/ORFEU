(()=>{'use strict';
let context=null,step=null,bar=null,dialog=null;
const $=(s,e=document)=>e.querySelector(s);
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const music=[['compor','Compor'],['versoes','Editar versão'],['estudio','Estúdio'],['master','Masterização'],['exportar','Exportação']];
const library=[['biblioteca','Minha biblioteca'],['importar','Inserir músicas'],['mineracao','Mineração'],['revisao','Revisão']];
const tools=[['volume','Volume em lote'],['vinil','Vinil / acabamento'],['laboratorio','Laboratório'],['karaoke','Karaokê e vídeo'],['motores','Motores'],['orquestrador','Orquestrador']];
function close(){if(dialog){dialog.close();dialog.remove();dialog=null}}
function notice(t){if(bar){let n=$('.r5-flow-note',bar);if(n)n.textContent=t}}
function draw(){bar=$('#r5-flowbar');if(!bar)return;bar.replaceChildren();bar.hidden=!context;if(!context)return;const group=context==='musica'?music:context==='biblioteca'?library:tools;const label=node('strong',context==='musica'?'Músicas':context==='biblioteca'?'Biblioteca':'Ferramentas');bar.append(label);for(const [id,text] of group){const b=node('button',text,id===step?'on':'');b.type='button';b.dataset.flow=id;b.onclick=()=>go(context,id);bar.append(b)}bar.append(node('span','','r5-flow-note'))}
function top(id){close();if(id==='compositor'){context='musica';step='compor'}else if(id==='bibliotecaR5'){context='biblioteca';step='biblioteca'}else if(['qualidade','lab','video','motores','orquestrador'].includes(id)){context='tools';step=({qualidade:'volume',lab:'laboratorio',video:'karaoke',motores:'motores',orquestrador:'orquestrador'})[id]}else if(id==='treino'){context='biblioteca';step='mineracao'}else{context=null;step=null}window.irPara(id)}
function visit(id){if(['roteiro','dj','beatbox','smr','voz','clonagem','codigo'].includes(id)){context=null;step=null}
 else if(id==='bibliotecaR5'){context='biblioteca';step='biblioteca'}
 else if(id==='versoesR5'){context='musica';step='versoes'}else if(id==='compositor'&&context!=='musica'){context='musica';step='compor'}
 else if(id==='treino'){context='biblioteca';step='mineracao'}
 draw();if(context==='biblioteca'&&step==='mineracao')notice('Bancada de mineração existente; execução de motor bloqueada na embalagem de design.');
 if(context==='biblioteca'&&step==='revisao')notice('Revisão das análises existentes; sem aprovação automática.');
 if(context==='musica'&&step==='estudio')notice('Estúdio nativo preservado; selecione uma música/pistas.');
 if(context==='musica'&&step==='master')notice('Qualidade sonora existente; sem processar nesta QA.');
 if(context==='musica'&&step==='exportar')notice('Exportar mix existente: requer pistas preparadas. Nenhum arquivo exportado nesta QA.');
 if(context==='tools'&&step==='vinil')notice('Vinil existente é simulação de timbre, não reconstrução por IA verificada.');
}
async function versions(){close();dialog=node('dialog',undefined,'r5-flow-dialog');dialog.append(node('h2','Editar versão existente'),node('p','Escolha um áudio local já cadastrado. Não gera nem substitui áudio.'));const sel=node('select');const cancel=node('button','Cancelar','outline');cancel.onclick=close;const open=node('button','Abrir editor existente','mint');open.disabled=true;dialog.append(sel,open,cancel);document.body.append(dialog);dialog.showModal();try{const r=await fetch('/api/biblioteca');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();const list=(j.sons||[]).filter(x=>typeof x.url==='string'&&/^\/gerados\/[^/?#]+\.(wav|mp3|flac|ogg|opus|m4a|aac|aiff?)$/i.test(x.url));for(const [i,x] of list.entries()){const o=node('option',x.nome||x.titulo||'Áudio '+(i+1));o.value=String(i);sel.append(o)}open.disabled=!list.length;if(!list.length){const o=node('option','Nenhuma versão local');sel.append(o)}open.onclick=()=>{const x=list[Number(sel.value)];if(x){close();context='musica';step='versoes';window.abrirEditorAudio(x);draw();notice('Editor existente aberto. Não há geração automática.')}}}catch(e){dialog.append(node('p','Falha ao consultar: '+e.message))}}
function go(c,id){context=c;step=id;close();
 if(c==='musica'){
  if(id==='compor'){window.irPara('compositor');const layout=$('#cmp-layout'),editor=$('#cmp-editor');if(layout)layout.classList.remove('editing');if(editor)editor.hidden=true}
  if(id==='versoes'){window.irPara('versoesR5')}
  if(id==='estudio')window.irPara('mixer');
  if(id==='master'){window.irPara('qualidade');window.ORFEUStudioR5?.setQualityMode('master')}
  if(id==='exportar'){window.irPara('mixer');const e=$('#st-export');if(e){e.scrollIntoView({block:'center'});e.classList.add('r5-flow-target');setTimeout(()=>e.classList.remove('r5-flow-target'),2500)}}
 }else if(c==='biblioteca'){
  if(id==='biblioteca')window.irPara('bibliotecaR5');
  if(id==='importar'){window.irPara('bibliotecaR5');$('#r5-insert')?.click();step='importar';draw()}
  if(id==='mineracao')window.irPara('mineracaoR5');
  if(id==='revisao'){window.irPara('revisaoR5');draw();notice('Revisão consultiva, sem vinculação automática.')}
 }else{
  if(id==='volume'||id==='vinil'){window.irPara('qualidade');const pr=$('#qs-profile'),mo=$('#qs-mode');if(pr)pr.value=id==='vinil'?'hifi':'original';if(mo)mo.value=id==='vinil'?'nenhum':'uniformizar';draw();notice(id==='vinil'?'Perfil Vinil Hi-Fi selecionado; simulação de timbre, sem restauração IA verificada.':'Uniformização selecionada; importação externa e lista existentes, sem mineração.')}
  if(id==='laboratorio')window.irPara('lab');if(id==='karaoke')window.irPara('video');if(id==='motores')window.irPara('motores');if(id==='orquestrador')window.irPara('orquestrador')
 }
}
window.ORFEUFlow={top,visit,go,close};
})();
