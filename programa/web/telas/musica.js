/* Músicas: telas 12 a 18a do guia. Compor (letra, estilos e vozes, referências) e editar versão (versões, letra no tempo, palavra, duração). */
(()=>{'use strict';
const {h,ico,tempo,pedir,outro,onda,capa,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra,botaoTocar}=window.OF;
const LETRA='.txt,.lrc,.srt,.md,.docx',au=()=>document.querySelector('#audio');
const EFEITOS=['Eco','Distorcido','Reverb','Telefone','Rádio','Robótico','Dobrado','Coro de fundo'];
const INTERPRETACAO=['Baixo','Sussurrado','Crescente','Gritado','Rasgado','Suave','Falado','Desesperado','Intenso','Emocionado','Rouco','Agudo','Grave'];
const RITMOS=['Automático','Bossa nova','Samba','Rock','Balada','Reggae','Funk','Forró','Valsa','Hip-hop','Eletrônico','Meio-tempo','Dobro do tempo'];
const SECOES=['Introdução','Verso','Pré-refrão','Refrão','Ponte','Solo','Final'];
/* o motor de música foi treinado com marcas em inglês */
const INGLES={eco:'echo',distorcido:'distorted',reverb:'reverb-heavy',telefone:'telephone effect','rádio':'radio effect','robótico':'robotic vocal',dobrado:'double-tracked vocal','coro de fundo':'background vocals',baixo:'low voice',sussurrado:'whispered',crescente:'crescendo',gritado:'screamed',rasgado:'raspy vocal',suave:'soft',falado:'spoken',desesperado:'desperate',intenso:'intense',emocionado:'emotional',rouco:'husky',agudo:'high-pitched',grave:'deep voice',instrumental:'instrumental','voz feminina':'female vocal','voz masculina':'male vocal','as duas vozes':'duet','meio-tempo':'half-time','dobro do tempo':'double-time',forte:'loud','médio':'medium'};
const en=t=>INGLES[t.toLocaleLowerCase('pt')]||t;
const maiuscula=t=>t?t[0].toLocaleUpperCase('pt')+t.slice(1):'';
const lerTempo=t=>{const m=String(t).trim().match(/^(?:(\d{1,2}):)?(\d{1,3})(?:[.,](\d+))?$/);return m?(+(m[1]||0))*60+ +m[2]+(m[3]?+('0.'+m[3]):0):NaN};
/* "ao refrão", "à ponte", "à música" */
const aoNome=n=>{const p=n.toLocaleLowerCase('pt').split(/[ (]/)[0];return (/ção$|a$|e$|^intro$/.test(p)?'à ':/[oslr]$/.test(p)?'ao ':'a ')+(/^verso/i.test(n)?n.toLocaleLowerCase('pt'):p)};
const encurta=t=>t.replace(/(\p{L})\1{2,}/giu,'$1');
const letraDe=n=>String.fromCharCode(65+n%26);

let raiz,P=null,tela='letra',ultimaCompor='letra',ultimaEditar='versoes',biblio=null,vigia=null;
const gerando=new Map();
const nova=()=>({titulo:'Nova música',estilo:'',letra:'',estilos:[],bpm:0,duracao:150,voz:{fonte:'auto',genero:'',ids:['',''],dist:'alternar'},refs:{},versoes:[],ativa:0,capa:'',modo:'texto'});
const versao=()=>P.versoes[P.ativa]||P.versoes[0]||null;

/* ---------- guardar sozinho */
let relogioSalvar;
async function salvarJa(p=P){clearTimeout(relogioSalvar);const r=await pedir('musica',{projeto:p});p.id=r.id;try{localStorage.setItem('of_musica',p.id)}catch(_){}}
const temAlgo=p=>p.id||p.letra.trim()||p.versoes.length||p.estilos.length||p.titulo!=='Nova música';
const mudou=()=>{clearTimeout(relogioSalvar);const p=P;relogioSalvar=setTimeout(()=>{if(temAlgo(p))salvarJa(p).catch(e=>avisar(e,true))},900)};

/* ---------- letra: um texto só, que as duas telas de letra leem */
function lerBlocos(texto){
  const b=[];let a=null;
  for(const l of texto.split('\n')){
    const m=l.match(/^\s*\[(?!\s*\+)([^\]]+)\]\s*$/);
    if(m){const p=m[1].split(/\s+-\s+/),t=[];while(p.length>1&&/^\d{1,2}:\d{2}$/.test(p[1].trim()))t.push(lerTempo(p.splice(1,1)[0]));
      const tags=p.slice(1).join(' - ').split('+').map(x=>x.trim()).filter(Boolean);
      a={nome:p[0].trim(),ini:t[0],fim:t[1],repetir:1,ritmo:'',curva:null,tags:[],linhas:[]};
      for(const x of tags){let n;if(n=x.match(/^repetir (\d+)x$/i))a.repetir=+n[1];else if(n=x.match(/^ritmo (.+)$/i))a.ritmo=n[1];else if(n=x.match(/^(forte|médio|suave) para (forte|médio|suave)$/i))a.curva=[n[1].toLowerCase(),n[2].toLowerCase()];else a.tags.push(x)}
      b.push(a)}
    else{if(!a){if(!l.trim())continue;a={nome:'',repetir:1,ritmo:'',curva:null,tags:[],linhas:[]};b.push(a)}a.linhas.push(l)}
  }
  for(const x of b)while(x.linhas.length&&!x.linhas.at(-1).trim())x.linhas.pop();
  return b;
}
const cabecalho=x=>'['+[x.nome,...(Number.isFinite(x.ini)&&Number.isFinite(x.fim)?[tempo(x.ini),tempo(x.fim)]:[]),[...x.tags,x.repetir>1&&`repetir ${x.repetir}x`,x.ritmo&&'ritmo '+x.ritmo,x.curva&&x.curva.join(' para ')].filter(Boolean).join('+')].filter(Boolean).join(' - ')+']';
const escreverBlocos=b=>b.map(x=>[x.nome&&cabecalho(x),...x.linhas].filter(l=>l!==''&&l!==undefined||l==='').join('\n')).join('\n\n');
const semMarcas=l=>l.replace(/\s*\[\+[^\]]*\]/g,'').trim(),semAspas=l=>l.replace(/^["“]|["”]$/g,'');
const marcasDe=l=>[...l.matchAll(/\[\+([^\]]*)\]/g)].flatMap(m=>m[1].split('+').map(x=>x.trim()).filter(Boolean));
const letraLimpa=t=>t.split('\n').map(l=>/^\s*\[(?!\s*\+)/.test(l)?l:semAspas(semMarcas(l))).join('\n');
/* chave da seção: nome, e um número se o nome se repete */
const chaves=b=>{const n={};return b.map(x=>{const k=x.nome||'Letra';n[k]=(n[k]||0)+1;return n[k]>1?k+' ('+n[k]+')':k})};
function letraDoMotor(){
  const v=P.voz,s=[];let vez=0;
  for(const x of lerBlocos(P.letra)){
    const refrao=/refr|coro|chorus/i.test(x.nome),canta=x.linhas.some(l=>semMarcas(l));let extra=[];
    if(canta&&v.genero==='dueto')extra=[v.dist==='juntas'||v.dist==='alternar'&&refrao?'duet':vez++%2?'male vocal':'female vocal'];
    const cab=x.nome?'['+[x.nome,[...x.tags.map(en),...extra,x.ritmo&&en(x.ritmo)+' rhythm',x.curva&&`from ${en(x.curva[0])} to ${en(x.curva[1])}`].filter(Boolean).join(', ')].filter(Boolean).join(' | ')+']':extra[0]?'['+extra[0]+']':'';
    const corpo=[];for(const l of x.linhas){const t=semAspas(semMarcas(l)),m=marcasDe(l);if(m.length&&t)corpo.push('['+m.map(en).join(', ')+']');corpo.push(t)}
    for(let i=0;i<x.repetir;i++)s.push([cab,...corpo].filter(Boolean).join('\n'));
  }
  return s.join('\n\n');
}
function estiloDoMotor(){
  const e=[...P.estilos].filter(x=>x.peso>0).sort((a,b)=>b.peso-a.peso),v=P.voz,p=[];
  if(e.length)p.push(e.map((x,i)=>i?`with ${x.peso}% ${x.nome}`:e.length>1?`${x.nome} ${x.peso}%`:x.nome).join(', '));
  if(P.estilo)p.push(P.estilo);
  if(v.genero)p.push({feminina:'female vocal',masculina:'male vocal',dueto:'male and female duet'}[v.genero]);
  if(v.fonte==='biblioteca')for(const id of v.ids.slice(0,v.genero==='dueto'?2:1)){const x=biblio?.vozes.find(y=>y.id===id);if(x?.etiquetas.length)p.push(x.etiquetas.map(en).join(' ')+' voice')}
  if(Object.values(P.refs).some(r=>r.soRitmo))p.push('same groove as the reference, original melody');
  return p.join(', ');
}

/* ---------- motor */
async function motorLigado(){
  let s=await outro('/api/musica_status');if(s.online)return true;
  if(!s.baixado)throw Error('O motor de música não está instalado neste computador. Veja em Ferramentas, Motores.');
  if(!await perguntar('Ligar o motor de música?','Ele está desligado. Ligar leva alguns minutos e usa bastante memória; a mineração espera se o computador ficar cheio.','Ligar'))return false;
  await outro('/api/ligar_musica',{});avisar('Ligando o motor de música…');
  for(let i=0;i<100;i++){await new Promise(r=>setTimeout(r,3000));s=await outro('/api/musica_status').catch(()=>s);if(s.online)return true}
  throw Error('O motor de música demorou demais para ligar.');
}
const sonsDaBiblioteca=async()=>(biblio=await pedir('biblioteca'));
async function nomearNaBiblioteca(url,nome){const b=await sonsDaBiblioteca(),x=b.trabalhos.find(t=>t.url===url);if(x)await outro('/api/r5/catalogo/editar',{id:x.id,kind:'alias',value:nome.slice(0,120)})}
const acrescentar=(p,v)=>{v.nome='Versão '+letraDe(p.versoes.length);p.versoes.push(v);return v};
const gerar=tentar(async()=>{
  const p=P;if(gerando.has(p)){avisar('Esta música ainda está sendo criada.');return}
  if(!p.letra.trim()&&!p.estilos.length&&!p.estilo)throw Error('Escreva a letra ou escolha um estilo primeiro.');
  gerando.set(p,Date.now());pintarGerar();
  try{
    if(!await motorLigado())return;
    if(p.voz.fonte==='biblioteca'&&!biblio)await sonsDaBiblioteca();
    const ks=chaves(lerBlocos(p.letra)),recortes=ks.map(k=>p.refs[k]).filter(Boolean);
    if(!recortes.length&&p.voz.fonte==='biblioteca')for(const id of p.voz.ids.slice(0,p.voz.genero==='dueto'?2:1)){const a=biblio.vozes.find(x=>x.id===id)?.amostras[0];if(a)recortes.push({url:a.url,inicio:0})}
    const ref=recortes.length?(await pedir('musica/recorte',{recortes})).url:'';
    if(P===p)await salvarJa(p);
    const cantada=lerBlocos(p.letra).some(b=>b.linhas.some(l=>semMarcas(l)));
    const r=await outro('/api/musica',{estilo:estiloDoMotor()||'pop',letra:letraDoMotor(),bpm:p.bpm||'',duracao:tempo(p.duracao),instrumental:!cantada,versoes:1,referencia:ref,formato:'flac'});
    for(const [i,url] of (r.urls||[r.url]).entries()){const v=acrescentar(p,{url,letra:p.letra,bpm:r.bpm||p.bpm,descr:p.estilos.slice(0,2).map(e=>e.nome).join(' • '),secoes:null,notas:{}});if(!p.capa&&r.capas?.[i])p.capa=r.capas[i];await nomearNaBiblioteca(url,p.titulo+', versão '+v.nome.slice(7)).catch(()=>{})}
    p.ativa=p.versoes.length-1;await salvarJa(p);avisar('"'+p.titulo+'" ficou pronta. Ouça em Versões.');
    if(P===p&&raiz?.isConnected&&naTela())ir('versoes');
  }finally{gerando.delete(p);pintarGerar()}
});
const naTela=()=>document.querySelector('#scr-telaMusica.active');
function pintarGerar(){const b=raiz?.querySelector('.gerar');if(!b||!P)return;const t=gerando.get(P);b.disabled=!!t;b.lastChild.textContent=t?'Criando… '+tempo((Date.now()-t)/1000):b.dataset.nome;clearTimeout(vigia);if(t)vigia=setTimeout(pintarGerar,1000)}

/* ---------- cabeçalho */
const PASSOS=[['compor','Compor'],['editar','Editar versão'],['estudio','Estúdio']];
function irPasso(id){if(id==='compor')ir(ultimaCompor);else if(id==='editar'){if(!P.versoes.length)avisar('Crie uma prévia primeiro, ou abra uma música da biblioteca.');else ir(ultimaEditar)}else window.irPara('telaEstudio')}
function menuProjeto(b){menu(b,[{nome:'Nova música',icone:'mais',acao:()=>{P=nova();ir('letra')}},{nome:'Abrir outra música',icone:'pasta',acao:tentar(outras)},'-',{nome:'Mudar nome e estilo',icone:'lapis',acao:renomear},{nome:'Trocar a capa',icone:'imagem',acao:tentar(trocarCapa)},'-',{nome:'Importar letra de um arquivo',icone:'texto',acao:importarLetra},{nome:'Exportar a letra em TXT',icone:'baixar',acao:exportarLetra},P.id&&'-',P.id&&{nome:'Apagar esta composição',icone:'lixo',perigo:true,acao:tentar(async()=>{if(!await perguntar('Apagar esta composição?','A letra e os ajustes saem desta lista. As versões já criadas continuam na biblioteca.','Apagar',{perigo:true}))return;clearTimeout(relogioSalvar);P.lixeira=true;await salvarJa(P);P=nova();ir('letra')})}])}
async function outras(){
  const {itens}=await pedir('musicas');const area=h('div.mu-abrir');
  const d=dialogo('Abrir outra música',area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')));
  area.append(...(itens.length?itens.slice(0,400).map(x=>h('button',{onclick:tentar(async()=>{await abrir(x.id);d.close();ir(P.versoes.length?ultimaEditar:'letra')})},capa({nome:x.titulo,capa:x.capa}),h('b.of-corta',null,x.titulo),h('span',null,x.versoes===1?'1 versão':x.versoes+' versões'))):[h('p',null,'Nenhuma composição guardada ainda.')]));
}
function renomear(){const t=h('input',{type:'text',value:P.titulo,maxLength:120}),e=h('input',{type:'text',value:P.estilo,maxLength:200,placeholder:'Ex.: Post-hardcore experimental'});const d=dialogo('Nome e estilo',h('label.of-linha',null,'Nome da música',t),h('label.of-linha',null,'Estilo em poucas palavras',e),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{P.titulo=t.value.trim()||P.titulo;P.estilo=e.value.trim();mudou();d.close();ir(tela)}},'Salvar')));t.select()}
async function trocarCapa(){const b=await sonsDaBiblioteca();if(!b.imagens.length){avisar('A biblioteca ainda não tem imagens. Importe em Biblioteca, Imagens.');return}const d=dialogo('Escolher a capa',h('div.arte',null,b.imagens.map(i=>h('button',{'aria-label':i.name,onclick:()=>{P.capa=i.url;mudou();d.close();ir(tela)}},capa({nome:i.name,capa:i.url})))),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))}
const importarLetra=()=>escolherArquivos(LETRA,false,tentar(async([f])=>{const c=new FormData();c.append('arquivo',f);const {letra}=await pedir('letra/ler-arquivo',c);if(P.letra.trim()&&!await perguntar('Trocar a letra atual?','A letra do arquivo entra no lugar da que está na tela. Você pode desfazer.','Trocar'))return;mudarLetra(letra);ir('letra')}));
function exportarLetra(){const t=letraLimpa(P.letra).trim();if(!t){avisar('Esta música ainda não tem letra.');return}const u=URL.createObjectURL(new Blob(['\ufeff'+t.replace(/\r?\n/g,'\r\n')+'\r\n'],{type:'text/plain'})),a=h('a',{href:u,download:P.titulo.replace(/[\\/:*?"<>|]/g,' ')+'.txt'});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),9000)}
function campoTempo(valor,rotulo,aoMudar,{min=0,max=600}={}){const i=h('input.mu-t',{type:'text',value:tempo(valor,true),'aria-label':rotulo,inputMode:'numeric',onfocus:()=>i.select(),onkeydown:e=>{if(e.key==='Enter')i.blur()},onchange:()=>{const v=lerTempo(i.value);if(!Number.isFinite(v)||v<min||v>max)avisar(`Use um tempo entre ${tempo(min,true)} e ${tempo(max,true)}.`,true);else valor=v;i.value=tempo(valor,true);aoMudar(valor)}});i.por=v=>{valor=v;i.value=tempo(v,true)};return i}
const seg=(itens,on,fn,cls='',rotulo)=>h('div.mu-seg',{class:cls,role:'group','aria-label':rotulo},itens.map(([id,n])=>h('button',{class:id===on?'on':'','aria-pressed':id===on,onclick:()=>fn(id)},n)));
function cabeca(fim,pilula){
  const passo=['letra','blocos','estilos','refs'].includes(tela)?'compor':'editar';
  const nome=h('button.mu-nome',{'aria-haspopup':'menu','aria-label':P.titulo+', opções da música',onclick:e=>menuProjeto(e.currentTarget)},h('b.of-corta',null,P.titulo),ico('baixo',22,2.6));
  const passos=seg(PASSOS,passo,irPasso,'passos','Etapas da música');
  return h('div.mu-cab',{class:pilula?'pil':''},h('button.cp',{'aria-label':'Trocar a capa',onclick:tentar(trocarCapa)},capa({nome:P.titulo,capa:P.capa})),h('span.of-risco'),
    h('div.tit',{class:P.titulo.length>24||(P.estilo||'').length>34?'longo':''},nome,pilula?passos:h('span.sub.of-corta',{onclick:renomear},P.estilo||P.estilos.map(e=>e.nome).join(' e ')||'Escolha um estilo')),!pilula&&passos,h('span.vao'),fim);
}
const botaoGerar=(nome,cls='')=>h('button.of-b1.gerar',{class:cls,'data-nome':nome,onclick:gerar},ico('brilho',36),h('span',null,nome));
function fimCompor(pilula){const t=campoTempo(P.duracao,'Duração',v=>{P.duracao=v;mudou()},{min:10});return [h('label.dur',null,pilula&&ico('relogio',30),'Duração',t),h('span.of-risco'),botaoGerar('Gerar prévia')]}
const abas=(itens,fn,cls)=>h('div.mu-abas',{class:cls,role:'tablist'},itens.map(([id,n,i])=>h('button',{role:'tab',class:id===(tela==='blocos'?'letra':tela)?'on':'','aria-selected':id===(tela==='blocos'?'letra':tela),onclick:()=>fn(id)},i&&ico(i,30),n)));
const abasCompor=pil=>abas([['letra','Letra e marcações','lapis'],['estilos','Estilos e vozes','ondas'],['refs','Referências','camadas']].map(x=>pil?x:x.slice(0,2)),id=>ir(id==='letra'&&P.modo==='blocos'?'blocos':id),'c3'+(pil?' pil':''));
const abasEditar=()=>abas([['versoes','Versões'],['tempo','Letra sincronizada'],['palavra','Palavra'],['duracao','Duração']],id=>ir(id),'c4');

async function ir(t){
  if(!P)P=nova();pararLaco();
  if(['versoes','tempo','palavra','duracao'].includes(t)){if(!P.versoes.length)t='letra';else ultimaEditar=t}
  if(['letra','blocos','estilos','refs'].includes(t)){ultimaCompor=t;if(t==='letra')P.modo='texto';if(t==='blocos')P.modo='blocos'}
  tela=t;if(!raiz?.isConnected)return;
  try{await TELAS[t]();pintarGerar()}catch(e){raiz.replaceChildren(h('div.mu',null,h('div.of-nada',{role:'alert'},'Não consegui abrir esta tela. ',String(e.message),' ',h('button.of-b2',{onclick:()=>ir(t)},'Tentar de novo'))))}
}

/* ---------- 12: letra em texto, com marcações */
let passado=[],futuro=[],sel=[0,0],escopo='Frase';
function mudarLetra(t,guarda=true){if(t===P.letra)return;if(guarda){passado.push(P.letra);if(passado.length>200)passado.shift();futuro=[]}P.letra=t;mudou()}
function linhaEm(t,i){const a=t.lastIndexOf('\n',i-1)+1,b=t.indexOf('\n',i);return [a,b<0?t.length:b]}
/* vogal sustentada: é a própria letra repetida, que é o que o motor canta */
const VOGAL=/([aeiouáéíóúâêôãõà])\1*(?=[^aeiouáéíóúâêôãõà]*$)/i;
const sustentar=(t,n)=>t.replace(VOGAL,(m,v)=>v+v.toLowerCase().repeat(n)),sustento=t=>(t.match(VOGAL)?.[0].length||1)-1;
function telaLetra(){
  let ajuste={marcas:[],n:0},digitando=0;
  const t=h('textarea',{value:P.letra,spellcheck:false,'aria-label':'Letra da música',placeholder:'Escreva ou cole a letra aqui. Use "+ Seção" para separar verso, refrão e ponte.'}),fundo=h('pre',{'aria-hidden':'true'});
  const alvo=h('input.alvo',{type:'text','aria-label':'Texto selecionado',placeholder:'Selecione um pedaço da letra',readOnly:true}),chI=h('div.chips'),chE=h('div.chips');
  const vog=barra(0,v=>{ajuste.n=Math.round(v*8);alvo.value=sustentar(alvo.base||'',ajuste.n)},'Sustentar vogal');
  const pintar=()=>{
    const s=t.value,partes=[];let i=0;
    for(const l of s.split('\n')){const fim=i+l.length;
      if(/^\s*\[(?!\s*\+)[^\]]*\]\s*$/.test(l))partes.push(h('b',null,l));
      else{const pedacos=[];let u=0;for(const m of l.matchAll(/\[\+[^\]]*\]/g)){pedacos.push([u,m.index,0],[m.index,m.index+m[0].length,1]);u=m.index+m[0].length}pedacos.push([u,l.length,0]);
        for(const [a,b,m] of pedacos){if(b<=a)continue;if(m){partes.push(h('i',null,l.slice(a,b)));continue}const x=Math.max(a,sel[0]-i),y=Math.min(b,sel[1]-i);if(y>x&&sel[1]>sel[0])partes.push(l.slice(a,x),h('mark',null,l.slice(x,y)),l.slice(y,b));else partes.push(l.slice(a,b))}}
      partes.push('\n');i=fim+1}
    fundo.replaceChildren(...partes,' ');fundo.scrollTop=t.scrollTop};
  const chips=()=>{const f=e=>ajuste.marcas.filter(x=>EFEITOS.some(y=>y.toLowerCase()===x.toLowerCase())===e).map(x=>h('span.chip',null,maiuscula(x),h('button',{'aria-label':'Tirar '+x,onclick:()=>{ajuste.marcas=ajuste.marcas.filter(y=>y!==x);chips()}},ico('x',17,2.6))));
    const i=f(false);chI.replaceChildren(...(i.length?i:[h('span.nenhum',null,'Nenhuma ainda')]));chE.replaceChildren(...f(true),h('button.mais',{onclick:maisMarca},ico('mais',20,2.4),'Adicionar'))};
  const escolher=()=>{
    const s=t.value;let [a,b]=[t.selectionStart,t.selectionEnd],m=[];
    if(escopo==='Seção'){let i=a;for(;;){const [x,y]=linhaEm(s,i);if(/^\s*\[(?!\s*\+)/.test(s.slice(x,y))||!x){a=x;b=y;break}i=x-1}const x=lerBlocos(s.slice(a,b))[0];m=x?.nome?x.tags:[]}
    else if(escopo==='Frase'){const [x,y]=linhaEm(s,a);const l=s.slice(x,y);m=marcasDe(l);a=x;b=x+l.replace(/\s*\[\+[^\]]*\]/g,'').length;if(/^\s*\[(?!\s*\+)/.test(l)){b=a;m=[]}}
    else{const letra=c=>c&&!/[\s"“”.,;:!?()[\]+]/.test(c);if(a===b){while(letra(s[a-1]))a--;while(letra(s[b]))b++}const d=s.slice(b).match(/^\[\+[^\]]*\]/);m=d?marcasDe(d[0]):[]}
    sel=[a,b];const limpo=escopo==='Seção'?lerBlocos(s.slice(a,b))[0]?.nome||'':semAspas(s.slice(a,b));alvo.value=alvo.base=limpo;ajuste={marcas:[...m],n:escopo==='Seção'?0:sustento(limpo)};vog.valor(ajuste.n/8);chips();pintar()};
  function maisMarca(){
    const livre=h('input',{type:'text',maxLength:60,placeholder:'Ou escreva outra marcação'}),por=x=>{x=x.replace(/[[\]+\n]/g,' ').trim().toLowerCase();if(x&&!ajuste.marcas.some(y=>y.toLowerCase()===x))ajuste.marcas.push(x);chips();d.close()};
    const grupo=(n,v)=>[h('h3.mu-h3',null,n),h('div.mu-grade',null,v.map(x=>h('button',{onclick:()=>por(x)},x)))];
    const d=dialogo('Adicionar marcação',grupo('Interpretação',INTERPRETACAO),grupo('Efeitos',EFEITOS),h('label.of-linha',null,livre),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>por(livre.value)},'Adicionar')))}
  const por=(s,a,b)=>{mudarLetra(s);t.value=s;t.focus({preventScroll:true});t.setSelectionRange(a,b);escolher()};
  const aplicar=()=>{
    const s=t.value,[a,b]=sel;if(a===b){avisar('Clique primeiro numa frase, palavra ou seção da letra.');return}
    if(escopo==='Seção'){const x=lerBlocos(s.slice(a,b))[0];if(!x?.nome){avisar('Este pedaço ainda não tem seção. Use "+ Seção".');return}x.tags=ajuste.marcas;const n=cabecalho(x);por(s.slice(0,a)+n+s.slice(b),a,a);return}
    const novo=ajuste.n===sustento(alvo.base)?s.slice(a,b):sustentar(s.slice(a,b),ajuste.n),marca=ajuste.marcas.length?(escopo==='Frase'?' ':'')+'[+'+ajuste.marcas.join('+')+']':'';
    const resto=escopo==='Frase'?s.slice(linhaEm(s,b)[1]):s.slice(b).replace(/^\[\+[^\]]*\]/,'');por(s.slice(0,a)+novo+marca+resto,a,a)};
  const volta=(de,para)=>{if(!de.length)return;para.push(P.letra);const s=de.pop();P.letra=s;mudou();t.value=s;escolher()};
  const secao=()=>{const n=h('input',{type:'text',maxLength:80,placeholder:'Outro nome'}),cria=x=>{x=x.replace(/[[\]\n]/g,'').trim();if(!x)return;d.close();if(x==='Verso')x='Verso '+(lerBlocos(t.value).filter(b=>/^verso/i.test(b.nome)).length+1);const s=t.value,[,f]=linhaEm(s,t.selectionEnd),c=(s.trim()?'\n\n':'')+'['+x+']\n';por(s.slice(0,f)+c+s.slice(f).replace(/^\n+/,'\n'),f+c.length,f+c.length)};
    const d=dialogo('Nova seção',h('div.mu-grade',null,SECOES.map(x=>h('button',{onclick:()=>cria(x)},x))),h('label.of-linha',null,n),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>cria(n.value)},'Criar seção')))};
  const colarLetra=tentar(async e=>{let c='';try{c=await navigator.clipboard.readText()}catch(_){}if(!c){menu(e.target.closest('button'),[{nome:'Importar de um arquivo',icone:'texto',acao:importarLetra},{nome:'Colar com Ctrl+V na letra',icone:'colar',acao:()=>t.focus()}]);return}c=c.replace(/\r\n?/g,'\n');const s=t.value,a=t.selectionStart;por(s.slice(0,a)+c+s.slice(t.selectionEnd),a+c.length,a+c.length)});
  t.addEventListener('input',()=>{const agora=Date.now();mudarLetra(t.value,agora-digitando>700||!passado.length);digitando=agora;pintar()});
  t.addEventListener('scroll',()=>{fundo.scrollTop=t.scrollTop});for(const e of ['mouseup','keyup','select'])t.addEventListener(e,x=>{if(e!=='keyup'||x.key.startsWith('Arrow')||x.key==='Enter')escolher()});
  t.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&e.key==='z'){e.preventDefault();volta(passado,futuro)}else if((e.ctrlKey||e.metaKey)&&(e.key==='y'||e.shiftKey&&e.key==='Z')){e.preventDefault();volta(futuro,passado)}});
  const editor=h('section.of-painel.ed',null,h('div.ferr',null,h('button.bt',{onclick:colarLetra},ico('colar',30),'Colar letra'),h('button.bt',{onclick:secao},ico('mais',22,2.2),'Seção'),h('button.bt',{onclick:maisMarca},ico('mais',22,2.2),'Marcação'),h('button.bt.modo',{title:'Ver a mesma letra em blocos',onclick:()=>ir('blocos')},ico('camadas',26),'Blocos'),h('span.vao'),h('span.of-risco'),h('button.q',{'aria-label':'Desfazer',onclick:()=>volta(passado,futuro)},ico('desfaz',36)),h('button.q',{'aria-label':'Refazer',onclick:()=>volta(futuro,passado)},ico('refaz',36)),h('span.of-risco'),h('button.q',{'aria-label':'Ampliar o editor',onclick:()=>{raiz.querySelector('.letra').classList.toggle('cheia');pintar()}},ico('ampliar',38,2.2))),h('div.folha',null,fundo,t));
  const escopos=h('div');const pintaEscopo=()=>escopos.replaceChildren(seg([['Seção','Seção'],['Frase','Frase'],['Palavra','Palavra']],escopo,x=>{escopo=x;pintaEscopo();escolher()},'e3','O que marcar'));pintaEscopo();
  raiz.replaceChildren(h('div.mu.ang',null,cabeca(fimCompor()),h('div.mu-corpo.letra',null,h('div.col',null,abasCompor(),editor),h('aside.of-painel.lado',null,h('h2.of-h2',null,'Marcar seleção'),escopos,alvo,h('div.rola',null,h('h3',null,'Interpretação'),chI,h('h3',null,'Efeitos'),chE,h('h3',null,'Sustentar vogal'),h('div.vog',null,vog)),h('div.dois',null,h('button.of-b2',{onclick:tentar(()=>ouvirSecaoEm(t.selectionStart))},ico('tocar',34),'Ouvir trecho'),h('button.of-b1',{onclick:aplicar},'Aplicar à seleção'))))));
  t.setSelectionRange(Math.min(sel[0],t.value.length),Math.min(sel[1],t.value.length));escolher();
}
/* a seção onde está o cursor, tocada na versão mais recente */
function ouvirSecaoEm(pos){const n=lerBlocos(P.letra.slice(0,Math.max(pos,1))).length-1;return ouvirSecao(Math.max(0,n))}
async function ouvirSecao(i){
  const v=versao();if(!v)throw Error('Para ouvir, crie a música em "Gerar prévia".');
  const k=chaves(lerBlocos(P.letra))[i],s=await secoesDa(v),x=s.find(y=>y.nome===k)||s[Math.min(i,s.length-1)];
  tocarTrecho(v,x.inicio,x.fim);
}

