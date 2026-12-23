'use strict';
(() => {
let access=null;
const mk=(tag,t)=>{const e=document.createElement(tag);e.textContent=t;return e};
const options=[
 ['Biblioteca real desta sessão (fixture e arquivos gerados)','biblioteca'],
 ['Triagem PCM da amostra sintética','triagem'],
 ['Criar receita MIDI e guardar versão','musica'],
 ['Mixar seis faixas sintéticas','daw'],
 ['Medir e nivelar o áudio sintético','qualidade'],
 ['Exportar crossfade de dois decks sintéticos','dj'],
 ['Editar e renderizar grade procedural de 16 pads','pads'],
 ['Exportar textura rosa silenciosa na interface','asmr'],
 ['Registrar associação declarada pelo autor','palavras'],
 ['Exportar grafo de recibos desta sessão','orquestrador']
];
function current(){return /^#[0-9]$/.test(location.hash)?Number(location.hash[1]):0}
function mount(){
  if (!document.querySelector('#stage') || document.querySelector('#legacy'))return;
  const [title,action]=options[current()];
  const toggle=mk('button','Bancada local · abrir');
  toggle.type='button';toggle.className='control lab-button';toggle.id='lab-open';
  toggle.addEventListener('click',()=>open(title,action));
  document.querySelector('#stage').append(toggle);
  if(current()===1){
   const t=mk('button','Aprender timbre sintético');t.type='button';t.id='lab-timbre';t.className='control lab-button';t.style.right='167px';t.addEventListener('click',()=>open('Aprendizado instrumental MLP CPU · sem voz','timbre'));document.querySelector('#stage').append(t);
  }
  if(current()===0||current()===2){
   const addExtra=(label,id,act,right)=>{
    const x=mk('button',label);x.type='button';x.id=id;x.className='control lab-button';x.style.right=right+'px';
    x.addEventListener('click',()=>open(label+' · laboratório temporário',act));document.querySelector('#stage').append(x);
   };
   if(current()===0){addExtra('Projetos','lab-projetos','projetos',167);addExtra('Vídeo / Karaokê','lab-video','video',247);}
   else addExtra('DNA Sonoro','lab-dna','dna',444);
  }
  if(current()===8||current()===9||current()===2){
   const more=mk('button',current()===8?'Locução EN':current()===9?'Fila / Saúde':'Extensão');
   more.type='button';more.id='lab-more';more.className='control lab-button lab-more';
   more.addEventListener('click',()=>open(current()===8?'Locução sintética genérica en-US':current()===9?'Fila e saúde dos motores':'Extensão não generativa',current()===8?'tts':current()===9?'tarefas':'extensao'));
   document.querySelector('#stage').append(more);
  }
  if(current()===2){
   const edit=mk('button','Editar A/B');edit.type='button';edit.className='control lab-button lab-edit';edit.id='lab-edit';
   edit.addEventListener('click',()=>open('Edição nativa não destrutiva de amostra','edicao'));
   const undo=mk('button','Restaurar take');undo.type='button';undo.className='control lab-button lab-undo';undo.id='lab-undo';
   undo.addEventListener('click',()=>open('Restaurar receita anterior (preserva versões)','restaurar'));
   document.querySelector('#stage').append(edit,undo);
  }
}
function open(title,action){
 if(document.querySelector('#lab'))return;
 const dialog=mk('dialog','');dialog.id='lab';dialog.className='lab-dialog';
 dialog.append(mk('h2',title),mk('p','Perfil descartável · sem arquivo pessoal, modelo externo ou reprodução automática.'));
 const form=mk('form','');dialog.append(form);
 const fields={};const steps=[];
 function field(k,label,value,type='text',min,max,step){
   const l=mk('label',label),x=mk('input','');x.type=type;x.value=value;
   if(type==='checkbox')x.checked=true;
   if(type==='number'){x.min=min;x.max=max;x.step=step??1;}
   x.name=k;x.required=type!=='checkbox';l.append(x);form.append(l);fields[k]=x;
 }
 if(['timbre','musica','beatbox','asmr','pads'].includes(action))field('seed','Semente',42,'number',0,999999);
 if(['timbre','musica','beatbox','pads'].includes(action))field('bpm','BPM',112,'number',70,170);
 if(action==='beatbox'){field('passos','16 passos: 1 liga e 0 desliga','1000100010001000');fields.passos.pattern='[01]{16}'}
 if(action==='pads'){
   const matrix=mk('div','');matrix.className='working-pads';matrix.setAttribute('aria-label','16 pads por 16 passos');
   for(let i=0;i<16;i++){
    matrix.append(mk('b','Pad '+(i+1)));const line=[];
    for(let j=0;j<16;j++){
      const q=mk('button','');q.type='button';q.className='work-step';q.setAttribute('aria-label','Pad '+(i+1)+' passo '+(j+1));
      q.setAttribute('aria-pressed',String(i===0&&j%4===0));
      q.addEventListener('click',()=>q.setAttribute('aria-pressed',String(q.getAttribute('aria-pressed')!=='true')));
      matrix.append(q);line.push(q);
    }
    steps.push(line);
   }
   form.append(matrix);
 }
 function choose(name,label,values){
   const l=mk('label',label),x=mk('select','');x.name=name;
   for(const [v,t] of values){const o=mk('option',t);o.value=v;x.append(o)}
   l.append(x);form.append(l);fields[name]=x;
 }
 if(action==='timbre'){choose('classe','Família instrumental sintética',[['corda_sintetica','Corda'],['sopro_sintetico','Sopro'],['sino_sintetico','Sino']]);form.append(mk('p','Treina localmente com 144 sinais autorais, avalia 90 holdout; exporta melodia procedural no perfil aprendido. Não clona vozes.'));}
 if(action==='projetos'){
   choose('acao','Operação',[['listar','Listar'],['criar','Criar'],['abrir','Abrir'],['renomear','Renomear'],['anexar','Anexar artefato da sessão'],['desanexar','Desanexar'],['exportar','Exportar JSON'],['apagar','Apagar (digite APAGAR)']]);
   field('nome','Nome ou APAGAR','Composição de teste');field('pid','ID do projeto (0 para criar/listar)',0,'number',0,999999);
   field('arquivo','ID da amostra ou export','demo');
 }
 if(action==='dna')choose('fonte','Sinal autoral',[['pulso80','Batidas de 80 BPM'],['pulso120','Batidas de 120 BPM'],['sustentado','Tom sustentado'],['silencio','Silêncio']]);
 if(action==='extensao'){field('segundos','Duração acrescentada (s)',1,'number',.25,3,.05);choose('modo','Final',[['silencio','Silêncio'],['frase','Frase tonal própria + crossfade']]);}
 if(action==='tts')choose('frase','Frase de teste · en-US',[['0','Original test for the audio studio'],['1','The temporary studio is ready']]);
 if(action==='daw'){
   for(let i=0;i<6;i++){field('g'+i,'Faixa '+(i+1)+' · ganho (dB)',-15-i,'number',-48,-9);field('p'+i,'Faixa '+(i+1)+' · panorâmica',0,'number',-1,1,.1)}
   field('automacao','Aplicar automação linear de exemplo','','checkbox');
 }
 if(action==='dj')field('crossfade','Crossfader A → B',.5,'number',0,1,.01);
 if(action==='palavras'){field('rotulo','Rótulo autoral da amostra','Frase tonal A');fields.rotulo.maxLength=48;}
 if(action==='restaurar')field('take','Número do take na grade',1,'number',1,40);
 if(action==='edicao'){
   field('ini','Tempo A (segundos)',.5,'number',.25,1.35,.05);
   field('fim','Tempo B (segundos)',1.3,'number',.75,1.85,.05);
   const l=mk('label','Operação de região'),x=mk('select','');x.name='operacao';
   [['cortar','Exportar trecho'],['remover_trecho','Remover segmento e aplicar crossfade'],['amostra','Repetir região duas vezes']].forEach(([v,t])=>{const o=mk('option',t);o.value=v;x.append(o)});
   l.append(x);form.append(l);fields.operacao=x;
 }
 if(action==='qualidade'){
   const l=mk('label','Perfil digital');const x=mk('select','');x.name='perfil';
   ['original','hifi','vintage'].forEach(k=>{const o=mk('option',k);o.value=k;x.append(o)});
   l.append(x);form.append(l);fields.perfil=x;
 }
 const submit=mk('button',action==='biblioteca'?'Atualizar catálogo':'Executar no laboratório');
 submit.type='submit';submit.className='control glow';
 const cancel=mk('button','Fechar');cancel.type='button';cancel.className='control';cancel.addEventListener('click',()=>dialog.close());
 const out=mk('div','Aguardando ação explícita.');out.id='lab-result';out.setAttribute('aria-live','polite');
 form.append(submit,cancel);dialog.append(out);
 dialog.addEventListener('close',()=>dialog.remove());document.body.append(dialog);dialog.showModal();
 if(action==='qualidade'&&location.protocol!=='file:'){
   const note=mk('p','Referência local: consultando...');note.id='cohort-calibration';dialog.insertBefore(note,form);
   fetch('/laboratorio/calibracao').then(r=>r.ok?r.json():null).then(profile=>{
    if(!profile||!profile.available){note.textContent='Sem perfil de referência local. Nenhuma calibração aplicada.';return}
    const b=profile.bands,h=profile.holdout;
    note.textContent='Referência local (não é meta de qualidade nem treino): '+['lufs','true_peak','lra'].filter(k=>b[k]).map(k=>k+' '+b[k].p05+' a '+b[k].p95+' (reserva retrospectiva: '+Math.round(h[k].fraction*100)+'%)').join('; ')+'. Não aplica ganho automaticamente.';
   }).catch(()=>{note.textContent='Referência local indisponível.'});
 }

 if(action==='edicao'&&location.protocol!=='file:')fetch('/laboratorio/onda').then(r=>r.ok?r.json():null).then(info=>{
  if(!info||!Array.isArray(info.amplitude))return;
  const c=mk('canvas','');c.width=540;c.height=76;c.setAttribute('aria-label','Onda medida da amostra sintética, com limites A e B');c.className='wave-measured';
  form.prepend(c);
  const paint=()=>{const g=c.getContext('2d');g.fillStyle='#112238';g.fillRect(0,0,c.width,c.height);
   const x=fields.ini.valueAsNumber/info.duracao_s*c.width,y=fields.fim.valueAsNumber/info.duracao_s*c.width;
   g.fillStyle='#56bfd842';g.fillRect(x,0,Math.max(0,y-x),c.height);
   g.strokeStyle='#8ce5f1';g.beginPath();const peak=Math.max(1e-7,...info.amplitude);
   info.amplitude.forEach((v,j)=>{const px=(j+.5)/info.amplitude.length*c.width,h=v/peak*c.height*.43;g.moveTo(px,c.height*.5-h);g.lineTo(px,c.height*.5+h)});g.stroke();
  };
  fields.ini.addEventListener('input',paint);fields.fim.addEventListener('input',paint);paint();
 }).catch(()=>{});

 form.addEventListener('submit',async e=>{
  e.preventDefault();submit.disabled=true;out.textContent='Executando…';
  try{
   if(location.protocol==='file:')throw Error('Inicie o laboratório local para executar. A cópia visual é apenas referência.');
   if(!access){const z=await fetch('/laboratorio/status');if(!z.ok)throw Error('Laboratório local indisponível.');access=await z.json()}
   const payload=Object.fromEntries(Object.entries(fields).map(([k,x])=>[k,x.type==='number'?x.valueAsNumber:x.type==='checkbox'?x.checked:x.value]));
   if(action==='daw'){payload.ganhos=[];payload.panoramas=[];for(let i=0;i<6;i++){payload.ganhos.push(payload['g'+i]);payload.panoramas.push(payload['p'+i]);delete payload['g'+i];delete payload['p'+i]}}
   if(action==='pads')payload.grade=steps.map(xs=>xs.map(x=>x.getAttribute('aria-pressed')==='true'?'1':'0').join(''));
   if(action==='tts')payload.frase=Number(payload.frase);
   const headers={'Content-Type':'application/json','X-Orfeu-Laboratorio':access.token};
   const post=(route,body)=>fetch('/laboratorio/'+route,{method:'POST',headers,body:JSON.stringify(body)});
   let data;
   if(action==='biblioteca'||action==='tarefas'){
    const r=await fetch('/laboratorio/'+action);if(!r.ok)throw Error('Consulta indisponível.');data=await r.json();
    if(action==='tarefas')data.saude=access.motores;
   }else{
    if(action==='tts'&&!access.motores?.FFmpeg?.flite)throw Error('Nesta instalação não foi verificado Flite com licença local. Nenhum modelo foi baixado.');
    const r=await post('fila',{mesa:action,entrada:payload});
    let job=await r.json();if(!r.ok)throw Error(job.erro||'Tarefa recusada.');
    const jid=job.id;
    const cancelJob=mk('button','Cancelar se em espera');cancelJob.type='button';cancelJob.className='control';
    cancelJob.addEventListener('click',async()=>{const r=await post('tarefas/'+jid+'/cancelar',{});cancelJob.textContent=r.ok?'Cancelada':'Já iniciou ou terminou';});
    out.append(cancelJob);
    for(let i=0;i<180&&['queued','running'].includes(job.estado);i++){
      await new Promise(f=>setTimeout(f,120));
      job=await (await fetch('/laboratorio/tarefas/'+jid)).json();
    }
    if(job.estado!=='completed')throw Error(job.resultado?.erro||'Tarefa '+job.estado+'.');
    data=job.resultado;
    data.recibo_fila=jid;
   }
   const link=(name,path)=>{const a=mk('a',name);a.href=path;a.className='original';a.download='';out.append(a,mk('br',''))};
   out.textContent='Resultado verificado nesta sessão.';
   if(/^\/laboratorio\/arquivo\/[a-z0-9-]+$/.test(data.arquivo||''))link('Descarregar arquivo do laboratório',data.arquivo);
   if(data.a_original==='/laboratorio/arquivo/demo')link('A · Descarregar origem preservada',data.a_original);
   if(Array.isArray(data.tarefas))for(const q of data.tarefas)if(['completed','withdrawn'].includes(q.estado)&&q.resultado?.arquivo){
     const recover=q.estado==='withdrawn';const r=mk('button',(recover?'Restaurar no catálogo: ':'Retirar da biblioteca: ')+q.bancada);r.type='button';r.className='control';
     r.addEventListener('click',async()=>{const reply=await post('tarefas/'+q.id+(recover?'/restaurar':'/retirar'),{});r.textContent=reply.ok?(recover?'Restaurada · recibo preservado':'Retirada · recibo preservado'):'Ação recusada';if(reply.ok)r.disabled=true});out.append(r);
   }
   if(Array.isArray(data.itens)){for(const q of data.itens)if(/^[a-z0-9-]+$/.test(q.id))link(q.nome+' · '+q.origem,'/laboratorio/arquivo/'+q.id)}
   out.append(mk('pre',JSON.stringify(data,null,2)));
   out.dataset.ok='true';
  }catch(err){out.dataset.ok='false';out.textContent=err.message}
  finally{submit.disabled=false}
 });
}
window.addEventListener('hashchange',mount);mount();
})();