/* ---------- 12a: a mesma letra em blocos */
let blocoSel=0;
const niveis=['suave','médio','forte'],altura={suave:.22,'médio':.55,forte:.88},nivelDe=v=>v>.7?'forte':v>.38?'médio':'suave';
function telaBlocos(){
  const B=lerBlocos(P.letra);blocoSel=Math.max(0,Math.min(blocoSel,B.length-1));
  const grava=()=>mudarLetra(escreverBlocos(B)),refaz=()=>{grava();ir('blocos')};
  const troca=(i,j)=>{if(j<0||j>=B.length||i===j)return;const [x]=B.splice(i,1);B.splice(j,0,x);blocoSel=j;refaz()};
  const nomear=(x,i)=>{const antes=chaves(B)[i],n=h('input',{type:'text',value:x.nome,maxLength:80}),e=h('input',{type:'text',value:x.tags.join(', '),maxLength:200,placeholder:'Ex.: MPB, suave'});const d=dialogo('Nome e descrição da seção',h('label.of-linha',null,'Nome',n),h('label.of-linha',null,'Descrição, separada por vírgulas',e),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{x.nome=n.value.replace(/[[\]\n]/g,'').trim()||x.nome||'Verso';x.tags=e.value.replace(/[[\]+\n]/g,' ').split(',').map(t=>t.trim()).filter(Boolean);const k=chaves(B)[i];if(P.refs[antes]&&k!==antes){P.refs[k]=P.refs[antes];delete P.refs[antes]}d.close();refaz()}},'Salvar')))};
  const pilulas=x=>[x.tags.length>0&&h('span.pl.of-corta',{class:x.linhas.length?'am':'rx'},x.tags.slice(0,4).map(maiuscula).join(' • ')),x.ritmo&&h('span.pl.am',null,x.ritmo),x.repetir>1&&h('span.pl.ci',null,`Repetir ${x.repetir}×`),x.curva&&h('span.pl.rs',null,maiuscula(x.curva[0])+' → '+maiuscula(x.curva[1]))];
  const bloco=(x,i)=>{
    const t=h('textarea',{value:x.linhas.join('\n'),rows:Math.max(1,x.linhas.length),spellcheck:false,'aria-label':'Letra de '+(x.nome||'início'),oninput:()=>{x.linhas=t.value.split('\n');t.rows=x.linhas.length;grava()},placeholder:'Escreva a letra desta seção'});
    const e=h('div.bl',{class:i===blocoSel?'on':'',onclick:()=>{if(blocoSel===i)return;blocoSel=i;lista.querySelectorAll('.bl').forEach((y,j)=>y.classList.toggle('on',j===i));pintaLado()}},
      h('div.c',null,h('span.alca',{draggable:true,title:'Arraste para mudar a ordem',ondragstart:ev=>{ev.dataTransfer.setData('text/of',i);ev.dataTransfer.effectAllowed='move'}},ico('alcas',36)),h('b.of-corta',null,x.nome||'Sem nome'),h('span.of-risco'),pilulas(x),h('span.vao'),h('button.m',{'aria-label':'Mais ações de '+x.nome,onclick:ev=>{ev.stopPropagation();menu(ev.currentTarget,[{nome:'Mudar nome e descrição',icone:'lapis',acao:()=>nomear(x,i)},!x.linhas.length&&{nome:'Escrever letra',icone:'texto',acao:()=>{x.linhas=[''];e.append(corpo());e.querySelector('textarea').focus()}},{nome:'Mover para cima',icone:'subir',acao:()=>troca(i,i-1)},{nome:'Mover para baixo',icone:'baixar',acao:()=>troca(i,i+1)},{nome:'Duplicar',icone:'camadas',acao:()=>{B.splice(i+1,0,structuredClone(x));blocoSel=i+1;refaz()}},'-',{nome:'Apagar seção',icone:'lixo',perigo:true,acao:()=>{B.splice(i,1);refaz();avisar('Seção apagada. Para voltar atrás, use Desfazer na letra em texto.')}}])}},ico('pontos',38))));
    const corpo=()=>h('div.tx',null,t);if(x.linhas.length)e.append(corpo());
    e.ondragover=ev=>{if(ev.dataTransfer.types.includes('text/of')){ev.preventDefault();e.classList.add('alvo')}};e.ondragleave=()=>e.classList.remove('alvo');e.ondrop=ev=>{ev.preventDefault();troca(+ev.dataTransfer.getData('text/of'),i)};
    return e};
  const lista=h('div.bls',null,B.length?B.map(bloco):h('div.of-nada',null,'A música ainda não tem seções. Comece por uma introdução ou um verso.'));
  const nova=e=>menu(e.currentTarget,SECOES.map(n=>({nome:n,icone:'mais',acao:()=>{const nome=n==='Verso'?'Verso '+(B.filter(b=>/^verso/i.test(b.nome)).length+1):n,ins=['Introdução','Solo'].includes(n);B.push({nome,repetir:1,ritmo:'',curva:null,tags:ins?['instrumental']:[],linhas:ins?[]:['']});blocoSel=B.length-1;refaz();const l=raiz.querySelector('.bls');l.scrollTop=l.scrollHeight;l.querySelector('.bl.on textarea')?.focus()}})));
  const lado=h('aside.of-painel.lado');
  const pintaLado=()=>{const x=B[blocoSel];if(!x){lado.replaceChildren(h('h2.of-h2',null,'Ajustar seção'),h('p.dica',null,'Escolha uma seção para ajustar repetição, ritmo e intensidade.'));return}
    const n=h('b',null,String(x.repetir)),rep=d=>{x.repetir=Math.max(1,Math.min(8,x.repetir+d));grava();muda()},r=h('select.of-pilula',{'aria-label':'Ritmo',onchange:()=>{x.ritmo=r.value==='Automático'?'':r.value;grava();muda()}},[...new Set([...RITMOS,x.ritmo].filter(Boolean))].map(o=>h('option',null,o)));r.value=x.ritmo||'Automático';
    const muda=()=>{n.textContent=x.repetir;const c=lista.children[blocoSel].querySelector('.c');c.querySelectorAll('.pl').forEach(p=>p.remove());c.querySelector('.of-risco').after(...pilulas(x).filter(Boolean))};
    const rot=[h('span'),h('span')],pr=()=>{const c=x.curva||['médio','médio'];rot.forEach((s,i)=>s.textContent=maiuscula(c[i]))};pr();
    const g=curva([[0,altura[x.curva?.[0]||'médio']],[1,altura[x.curva?.[1]||'médio']]],{alto:150,prende:v=>altura[nivelDe(v)],aoMudar:p=>{const c=p.map(q=>nivelDe(q[1]));x.curva=c[0]==='médio'&&c[1]==='médio'?null:c;pr();grava();muda()}});
    lado.replaceChildren(h('h2.of-h2.of-corta',null,'Ajustar '+(x.nome||'seção').toLocaleLowerCase('pt')),h('div.lin',null,'Repetição',h('div.passo',null,h('button',{'aria-label':'Repetir menos',onclick:()=>rep(-1)},ico('menos',26,2.6)),n,h('button',{'aria-label':'Repetir mais',onclick:()=>rep(1)},ico('mais',26,2.6)))),h('div.lin',null,'Ritmo',r),h('div.int',null,'Intensidade',g,h('div.pontas',null,rot)),h('button.of-b1',{onclick:tentar(()=>ouvirSecao(blocoSel))},ico('tocar',38),'Ouvir trecho'))};
  pintaLado();
  raiz.replaceChildren(h('div.mu.pl0',null,cabeca(fimCompor(true),true),abasCompor(true),h('div.mu-corpo.blocos',null,h('section.of-painel.esq',null,lista,h('div.pe',null,h('button.nova',{onclick:nova},ico('mais',28,2.2),'Adicionar seção'),h('button.nova.txt',{title:'Ver a mesma letra como texto',onclick:()=>ir('letra')},ico('texto',28),'Texto'))),lado)));
}
/* curva de intensidade: pontos que sobem e descem */
function curva(pts,{alto=120,prende=v=>v,aoMudar,passos=4,limpa}={}){
  const NS='http://www.w3.org/2000/svg',s=document.createElementNS(NS,'svg');s.setAttribute('viewBox','0 0 1000 100');s.setAttribute('preserveAspectRatio','none');
  const c=h('div.mu-curva',{style:`height:${alto}px`},s),bolas=pts.map((p,i)=>h('button',{role:'slider','aria-label':'Intensidade, ponto '+(i+1),'aria-valuemin':0,'aria-valuemax':100}));c.append(...bolas);
  const y=v=>96-v*92,desenha=()=>{let d=`M0 ${y(pts[0][1])}`;for(let i=1;i<pts.length;i++){const [a,b]=[pts[i-1],pts[i]],m=(a[0]+b[0])*500;d+=`C${m} ${y(a[1])} ${m} ${y(b[1])} ${b[0]*1000} ${y(b[1])}`}
    s.innerHTML=`<defs><linearGradient id="mu-gr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#00fae1" stop-opacity=".45"/><stop offset="1" stop-color="#00fae1" stop-opacity=".16"/></linearGradient></defs><path d="${d}V100H0z" fill="url(#mu-gr)"/><path d="${d}" fill="none" stroke="#00fae1" stroke-width="4" vector-effect="non-scaling-stroke"/>`;
    bolas.forEach((b,i)=>{b.style.left=pts[i][0]*100+'%';b.style.top=y(pts[i][1])+'%';b.setAttribute('aria-valuenow',Math.round(pts[i][1]*100))})};
  bolas.forEach((b,i)=>{const por=v=>{pts[i][1]=Math.max(0,Math.min(1,v));desenha()};
    b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);b.onpointermove=m=>{const r=c.getBoundingClientRect();por((96-(m.clientY-r.top)/r.height*100)/92)}};
    b.onpointerup=()=>{b.onpointermove=null;por(prende(pts[i][1]));aoMudar?.(pts)};b.onkeydown=e=>{const d={ArrowUp:1,ArrowDown:-1}[e.key];if(d){e.preventDefault();por(prende(pts[i][1]+d*(prende(.5)===.5?.05:.34)));aoMudar?.(pts)}}});
  c.por=(i,v)=>{pts[i][1]=v;desenha()};c.pts=pts;desenha();return c;
}

/* ---------- 13: estilos e vozes */
let batidas=[];
async function telaEstilos(){
  const v=P.voz;if(!biblio)await sonsDaBiblioteca().catch(()=>{biblio={vozes:[],trabalhos:[],imagens:[]}});
  const mistura=h('div.mist'),sug=h('div.sug'),campo=h('input',{type:'search',placeholder:'Buscar ou escrever um estilo','aria-label':'Estilo',list:'mu-est',onkeydown:e=>{if(e.key==='Enter')por(campo.value)}});
  const equilibra=(fixo)=>{const o=P.estilos.filter(x=>x!==fixo),resta=100-(fixo?.peso||0),soma=o.reduce((a,x)=>a+x.peso,0);let falta=resta;o.forEach((x,i)=>{x.peso=i===o.length-1?falta:Math.round(soma?x.peso/soma*resta:resta/o.length);falta-=x.peso})};
  const por=n=>{n=n.trim().slice(0,80);if(!n)return;if(P.estilos.length>=6){avisar('Misture no máximo seis estilos.');return}if(P.estilos.some(x=>x.nome.toLowerCase()===n.toLowerCase())){campo.value='';return}const x={nome:n,peso:P.estilos.length?Math.round(100/(P.estilos.length+1)):100};P.estilos.push(x);equilibra(x);campo.value='';mudou();pinta();sugerir()};
  const pinta=()=>{const lin=P.estilos.map(x=>{const n=h('span.pct',null,x.peso+'%'),b=barra(x.peso/100,p=>{if(P.estilos.length<2){b.valor(1);return}x.peso=Math.round(p*100);equilibra(x);mudou();lin.forEach(l=>l.at())},'Peso de '+x.nome);const l=h('div.es',null,h('b.of-corta',null,x.nome),b,n,h('button.tira',{'aria-label':'Tirar '+x.nome,onclick:()=>{P.estilos=P.estilos.filter(y=>y!==x);equilibra();mudou();pinta();sugerir()}},ico('x',20,2.4)));l.at=()=>{n.textContent=x.peso+'%';b.valor(x.peso/100)};return l});mistura.replaceChildren(...(lin.length?lin:[h('p.dica',null,'Escreva um estilo e aperte +. Com dois ou mais, arraste para dizer quanto de cada um.')]))};
  const PADRAO=['Samba','Jazz','Pop acústico','MPB','Bossa nova','Rock','Eletrônica','Lo-fi'];
  let pedido=0;const sugerir=async()=>{const n=++pedido,livre=l=>l.filter(x=>!P.estilos.some(e=>e.nome.toLowerCase()===x.toLowerCase())).slice(0,3),mostra=l=>sug.replaceChildren(...livre(l).map((x,i)=>h('button',{class:i===2?'rs':'',title:x,onclick:()=>por(x)},ico('mais',22,2.4),h('span.of-corta',null,x))));mostra(PADRAO);
    if(P.estilos.length){const r=await outro('/api/sugerir_estilos',{estilo:P.estilos.map(x=>x.nome).join(', '),letra:letraLimpa(P.letra).slice(0,2000)}).catch(()=>null);const l=(r?.estilos||[]).map(x=>typeof x==='string'?x:x.nome||x.estilo||'').map(x=>x.split(',')[0].trim()).filter(x=>x&&x.length<30);if(n===pedido&&l.length)mostra([...new Set([...l.map(maiuscula),...PADRAO])])}};
  const bpm=h('select.of-pilula',{'aria-label':'Andamento',onchange:()=>{P.bpm=+bpm.value;mudou()}});const pintaBpm=()=>{bpm.replaceChildren(h('option',{value:0},'Automático'),...[...new Set([60,70,80,90,96,100,110,120,128,140,150,160,174,P.bpm].filter(Boolean))].sort((a,b)=>a-b).map(x=>h('option',{value:x},x+' BPM')));bpm.value=P.bpm};pintaBpm();
  const bater=h('button.of-b1',{title:'Toque no botão no ritmo da música, quatro vezes ou mais',onclick:()=>{const t=performance.now();if(batidas.length&&t-batidas.at(-1)>2500)batidas=[];batidas.push(t);batidas=batidas.slice(-8);if(batidas.length<4){bater.lastChild.textContent='Mais '+(4-batidas.length);return}const d=batidas.slice(1).map((x,i)=>x-batidas[i]).sort((a,b)=>a-b),m=Math.round(60000/d[d.length>>1]);bater.lastChild.textContent='Bater ritmo';if(m>=30&&m<=300){P.bpm=m;mudou();pintaBpm()}}},ico('caixa',42),h('span',null,'Bater ritmo'));
  const lado=h('section.of-painel.vz'),nVozes=()=>v.genero==='dueto'?2:1;
  const pintaVoz=()=>{
    const cartao=i=>{const x=biblio.vozes.find(y=>y.id===v.ids[i]),a=x?.amostras[0],s=h('button.qual',{'aria-haspopup':'listbox','aria-label':'Escolher a voz '+(i+1),onclick:()=>escolheVoz(i)},h('span.of-corta',null,h('b',null,x?.nome||'Escolher voz'),x?.etiquetas[1]||x?.etiquetas[0]?' • '+(x.etiquetas[1]||x.etiquetas[0]):''),ico('baixo',26,2.4));return h('div.vzc',null,capa({nome:x?.nome||'voz '+i,capa:x?.capa},'',''),botaoTocar(a&&{url:a.url,nome:x.nome,capa:x.capa},47),h('span.of-risco'),s)};
    const dist=h('select.of-pilula',{'aria-label':'Distribuição',onchange:()=>{v.dist=dist.value;mudou()}},[['alternar','Alternar versos e unir no refrão'],['secoes','Uma voz por seção'],['juntas','As duas sempre juntas']].map(([k,n])=>h('option',{value:k},n)));dist.value=v.dist;
    lado.replaceChildren(h('div.t',null,ico('mic',46),h('h2.of-h2',null,'Vozes'),seg([['auto','Automático'],['biblioteca','Da biblioteca']],v.fonte,x=>{v.fonte=x;mudou();pintaVoz();if(x==='biblioteca')avisar('A voz escolhida orienta o timbre da música. Ela não sai idêntica: a cópia fiel é a clonagem, na área de voz.')},'','De onde vem a voz')),
      seg([['feminina','Feminina'],['masculina','Masculina'],['dueto','Dueto']],v.genero,x=>{v.genero=v.genero===x?'':x;mudou();pintaVoz()},'larga','Tipo de voz'),
      h('div.cts',null,v.fonte==='biblioteca'?Array.from({length:nVozes()},(_,i)=>cartao(i)):h('p.dica',null,v.genero?'O motor escolhe '+(v.genero==='dueto'?'as duas vozes':'a voz '+v.genero)+' que combina com o estilo.':'O motor escolhe a voz que combina com o estilo.')),
      h('div.dis',{class:v.genero==='dueto'?'':'fora'},h('b',null,'Distribuição'),dist),
      h('button.of-b1',{disabled:v.fonte!=='biblioteca',onclick:tentar(async()=>{const u=v.ids.slice(0,nVozes()).map(id=>biblio.vozes.find(x=>x.id===id)?.amostras[0]?.url).filter(Boolean);if(!u.length)throw Error('Escolha uma voz que tenha amostra.');const r=await pedir('musica/dueto',{vozes:u,distribuicao:v.dist});window.OF.tocarItem({url:r.url,nome:nVozes()>1?'Escuta do dueto':'Escuta da voz'})})},ico('tocar',42),nVozes()>1?'Ouvir dueto':'Ouvir voz'))};
  const escolheVoz=i=>{const b=h('input',{type:'text',placeholder:'Buscar voz'}),area=h('div.mu-abrir'),ver=()=>area.replaceChildren(...biblio.vozes.filter(x=>x.nome.toLowerCase().includes(b.value.toLowerCase())).slice(0,200).map(x=>h('button',{onclick:()=>{v.ids[i]=x.id;mudou();d.close();pintaVoz()}},capa(x),h('b.of-corta',null,x.nome),h('span',null,x.etiquetas.slice(0,2).join(' • ')))));b.oninput=ver;const d=dialogo('Escolher voz',biblio.vozes.length?h('label.of-linha',null,b):h('p',null,'A biblioteca ainda não tem vozes. Crie uma em Biblioteca, Vozes.'),area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')));ver()};
  pinta();sugerir();pintaVoz();
  raiz.replaceChildren(h('div.mu.pl0',null,cabeca(fimCompor(true),true),abasCompor(true),h('div.mu-corpo.estilos',null,h('section.of-painel.mi',null,h('div.t',null,ico('ajustes',44),h('h2.of-h2',null,'Mistura de estilos')),h('div.bus',null,h('label.of-busca',null,ico('busca',32,2),campo),h('button.of-b1.qd',{'aria-label':'Adicionar estilo',onclick:()=>por(campo.value)},ico('mais',34,3))),h('datalist',{id:'mu-est'},[...PADRAO,'Sertanejo','Forró','Funk','Trap','Hip-hop','Metal','Post-hardcore','Folk','Reggae','Pagode','Gospel','Clássica','Ambient'].map(x=>h('option',{value:x}))),mistura,h('div.sg',null,h('b',null,'Sugestões'),sug),h('div.and',null,h('b',null,'Andamento'),bpm,h('span.of-risco'),bater)),lado)));
}

/* ---------- 14: referências por seção */
let refSel=0,recorte=null;
function telaRefs(){
  const B=lerBlocos(P.letra),ks=chaves(B);if(!ks.length)ks.push('Música inteira');refSel=Math.max(0,Math.min(refSel,ks.length-1));const k=ks[refSel];
  if(!recorte||recorte.k!==k||recorte.p!==P)recorte={p:P,k,...(P.refs[k]||{soRitmo:true})};const r=recorte;
  const lado=h('section.of-painel.rec');
  const cartao=(n,i)=>{const x=P.refs[n];return h('div.sc',{class:i===refSel?'on':'',role:'button',tabIndex:0,onclick:()=>{refSel=i;recorte=null;ir('refs')},onkeydown:e=>{if(e.key==='Enter')e.currentTarget.click()}},ico('alcas',34),capa({nome:x?.nome||n,capa:x?.capa}),h('div',null,h('b.of-corta',null,n),h('span.of-corta',null,x?`${x.nome} • ${tempo(x.inicio,true)} – ${tempo(x.fim,true)}`:'Sem referência')),h('button.m',{'aria-label':'Ações de '+n,onclick:e=>{e.stopPropagation();menu(e.currentTarget,[x&&{nome:'Ouvir a referência',icone:'tocar',acao:()=>tocarTrecho(x,x.inicio,x.fim)},x&&{nome:'Tirar a referência',icone:'lixo',perigo:true,acao:()=>{delete P.refs[n];recorte=null;mudou();ir('refs')}},!x&&{nome:'Escolher referência',icone:'pasta',acao:()=>{refSel=i;recorte=null;ir('refs').then(daBiblioteca)}}])}},ico('lista',34)))};
  const usar=x=>{Object.assign(r,{url:x.url,nome:x.nome,capa:x.capa,inicio:0,fim:0,dur:0});pinta()};
  const importar=()=>escolherArquivos('audio/*,video/*,*',false,tentar(async([f])=>{avisar('Copiando '+f.name+'…');const c=new FormData();c.append('arquivo',f);const j=await pedir('entrada',c),x=j.itens?.at(-1)||j.adicionados?.[0]||(await pedir('entrada')).itens.at(-1);if(!x)throw Error('Não consegui ler este arquivo.');usar({...x,nome:f.name.replace(/\.[^.]+$/,'')})}));
  async function daBiblioteca(){const b=await sonsDaBiblioteca(),q=h('input',{type:'text',placeholder:'Buscar música'}),area=h('div.mu-abrir');const m=await pedir('mineracao').catch(()=>({itens:[]}));const t=[...b.trabalhos.filter(x=>x.url),...m.itens.filter(x=>x.url)],ver=()=>area.replaceChildren(...t.filter(x=>x.nome.toLowerCase().includes(q.value.toLowerCase())).slice(0,150).map(x=>h('button',{onclick:()=>{usar({...x,nome:x.nome.replace(/\.(mp3|wav|flac|m4a|ogg)$/i,'')});d.close()}},capa(x),h('b.of-corta',null,x.nome),h('span',null,x.tipo||'Importada'))));q.oninput=ver;const d=dialogo('Escolher referência',t.length?h('label.of-linha',null,q):h('p',null,'Ainda não há músicas para usar. Importe um áudio.'),area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')));ver()}
  function pinta(){
    const cab=h('div.t',null,ico('tesoura',44),h('h2.of-h2',null,'Recortar referência'),h('button.of-b2',{onclick:importar},ico('subir',32),'Importar áudio'),h('button.of-b2',{onclick:tentar(daBiblioteca)},ico('pasta',32),'Biblioteca'));
    if(!r.url){lado.replaceChildren(cab,h('div.of-nada.vazio',null,'Escolha uma música para servir de inspiração em "'+k+'". Vale áudio ou vídeo, em qualquer formato. O ORFEU segue o clima e o ritmo do recorte, sem copiar a gravação.'));return}
    const ini=campoTempo(r.inicio,'Início',v=>por(v,r.fim)),fim=campoTempo(r.fim,'Fim',v=>por(r.inicio,v)),dur=h('output.mu-t'),jan=h('div.jan',null,h('i.a',{tabIndex:0,role:'slider','aria-label':'Início do recorte'}),h('i.b',{tabIndex:0,role:'slider','aria-label':'Fim do recorte'})),sob=onda(r.url,{n:220,cor:'#00e5d4',grosso:.62}),ondas=h('div.on',null,onda(r.url,{n:220,cor:'#8c9499',grosso:.62,aoLer:d=>{r.dur=d;if(!(r.fim>r.inicio)){r.inicio=Math.min(d*.2,42);r.fim=Math.min(d,r.inicio+24)}por(r.inicio,r.fim)}}),h('div.sob',null,sob),jan);
    const por=(a,b)=>{const D=r.dur||r.fim||1;a=Math.max(0,Math.min(a,D-1));b=Math.min(D,Math.max(a+1,Math.min(b,a+60)));r.inicio=a;r.fim=b;ini.por(a);fim.por(b);dur.textContent=tempo(b-a,true);const x=a/D*100,y=100-b/D*100;jan.style.left=x+'%';jan.style.right=y+'%';ondas.querySelector('.sob').style.clipPath=`inset(0 ${y}% 0 ${x}%)`};
    const puxar=(e,modo)=>{e.preventDefault();e.stopPropagation();const R=ondas.getBoundingClientRect(),x0=e.clientX,a=r.inicio,b=r.fim;ondas.setPointerCapture(e.pointerId);ondas.onpointermove=m=>{const d=(m.clientX-x0)/R.width*(r.dur||1);if(modo==='a')por(Math.max(b-60,Math.min(a+d,b-1)),b);else if(modo==='b')por(a,b+d);else{const s=Math.max(0,Math.min(a+d,(r.dur||1)-(b-a)));por(s,s+b-a)}};ondas.onpointerup=()=>ondas.onpointermove=ondas.onpointerup=null};
    jan.children[0].onpointerdown=e=>puxar(e,'a');jan.children[1].onpointerdown=e=>puxar(e,'b');jan.onpointerdown=e=>puxar(e,'m');jan.onkeydown=e=>{const d={ArrowLeft:-1,ArrowRight:1}[e.key];if(!d)return;e.preventDefault();e.target===jan.children[0]?por(Math.min(r.inicio+d,r.fim-1),r.fim):por(r.inicio,r.fim+d)};
    por(r.inicio,r.fim);
    lado.replaceChildren(cab,h('div.nm',null,ico('arqSom',48),h('b.of-corta',null,r.nome)),ondas,h('div.tp',null,h('label',null,'Início',ini),h('span.of-risco'),h('label',null,'Fim',fim),h('span.of-risco'),h('label',null,'Duração',dur)),marcar('Usar só o ritmo e manter minha letra',r.soRitmo!==false,v=>{r.soRitmo=v}),
      h('div.dois',null,h('button.of-b2',{onclick:()=>tocarTrecho(r,r.inicio,r.fim)},ico('tocar',38),'Ouvir recorte'),h('button.of-b1',{onclick:()=>{const {url,nome,capa,inicio,fim,soRitmo}=r;P.refs[k]={url,nome,capa,inicio,fim,soRitmo:soRitmo!==false};mudou();avisar('Referência guardada em '+k+'. Ela vale na próxima prévia.');ir('refs')}},ico('certo',38,2.6),h('span.of-corta',null,'Aplicar '+aoNome(k)))))}
  pinta();
  raiz.replaceChildren(h('div.mu.pl0',null,cabeca(fimCompor(true),true),abasCompor(true),h('div.mu-corpo.refer',null,h('section.of-painel.ss',null,h('div.t',null,ico('camadas',44),h('h2.of-h2',null,'Seções da música')),h('div.rl',null,ks.map(cartao)),h('div.pe',null,h('button.nova.rx',{onclick:e=>menu(e.currentTarget,SECOES.map(n=>({nome:n,icone:'mais',acao:()=>{const b=lerBlocos(P.letra);b.push({nome:n==='Verso'?'Verso '+(b.filter(x=>/^verso/i.test(x.nome)).length+1):n,repetir:1,ritmo:'',curva:null,tags:[],linhas:[]});mudarLetra(escreverBlocos(b));refSel=b.length-1;recorte=null;ir('refs')}})))},ico('mais',28,2.2),'Adicionar seção'))),lado)));
}

/* ---------- tocar um trecho, uma vez ou em laço */
let laco=null;
function pararLaco(){if(laco){au().removeEventListener('timeupdate',laco.fn);laco=null}raiz?.querySelectorAll('.laco.on').forEach(b=>b.classList.remove('on'))}
function irPara(v,s,{tocar=true,nome}={}){
  const a=au(),x={url:v.url,nome:nome||(P.versoes.includes(v)?P.titulo+' • '+v.nome:v.nome||P.titulo),capa:v.capa||P.capa},st=window.__ORFEU.mediaState();
  const pula=()=>{a.currentTime=s};
  if(st.url!==v.url){if(!tocar)return;a.addEventListener('loadedmetadata',pula,{once:true});window.OF.tocarItem(x)}else{pula();if(tocar&&st.paused)window.OF.tocarItem(x)}
}
function tocarTrecho(v,de,ate,repete){pararLaco();irPara(v,de);const l=laco={fn:()=>{const a=au();if(laco!==l||window.__ORFEU.mediaState().url!==v.url){au().removeEventListener('timeupdate',l.fn);return}if(a.currentTime>=ate){if(repete)a.currentTime=de;else{a.pause();pararLaco()}}}};setTimeout(()=>{if(laco===l)au().addEventListener('timeupdate',l.fn)},350)}

/* ---------- onde fica cada seção e cada linha da versão */
async function duracaoDe(v){if(!v.duracao){v.duracao=(await pedir('onda?n=96&url='+encodeURIComponent(v.url))).duracao;mudou()}return v.duracao}
async function secoesDa(v){
  if(v.secoes?.length)return v.secoes;
  const D=await duracaoDe(v),b=lerBlocos(v.letra||''),ks=chaves(b);if(!b.length)return [{nome:'Música inteira',inicio:0,fim:D,estimada:true}];
  if(b.every(x=>x.fim>x.ini)&&b.at(-1).fim<=D+2){v.secoes=b.map((x,i)=>({nome:ks[i],inicio:x.ini,fim:Math.min(D,x.fim)}));return v.secoes}
  if(v.linhas?.length){       // a seção começa na primeira linha cantada dela
    let n=0;const s=b.map((x,i)=>{const q=x.linhas.filter(l=>semMarcas(l)).length*x.repetir,l=v.linhas.slice(n,n+q);n+=q;return {nome:ks[i],inicio:l[0]?.inicio,fim:l.at(-1)?.fim}});
    if(n===v.linhas.length){let ate=D;for(let i=s.length-1;i>=0;i--){s[i].inicio=s[i].inicio??Math.max(i?s[i-1]?.fim??0:0,0);s[i].fim=ate;if(i===0)s[i].inicio=0;ate=s[i].inicio}if(s.every(x=>x.fim>x.inicio))return v.secoes=s}
  }
  const p=b.map(x=>Math.max(2,x.linhas.filter(l=>semMarcas(l)).length)*x.repetir),t=p.reduce((a,x)=>a+x,0);let u=0;return b.map((x,i)=>({nome:ks[i],inicio:u,fim:u+=p[i]/t*D,estimada:true}));
}
const letraCantada=v=>lerBlocos(v.letra||'').flatMap(x=>{const l=x.linhas.map(y=>semAspas(semMarcas(y))).filter(Boolean);return Array.from({length:x.repetir},()=>l).flat()}).join('\n');
async function linhasDa(v,progresso){
  if(v.linhas)return v.linhas;let r=await pedir('musica/linhas',{url:v.url,letra:letraCantada(v)});
  while(r.job){await new Promise(k=>setTimeout(k,1500));const j=await outro('/api/fila/status?id='+r.job).catch(e=>({estado:'erro',erro:e.message}));if(j.estado==='ok')r=j.resultado;else if(['erro','cancelado'].includes(j.estado))throw Error(j.erro||'Não consegui achar a letra no áudio.');else progresso?.(j.mensagem)}
  v.linhas=r.linhas;v.secoes=v.secoes?.some(x=>!x.estimada)?v.secoes:null;mudou();return v.linhas;
}

/* ---------- 15: comparar versões */
let par=[0,1],igualar=true;const volumes=new Map();let trechoSel=0;
async function volumeDe(url){if(!volumes.has(url)){const c=new OfflineAudioContext(1,1,44100),y=(await c.decodeAudioData(await (await fetch(url)).arrayBuffer())).getChannelData(0);let s=0;for(let i=0;i<y.length;i+=11)s+=y[i]*y[i];volumes.set(url,Math.sqrt(s/(y.length/11))||1e-4)}return volumes.get(url)}
function acompanha(fn){const a=au(),f=()=>{if(!fn.el.isConnected){a.removeEventListener('timeupdate',f);a.removeEventListener('seeked',f);return}fn()};a.addEventListener('timeupdate',f);a.addEventListener('seeked',f);fn()}
async function telaVersoes(){
  const V=P.versoes;if(!V[P.ativa])P.ativa=0;if(!V[par[0]])par[0]=0;if(!V[par[1]]||par[1]===par[0])par[1]=V.findIndex((_,i)=>i!==par[0]);if(!par.includes(P.ativa))par[0]=P.ativa;
  const v0=versao(),S=await secoesDa(v0);trechoSel=Math.min(trechoSel,S.length);let base=null;
  const toca=async(v,s)=>{const a=au();if(base===null)base=a.volume;let vol=base;if(igualar&&V.length>1){const o=V[par.find(i=>V[i]!==v&&i>=0)];if(o){const [x,y]=await Promise.all([volumeDe(v.url),volumeDe(o.url)]);vol=Math.min(1,base*Math.min(x,y)/x)}}irPara(v,s);a.volume=vol};
  const cartao=(i,lil)=>{
    const v=V[i];if(!v)return h('div.vs.vazia',null,h('p',null,'Gere outra versão para comparar as duas lado a lado.'));
    const on=i===P.ativa,q=h('span'),risca=h('div.agora'),area=h('div.on',{onclick:e=>{const r=area.getBoundingClientRect();toca(v,(e.clientX-r.left)/r.width*(v.duracao||0))}},onda(v.url,{n:260,cor:lil?'#d58cff':'#00f0dc',grosso:.7,aoLer:d=>{v.duracao=d;q.textContent=' • '+tempo(d,true)}}),risca);
    const pos=()=>{const s=window.__ORFEU.mediaState();risca.style.display=V.some(x=>x.url===s.url)&&v.duracao?'':'none';risca.style.left=Math.min(100,(s.currentTime||0)/(v.duracao||1)*100)+'%'};pos.el=risca;setTimeout(()=>acompanha(pos));
    const escolhe=()=>{P.ativa=i;mudou();ir('versoes')};
    return h('div.vs',{class:(lil?'lil':'')+(on?' on':'')},h('button.rd',{role:'radio','aria-checked':on,'aria-label':'Usar '+v.nome,class:on?'on':'',onclick:escolhe}),h('span.of-risco'),h('div.vt',null,h('button.nv',{'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget,[...V.length>2?V.map((x,j)=>j!==i&&{nome:'Mostrar '+x.nome,icone:'troca',acao:()=>{par[lil?1:0]=j;if(par[0]===par[1])par[lil?0:1]=i;P.ativa=par.includes(P.ativa)?P.ativa:par[0];ir('versoes')}}):[],V.length>2&&'-',{nome:'Descrever esta versão',icone:'lapis',acao:()=>descrever(v)},{nome:'Baixar o áudio',icone:'baixar',acao:()=>{const a=h('a',{href:v.url,download:P.titulo+', '+v.nome+(v.url.match(/\.\w+$/)||[''])[0]});document.body.append(a);a.click();a.remove()}},{nome:'Tirar desta música',icone:'lixo',perigo:true,acao:tentar(async()=>{if(!await perguntar('Tirar '+v.nome+' desta música?','O áudio continua na biblioteca.','Tirar',{perigo:true}))return;V.splice(i,1);P.ativa=0;par=[0,1];mudou();ir('versoes')})}])},v.nome,q),h('span.ds.of-corta',null,v.descr||'Sem descrição'),botaoTocar({url:v.url,nome:P.titulo+' • '+v.nome,capa:P.capa},61,()=>[],v.nome)),area)};
  const descrever=v=>{const t=h('input',{type:'text',value:v.descr||'',maxLength:80,placeholder:'Ex.: Voz rasgada • Bateria intensa'});const d=dialogo('Descrever '+v.nome.toLowerCase(),h('label.of-linha',null,t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{v.descr=t.value.trim();mudou();d.close();ir('versoes')}},'Salvar')))};
  const alterna=tentar(async()=>{const st=window.__ORFEU.mediaState(),a=V[par[0]],b=V[par[1]];if(!b){avisar('Gere outra versão para comparar.');return}const p=st.url===a.url?b:a,s=[a.url,b.url].includes(st.url)?st.currentTime:trechoSel?S[trechoSel-1].inicio:0;await toca(p,Math.min(s,(p.duracao||1e4)-.1))});
  const tr=h('select.of-campo',{'aria-label':'Trecho',onchange:tentar(async()=>{trechoSel=tr.selectedIndex;const s=S[trechoSel-1];const v=V.find(x=>x.url===window.__ORFEU.mediaState().url)||versao();await toca(v,s?s.inicio:0)})},h('option',null,'Do início'),S.map(s=>h('option',null,s.nome)));tr.selectedIndex=trechoSel;
  raiz.replaceChildren(h('div.mu.ang',null,cabeca([h('span.of-risco'),h('button.of-b1',{onclick:()=>ir('tempo')},'Editar '+versao().nome.toLowerCase().replace(/ (\w)$/,(_,x)=>' '+x.toUpperCase()))]),abasEditar(),h('div.mu-corpo.versoes',null,h('h1.of-h1',null,'Comparar versões'),cartao(par[0]),cartao(par[1],true),h('div.rod',null,h('button.of-b2',{onclick:alterna},ico('troca',42,1.9),'Alternar A/B'),h('span.of-risco'),marcar('Igualar volume',igualar,x=>{igualar=x;if(!x&&base!==null)au().volume=base}),h('span.of-risco'),h('label.tr',null,'Trecho:',tr),h('span.of-risco'),botaoGerar('Gerar outra versão','sem')))));
}

/* ---------- 16: letra no tempo */
let secSel=0,linSel=0;
const salvarVersao=tentar(async()=>{const v=versao();await salvarJa();await nomearNaBiblioteca(v.url,P.titulo+', versão '+v.nome.slice(7));avisar(v.nome+' salva em "'+P.titulo+'".')});
const fimEditar=()=>[h('span.of-risco'),h('button.of-b1',{onclick:salvarVersao},'Salvar versão')];
const moldura=(cls,...x)=>h('div.mu.ang',null,cabeca(fimEditar()),abasEditar(),h('div.mu-corpo',{class:cls},...x));
async function comLinhas(){
  const v=versao();if(v.linhas||!letraCantada(v))return v;
  const t=h('p',{role:'status'},'Achando onde cada linha é cantada. Na primeira vez pode levar alguns minutos.'),minha=tela;raiz.replaceChildren(moldura('espera',h('div.of-nada',null,t)));
  try{await linhasDa(v,m=>{t.textContent=m||t.textContent})}catch(e){if(tela!==minha)return null;v.semLinhas=e.message}
  return tela===minha&&versao()===v?v:null;
}
async function telaTempo(){
  const v=await comLinhas();if(!v)return;const D=await duracaoDe(v),S=await secoesDa(v);secSel=Math.max(0,Math.min(secSel,S.length-1));const s=S[secSel],L=(v.linhas||[]).filter(l=>l.fim>s.inicio+.05&&l.inicio<s.fim-.05);linSel=Math.max(0,Math.min(linSel,L.length-1));
  const l=L[linSel],de=Math.max(0,Math.min(L[0]?.inicio??s.inicio,l?.inicio??1e9)),janela=Math.max(6,Math.min(30,s.fim-de)),a=l&&l.inicio>de+janela-1?Math.max(0,l.inicio-1):de,b=Math.min(D,a+janela),pos=t=>(t-a)/(b-a)*100;
  const passo=(b-a)>20?2:1,marcas=[];for(let t=Math.ceil(a);t<=b;t+=passo)marcas.push(h('span',{style:`left:${pos(t)}%`},tempo(t,true)));
  const risca=h('div.agora'),trilho=h('div.on',{onclick:e=>{const r=trilho.getBoundingClientRect();irPara(v,a+(e.clientX-r.left)/r.width*(b-a))}},onda(v.url,{n:300,grosso:.62,cor:'#00f0dc',de:a,ate:b}),l&&h('div.sob',{style:`clip-path:inset(0 ${100-pos(Math.min(l.fim,b))}% 0 ${pos(l.inicio)}%)`},onda(v.url,{n:300,grosso:.62,cor:'#d58cff',de:a,ate:b})),risca);
  const anda=()=>{const st=window.__ORFEU.mediaState(),t=st.url===v.url?st.currentTime:l?.inicio??a;risca.style.display=t>=a-.01&&t<=b?'':'none';risca.style.left=pos(t)+'%'};anda.el=risca;
  const chave=l?l.inicio.toFixed(2):'s'+s.nome,nota=h('textarea',{value:v.notas?.[chave]||'',maxLength:600,placeholder:'Ex.: sustentar o último "o" e terminar mais suave.','aria-label':'Anotação',oninput:()=>{(v.notas??={})[chave]=nota.value;if(!nota.value.trim())delete v.notas[chave];mudou()}});
  const rep=h('button.of-b2.laco',{onclick:()=>{if(rep.classList.contains('on')){pararLaco();au().pause();return}tocarTrecho(v,l?.inicio??s.inicio,l?.fim??s.fim,true);rep.classList.add('on')}},ico('repetir',42,1.8),'Repetir trecho');
  const sessao=h('button.sc0',{'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget,[...S.map((x,i)=>({nome:`${x.nome}, ${tempo(x.inicio,true)}`,icone:i===secSel?'certo':'nota',acao:()=>{secSel=i;linSel=0;ir('tempo')}})),P.versoes.length>1&&'-',...P.versoes.length>1?P.versoes.map((x,i)=>({nome:x.nome,icone:x===v?'certo':'camadas',acao:()=>{P.ativa=i;linSel=0;mudou();ir('tempo')}})):[]])},h('span.of-corta',null,s.nome+' • '+v.nome),ico('baixo',24,2.6));
  raiz.replaceChildren(moldura('tempo',h('section.of-painel.li',null,h('div.regua',null,marcas),trilho),h('div.duas',null,h('section.of-painel.lil.lt',null,sessao,h('div.lis',null,L.length?L.map((x,i)=>h('button',{class:i===linSel?'on':'',onclick:()=>{linSel=i;irPara(v,x.inicio,{tocar:!au().paused});ir('tempo')}},h('span',null,tempo(x.inicio,true)),h('i'),h('b.of-corta',null,x.texto))):h('p.dica',null,v.semLinhas?'Não consegui achar a letra neste áudio: '+v.semLinhas:letraCantada(v)?'Nenhuma linha cantada nesta seção.':'Esta versão não tem letra. Abra "Compor" para escrever ou importar uma.'))),
    h('section.of-painel.an',null,h('h2.of-h1',null,ico('balao',52),'Anotação • '+tempo(l?.inicio??s.inicio,true)),nota,h('div.dois',null,rep,h('button.of-b1',{disabled:!l,onclick:()=>{palavraSel=null;ir('palavra')}},'Ajustar palavra'))))));
  acompanha(anda);
}

/* ---------- 17: uma palavra */
let palavraSel=null;
function silabas(p){      // divisão simples do português: consoante vai com a vogal seguinte; r, l e h ficam grudados
  const V='aeiouáéíóúâêôãõàü',v=c=>V.includes(c?.toLowerCase()),r=[];let i=0,at='';
  while(i<p.length){while(i<p.length&&!v(p[i]))at+=p[i++];while(i<p.length&&v(p[i])){const a=p[i-1],b=p[i];if(at&&v(a)&&a.toLowerCase()!==b.toLowerCase()&&!/[iu]/i.test(b)&&!/[ãõ]/i.test(a))break;at+=p[i++]}
    let c=i;while(c<p.length&&!v(p[c]))c++;if(c>=p.length){at+=p.slice(i);i=p.length}else{let n=c-i;const par=p.slice(c-2,c).toLowerCase(),junto=n>=2&&(/^[bcdfgptv][rl]$/.test(par)||/^[lnc]h$/.test(par)||/^[gq]u$/.test(par));const leva=n?(junto?2:1):0;at+=p.slice(i,c-leva);i=c-leva}
    if(at){r.push(at);at=''}}
  return r.filter(Boolean);
}
async function telaPalavra(){
  const v=await comLinhas();if(!v)return;const D=await duracaoDe(v),S=await secoesDa(v),s=S[Math.min(secSel,S.length-1)],L=(v.linhas||[]).filter(l=>l.fim>s.inicio+.05&&l.inicio<s.fim-.05),l=L[Math.min(linSel,L.length-1)]||v.linhas?.[0];
  if(!l){raiz.replaceChildren(moldura('espera',h('div.of-nada',null,v.semLinhas?'Não consegui achar a letra neste áudio: '+v.semLinhas:'Esta versão não tem letra cantada para ajustar.')));return}
  const ps=l.texto.split(/\s+/).filter(x=>/\p{L}/u.test(x)),peso=ps.map(x=>x.length+1),tot=peso.reduce((a,x)=>a+x,0);
  if(!palavraSel||palavraSel.l!==l||palavraSel.v!==v){const i=ps.reduce((m,x,j)=>x.length>=ps[m].length?j:m,0);palavraSel={v,l,i}}
  const W=palavraSel;if(W.feito!==W.i){W.feito=W.i;const ini=l.inicio+peso.slice(0,W.i).reduce((a,x)=>a+x,0)/tot*(l.fim-l.inicio),fim=ini+peso[W.i]/tot*(l.fim-l.inicio);W.a=ini;W.b=Math.max(fim,ini+.3);W.sil=silabas(ps[W.i].replace(/[^\p{L}-]/gu,''));W.k=W.sil.length-1;parte();W.segundos=null;W.tom=0;W.curva=[[0,1],[.29,1],[.63,1],[1,1]]}
  function parte(){const n=W.sil.map(x=>x.length),t=n.reduce((a,x)=>a+x,0),d=W.b-W.a;W.de=W.a+n.slice(0,W.k).reduce((a,x)=>a+x,0)/t*d;W.ate=Math.max(W.de+.1,W.de+n[W.k]/t*d)}
  const m=Math.max(.15,(W.b-W.a)*.12),a=Math.max(0,Math.min(W.a,W.de)-m),b=Math.min(D,Math.max(W.b,W.ate)+m),x=t=>(t-a)/(b-a)*100;
  const novo=h('input.mu-t.on',{type:'text','aria-label':'Duração nova em segundos',onfocus:()=>novo.select(),onchange:()=>{const n=parseFloat(novo.value.replace(',','.')),o=W.ate-W.de;W.segundos=Number.isFinite(n)?Math.max(o*.5,Math.min(o*3,n)):null;val()}}),velho=h('output.mu-t'),sg=n=>n.toFixed(1).replace('.',',')+' s',val=()=>{velho.textContent=sg(W.ate-W.de);novo.value=sg(W.segundos??W.ate-W.de)};
  const jan=h('div.jan',null,h('i.a',{role:'slider',tabIndex:0,'aria-label':'Início da sílaba'}),h('i.b',{role:'slider',tabIndex:0,'aria-label':'Fim da sílaba'})),sob=h('div.sob',null,onda(v.url,{n:240,grosso:.64,cor:'#d58cff',de:a,ate:b})),area=h('div.on',null,onda(v.url,{n:240,grosso:.64,cor:'#00f0dc',de:a,ate:b}),sob,jan),por=()=>{jan.style.left=x(W.de)+'%';jan.style.right=100-x(W.ate)+'%';sob.style.clipPath=`inset(0 ${100-x(W.ate)}% 0 ${x(W.de)}%)`;val()};
  [...jan.children].forEach((p,i)=>{const mexe=t=>{if(i)W.ate=Math.min(b,Math.max(W.de+.1,t));else W.de=Math.max(a,Math.min(W.ate-.1,t));W.segundos=null;por()};p.onpointerdown=e=>{e.preventDefault();p.setPointerCapture(e.pointerId);p.onpointermove=q=>{const r=area.getBoundingClientRect();mexe(a+(q.clientX-r.left)/r.width*(b-a))}};p.onpointerup=()=>p.onpointermove=null;p.onkeydown=e=>{const d={ArrowLeft:-.02,ArrowRight:.02}[e.key];if(d){e.preventDefault();mexe((i?W.ate:W.de)+d)}}});
  const cv=curva(W.curva,{alto:96,aoMudar:()=>pintaFim()}),fim=h('select.of-campo',{'aria-label':'Intensidade final',onchange:()=>{const f=+fim.value/100,c=W.curva[0][1];W.curva.forEach((p,i)=>cv.por(i,i?c+(f-c)*(1-(1-p[0])**1.6):c))}}),pintaFim=()=>{const n=Math.round(W.curva[3][1]*100);fim.replaceChildren(...[...new Set([100,80,65,50,35,20,0,n])].sort((p,q)=>q-p).map(k=>h('option',{value:k},k+'%')));fim.value=n};
  const tom=h('select.of-campo',{'aria-label':'Tom',onchange:()=>{W.tom=+tom.value}},Array.from({length:15},(_,i)=>7-i).map(n=>h('option',{value:n},n?`${n>0?'+':''}${n} ${Math.abs(n)===1?'semitom':'semitons'}`:'Original')));tom.value=W.tom;
  const pedido=()=>({url:v.url,inicio:W.de,fim:W.ate,segundos:W.segundos??W.ate-W.de,semitons:W.tom,curva:W.curva.every(p=>p[1]>.99)?null:W.curva}),muda=()=>W.segundos!==null||W.tom||W.curva.some(p=>p[1]<.99);
  const vogal=t=>(t.match(/[aeiouáéíóúâêôãõ](?=[^aeiouáéíóúâêôãõ]*$)/i)||[t])[0].toLowerCase();
  const ouvir=qual=>tentar(async e=>{const bt=e.currentTarget;bt.disabled=true;try{const r=await pedir('musica/palavra',{...pedido(),previa:true});window.OF.tocarItem({url:qual?r.url:r.antes,nome:(qual?'Prévia: ':'Original: ')+ps[W.i],capa:P.capa})}finally{bt.disabled=false}});
  const aplicar=tentar(async e=>{if(!muda())throw Error('Mude a duração, o tom ou a intensidade primeiro.');const bt=e.currentTarget;bt.disabled=true;try{const nome=P.titulo+', versão '+letraDe(P.versoes.length),r=await pedir('musica/palavra',{...pedido(),nome,letra:v.letra});derivar(v,r,W.ate,r.muda,v.descr?v.descr+' • palavra ajustada':'Palavra ajustada');palavraSel=null;avisar('Pronto. A mudança está em '+versao().nome+'; '+v.nome+' continua como era.');ir('tempo')}finally{if(bt.isConnected)bt.disabled=false}});
  const lin=(i,n,...c)=>h('div.aj',null,ico(i,40),h('b',null,n),h('span.vao'),...c);
  raiz.replaceChildren(moldura('palavra',h('section.of-painel.lil.pa',null,h('h2.of-h1',null,ico('balao',52),'Ajustar palavra • '+tempo(W.a,true)),h('button.gr',{'aria-haspopup':'menu',title:'Escolher outra palavra desta linha',onclick:e=>menu(e.currentTarget,ps.map((p,i)=>({nome:p,icone:i===W.i?'certo':'texto',acao:()=>{W.i=i;ir('palavra')}})))},h('span.of-corta',{title:ps[W.i]},encurta(ps[W.i].replace(/[^\p{L}-]/gu,''))),ps.length>1&&ico('baixo',34,2.6)),
     h('div.sil',null,W.sil.map((t,i)=>h('button',{title:t,style:`flex:${Math.max(2,Math.min(6,t.length))}`,class:i===W.k?'on':'','aria-pressed':i===W.k,onclick:()=>{W.k=i;parte();W.segundos=null;ir('palavra')}},encurta(t)))),area,h('p.leg',null,`Arraste as bordas até pegar o "${vogal(W.sil[W.k]||'')}"`),h('div.cv',null,h('span',null,'Forte'),cv,h('span',null,'Suave'))),
    h('section.of-painel.vo',null,h('h2.of-h1',null,ico('ajustes',52),'Ajustes da vogal'),lin('relogio','Duração',velho,ico('setaD',32),novo),lin('nota','Tom',tom),lin('barras','Intensidade final',fim),h('div.dois',null,h('button.of-b2',{onclick:ouvir(false)},ico('tocar',38),'Original'),h('button.of-b2',{onclick:ouvir(true)},ico('tocar',38),'Prévia')),h('button.of-b1.ap',{onclick:aplicar},'Aplicar à palavra'))));
  pintaFim();por();
}
/* versão nova a partir de uma edição: tudo que vem depois do ponto anda junto */
function derivar(v,r,ponto,muda,descr,desloca=true){
  const t=x=>desloca&&x>=ponto-.02?x+muda:x,D=r.duracao||(v.duracao||0)+(desloca?muda:0);
  const n=acrescentar(P,{url:r.url,letra:v.letra,bpm:v.bpm,descr,duracao:D,linhas:v.linhas?.map(l=>({...l,inicio:t(l.inicio),fim:t(l.fim)})),secoes:v.secoes?.map(s=>({...s,inicio:s.inicio>=ponto-.02?t(s.inicio):s.inicio,fim:t(s.fim)})),notas:{}});
  for(const [k,x] of Object.entries(v.notas||{}))n.notas[k.startsWith('s')?k:t(+k).toFixed(2)]=x;
  P.ativa=P.versoes.length-1;par=[P.versoes.indexOf(v),P.ativa];mudou();return n;
}

/* ---------- 18 e 18a: duração */
let dur={inteira:false,sec:null,como:'instrumental',mais:30,andamento:true,desloca:true};
async function telaDuracao(){
  const v=versao(),D=await duracaoDe(v),S=await secoesDa(v),X=dur;if(X.v!==v||X.sec===null||X.sec>=S.length){X.v=v;X.previa=null;X.sec=Math.max(0,S.findIndex(s=>/ponte|instrumental|solo/i.test(s.nome)))}
  const s=X.inteira?{nome:'Música inteira',inicio:0,fim:D}:S[X.sec],o=s.fim-s.inicio,ia=X.como==='ia',de=s.inicio,ate=s.fim;
  const rotulo=h('span.mais',null,`+${X.mais} s`),largo=o/(o+X.mais)*100,novoTotal=D+(X.desloca||ia||X.inteira?X.mais:0);
  const pinta=()=>ir('duracao'),radio=(n,on,f)=>h('button.rad',{role:'radio','aria-checked':on,class:on?'on':'',onclick:f},h('i'),n);
  const corpo=()=>({url:v.url,inicio:de,fim:ate,acrescentar:X.mais,andamento:X.andamento,deslocar:X.desloca||X.inteira,bpm:v.bpm||0});
  const ouvir=tentar(async e=>{const b=e.currentTarget;if(ia){avisar('A continuação é criada pelo motor. Aplique para ouvir; a versão atual não muda.');return}b.disabled=true;try{const r=await pedir('musica/ampliar',{...corpo(),previa:true});window.OF.tocarItem({url:r.url,nome:'Transição de '+s.nome,capa:P.capa})}finally{b.disabled=false}});
  const aplicar=tentar(async e=>{
    const b=e.currentTarget,p=P;b.disabled=true;const t=b.lastChild.textContent;b.lastChild.textContent='Aplicando…';
    try{const nome=P.titulo+', versão '+letraDe(P.versoes.length);let r,mais=X.mais;
      if(ia){if(!await motorLigado())return;r=await outro('/api/musica/estender',{url:v.url,lado:'fim',segundos:Math.max(5,Math.min(60,X.mais)),estilo:estiloDoMotor()||'instrumental',letra:'[Instrumental]'});r.duracao=r.duracao_s;mais=r.duracao_s-D;await nomearNaBiblioteca(r.url,nome).catch(()=>{})}
      else{r=await pedir('musica/ampliar',{...corpo(),nome,letra:v.letra});mais=r.acrescentou}
      if(P!==p)return;derivar(v,r,ate,mais,(X.inteira?'Música':s.nome)+' com mais '+Math.round(mais)+' s',ia||X.desloca||X.inteira);avisar('Pronto: '+versao().nome+' tem '+tempo(versao().duracao,true)+'. '+v.nome+' continua como era.');ir('versoes');
    }finally{if(b.isConnected){b.disabled=false;b.lastChild.textContent=t}}});
  const como=h('select.of-campo',{'aria-label':'Como ampliar',onchange:()=>{X.como=como.value;if(X.como==='ia')X.inteira=true;pinta()}},h('option',{value:'instrumental'},X.inteira?'Repetir o trecho':'Estender instrumental'),h('option',{value:'ia'},'Continuar com a IA no final'));como.value=X.como;
  const mais=campoTempo(X.mais,'Acrescentar',n=>{X.mais=Math.round(n);pinta()},{min:ia?5:1,max:ia?60:180}),passo=d=>{X.mais=Math.max(ia?5:1,Math.min(ia?60:180,X.mais+d));pinta()};
  const trilho=(n,seg,cls,...x)=>h('div.tl',{class:cls},h('span.et',null,n+' • '+tempo(seg,true)),...x);
  raiz.replaceChildren(h('div.mu.ang',null,cabeca([h('span.of-risco'),h('button.of-b2.sv',{onclick:salvarVersao},ico('disquete',32),'Salvar'),h('button.of-b1',{onclick:()=>window.irPara('telaEstudio')},'Abrir no estúdio',ico('setaD',30,2.2))]),abasEditar(),h('div.mu-corpo.duracao',null,
   h('section.of-painel.lil.du',null,h('h2.of-h1',null,ico('ajustes',52),'Ajustar duração'),h('div.rds',{role:'radiogroup'},radio('Música inteira',X.inteira,()=>{X.inteira=true;pinta()}),radio('Seção selecionada',!X.inteira,()=>{X.inteira=false;if(ia)X.como='instrumental';pinta()})),h('hr'),
     h('button.qs',{disabled:X.inteira,'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget,S.map((x,i)=>({nome:`${x.nome}, ${tempo(x.inicio,true)} – ${tempo(x.fim,true)}`,icone:i===X.sec?'certo':'nota',acao:()=>{X.sec=i;pinta()}})))},h('span.of-corta',null,`${s.nome} • ${tempo(de,true)} – ${tempo(ate,true)}`),!X.inteira&&ico('baixo',28,2.6)),
     trilho('Original',o,'',h('div.regra',{style:`width:${largo}%`},h('div.on',{onclick:()=>tocarTrecho(v,de,ate)},onda(v.url,{n:Math.max(40,Math.round(2.2*largo)),grosso:.62,cor:'#00f0dc',de,ate})),h('u'))),
     trilho('Prévia',o+X.mais,'lil',h('div.regra',{style:'width:100%'},h('div.on',{style:`grid-template-columns:${largo}% 1fr`},onda(v.url,{n:Math.max(40,Math.round(2.2*largo)),grosso:.62,cor:'#d58cff',de,ate}),h('div.nv0',null,onda(v.url,{n:Math.max(24,Math.round(2.2*(100-largo))),grosso:.62,cor:'#d58cff',de:Math.max(de,ate-X.mais),ate}),rotulo)),h('u'))),h('hr'),
     h('div.tt',null,h('b',null,'Duração total'),h('output.mu-t',null,tempo(D,true)),ico('setaD',50,2),h('output.mu-t.on',null,tempo(novoTotal,true)))),
   h('section.of-painel.ca',null,h('h2.of-h1',null,ico('info',46),'Como ampliar'),como,h('div.ac',null,h('b',null,'Acrescentar'),h('span.vao'),h('button.qd',{'aria-label':'Menos 5 segundos',onclick:()=>passo(-5)},ico('menos',28,2.6)),mais,h('button.qd',{'aria-label':'Mais 5 segundos',onclick:()=>passo(5)},ico('mais',28,2.6))),h('div.mk',{class:ia?'fora':''},marcar('Manter andamento',X.andamento,n=>{X.andamento=n}),!X.inteira&&marcar('Deslocar seções seguintes',X.desloca,n=>{X.desloca=n;pinta()})),h('hr'),h('button.of-b2',{onclick:ouvir},ico('tocar',40),'Ouvir transição'),h('button.of-b1.ap',{onclick:aplicar},h('span.of-corta',null,'Aplicar '+aoNome(X.inteira?'música':s.nome))))))); 
}

const TELAS={letra:telaLetra,blocos:telaBlocos,estilos:telaEstilos,refs:telaRefs,versoes:telaVersoes,tempo:telaTempo,palavra:telaPalavra,duracao:telaDuracao};
async function abrir(id){P=(await pedir('musica?id='+encodeURIComponent(id))).projeto;P={...nova(),...P,voz:{...nova().voz,...P.voz}};passado=[];futuro=[];sel=[0,0];recorte=null;try{localStorage.setItem('of_musica',id)}catch(_){}}
/* chamado pela Biblioteca: abre a composição dona do áudio ou começa uma a partir dele */
const editar=tentar(async x=>{
  let achou=null;for(const i of (await pedir('musicas')).itens.slice(0,60)){const p=(await pedir('musica?id='+i.id)).projeto;const n=(p.versoes||[]).findIndex(v=>v.url===x.url);if(n>=0){achou=[i.id,n];break}}
  if(achou){await abrir(achou[0]);P.ativa=achou[1]}
  else{const {letra}=await pedir('letra?url='+encodeURIComponent(x.url)).catch(()=>({letra:''}));P={...nova(),titulo:x.nome.slice(0,120),letra,capa:x.capa||''};acrescentar(P,{url:x.url,letra,descr:'',secoes:null,notas:{}});mudou()}
  ultimaEditar='versoes';tela='versoes';par=[P.ativa,P.ativa?0:1];window.irPara('compositor');
});
const guiaDe={letra:[['.mu-abas','Letra, estilos e referências','As três partes da composição. Preencha na ordem que quiser; tudo fica guardado sozinho.'],['.folha','Escreva a letra','As linhas entre colchetes são as seções. Clique numa frase para marcar como ela deve ser cantada.'],['.lado','Marcar seleção','Escolha se é a seção, a frase ou a palavra, adicione as marcações e aplique.'],['.gerar','Gerar prévia','Cria a música com o motor deste computador e abre as versões para comparar.']],versoes:[['.vs','Compare','Toque as versões e marque a que você quer editar.'],['.rod','Alternar','Troca de versão no mesmo ponto da música, com o volume igualado.'],['.mu-abas','Editar','Acerte a letra no tempo, uma palavra ou a duração. Cada edição cria uma versão nova.']]};
window.OFTelas.nova('telaMusica',{nome:'Músicas',abrir:async r=>{raiz=r;if(!P){let id='';try{id=localStorage.getItem('of_musica')||''}catch(_){}if(id)await abrir(id).catch(()=>{P=null});if(!P||P.lixeira)P=nova();tela=P.modo==='blocos'?'blocos':'letra'}ir(tela)}},{troca:['compositor','versoesR5'],area:'compositor',ajuda:()=>window.OF.guia((guiaDe[tela]||guiaDe[P.versoes.length&&!['blocos','estilos','refs'].includes(tela)?'versoes':'letra']).map(([alvo,titulo,texto])=>({alvo,titulo,texto})))});
window.OFMusica={ir,editar,lerBlocos,escreverBlocos,letraDoMotor,estiloDoMotor,silabas,sustentar,usar:p=>{P={...nova(),...p};recorte=null;palavraSel=null;dur.v=null},get projeto(){return P},pecas:{menuProjeto,trocarCapa,renomear,seg,irPasso,campoTempo,mudou,lerTempo,salvarJa,sonsDaBiblioteca,abrir,nova}};
})();
