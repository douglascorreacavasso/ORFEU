/* Áudios: roteiro (27), tempo da fala (27b), interpretação (28) e escolha das vozes. Montagem e revisão ficam em audios-montagem.js. */
(()=>{'use strict';
const {h,ico,capa,tempo,pedir,outro,onda,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra,escala}=window.OF;
const CORES=['#54ebbb','#56ddeb','#f1c775','#f29d90','#8edfa2','#8fb4ff','#ffa8dc','#d5e36b'],JUNTAS='#b57cff';
const ABAS=[['roteiro','Roteiro','texto'],['voz','Voz e interpretação','mic'],['montagem','Montagem','tesoura'],['revisao','Revisão e exportação','subir']];
let raiz=null,P=null,ident=null,aba='roteiro',info=null,vozes=null,sel='',trecho=null,passado=[],futuro=[],salvo='',relogio=0,obra=null,vozSel='V1';const TELAS={},limpar=[];
const som=window.OFSom.criarSom();
const viva=()=>raiz?.isConnected&&document.body.dataset.of==='telaAudios';
const num=(v,c=1)=>(+v).toFixed(c).replace('.',',').replace(/,?0+$/,'').replace(/^-/,'−')||'0';
const cor=v=>CORES[Math.max(0,P.vozes.findIndex(x=>x.id===v))%CORES.length],corFala=f=>f.vozes.length>1?JUNTAS:cor(f.vozes[0]);
const voz=i=>P.vozes.find(v=>v.id===i),fala=i=>P.falas.find(f=>f.id===i),letras=t=>Array.from(t);
const novoId=()=>{let n=P.falas.length+1;while(P.falas.some(f=>f.id==='s'+n))n++;return 's'+n};
const EXEMPLO=()=>{const f=(id,texto,vozes,inicio,fim,emo)=>({id,texto,vozes,inicio,fim,marcas:emo?[{tipo:'emocao',valor:{[emo]:100},de:0,ate:Array.from(texto).length}]:[]});return {titulo:'Café de inverno',perfil:'Propaganda',automatica:true,aprender:false,capa:'',vozes:[{id:'V1',nome:'Lia',fonte:''},{id:'V2',nome:'Caio',fonte:''}],falas:[f('s1','Lá fora está frio. Já passou o café?',['V1'],0,4),f('s2','Já. Sente o aroma?',['V2'],3.5,6,'Acolhedora'),f('s3','Café de inverno.',['V1'],6,8,'Suave'),f('s4','Juntos.',['V1','V2'],8,9,'Alegre')]}};
const VAZIO=()=>({titulo:'Roteiro novo',perfil:'Propaganda',automatica:true,aprender:false,capa:'',vozes:[{id:'V1',nome:'Voz 1',fonte:''}],falas:[{id:'s1',texto:'',vozes:['V1'],inicio:0,fim:2,solta:true,marcas:[]}]});

/* ---------- guardar */
const foto=()=>JSON.stringify(P);
function guardar(){clearTimeout(relogio);relogio=setTimeout(()=>salvar().catch(e=>avisar(e,true)),1200);pintarSalvar()}
async function salvar(){clearTimeout(relogio);const f=foto();if(f===salvo)return;const p=P,r=await pedir('audios/salvar',{id:ident,projeto:p});if(p!==P)return;ident=r.id;salvo=f;try{localStorage.setItem('of_audios',ident)}catch(_){}pintarSalvar()}
const pintarSalvar=()=>{const b=raiz?.querySelector('.au-salvar');if(b){const l=foto()===salvo;b.classList.toggle('ok',l);b.lastChild.textContent=l?'Salvo':'Salvar'}};
function mudar(fn,redesenha=true){passado.push(foto());if(passado.length>60)passado.shift();futuro=[];fn();guardar();if(redesenha)pintar()}
function andar(de,para){if(!de.length)return;para.push(foto());P=JSON.parse(de.pop());usarSom();guardar();pintar()}
function usar(p,i){som.usar(null);P=p;ident=i||null;passado=[];futuro=[];sel=P.falas[0]?.id||'';trecho=null;vozSel=P.vozes[0].id;salvo=i?foto():'';}
async function abrir(i){const r=await pedir('audios/abrir',{id:i});usar(r.projeto,r.id);try{localStorage.setItem('of_audios',i)}catch(_){}}
async function trocarDe(p,i){if(ident)await salvar();usar(p,i);darVozes();aba='roteiro';pintar()}

/* ---------- vozes que existem neste computador */
async function lerVozes(){vozes=(await pedir('audios/vozes')).vozes}
const fontes=()=>(vozes||[]).filter(v=>!v.indisponivel),nomeFonte=f=>vozes?.find(v=>v.fonte===f)?.nome||(f?f.split(':')[1]:'Escolher a voz');
/* voz ainda sem dono recebe uma pronta; quando só há uma, a segunda fica mais grave para não confundir */
function darVozes(){
  const l=fontes().filter(v=>v.idioma==='pt'&&!v.fonte.startsWith('clone:'));if(!l.length)return;
  const usadas=P.vozes.map(v=>v.fonte);P.vozes.forEach((v,i)=>{if(v.fonte)return;const livre=l.find(x=>!usadas.includes(x.fonte));v.fonte=(livre||l[i%l.length]).fonte;usadas.push(v.fonte);if(!livre)v.tom=[0,-3,3,-5,2][i%5]});
}

/* ---------- tempos */
const estimar=f=>{const p=f.marcas.filter(m=>m.tipo==='pausa').reduce((s,m)=>s+m.valor,0),v=1+(voz(f.vozes[0])?.ritmo||0)/100;return Math.max(1,Math.round((letras(f.texto.trim()).length*.075/v+.4+p)*10)/10)};
/* falas sem tempo marcado se ajeitam sozinhas depois da anterior */
function ajeitar(){let anda=0;for(const f of P.falas){const antes=f.fim;if(f.solta){const d=estimar(f);f.inicio=Math.max(0,+(f.inicio+anda).toFixed(2));f.fim=+(f.inicio+d).toFixed(2);anda=f.fim-antes}else anda=0}}
const total=()=>Math.max(1,...P.falas.map(f=>f.fim));
function sobrepostas(){const r=[];const l=[...P.falas].sort((a,b)=>a.inicio-b.inicio);for(let i=0;i<l.length;i++)for(let j=i+1;j<l.length&&l[j].inicio<l[i].fim;j++)r.push([l[j].inicio,Math.min(l[i].fim,l[j].fim),l[i],l[j]]);return r}

/* ---------- marcações acompanham a edição do texto */
function novoTexto(f,v){
  const a=letras(f.texto),b=letras(v);let p=0,k=0;while(p<a.length&&p<b.length&&a[p]===b[p])p++;while(k<a.length-p&&k<b.length-p&&a[a.length-1-k]===b[b.length-1-k])k++;
  const fim=a.length-k,d=b.length-a.length,x=(n,final)=>n<=p&&!(final&&n===a.length&&p===a.length)?n:n>=fim?n+d:final?b.length-k:p;
  for(const m of f.marcas){const todo=m.de===0&&m.ate===a.length&&m.tipo==='emocao';m.de=todo?0:x(m.de);m.ate=todo?b.length:Math.max(m.de,x(m.ate,m.tipo!=='pausa'))}
  f.marcas=f.marcas.filter(m=>m.ate>m.de||['pausa'].includes(m.tipo));f.texto=v;
}
const situacao=(f)=>{const t=f.texto.trim(),i=P.falas.indexOf(f);return t.endsWith('?')?0:t.endsWith('!')?1:i===P.falas.length-1&&P.falas.length>1?2:3};
function automatica(f){const s=situacao(f),v=info.gosto?.[P.perfil]?.[['pergunta','exclamacao','ultima','comum'][s]]||{},m=Object.keys(v).sort((a,b)=>v[b]-v[a])[0];return m&&v[m]>=2?m:info.auto[P.perfil][s]}
const inteira=f=>f.marcas.find(m=>m.tipo==='emocao'&&m.de===0&&m.ate>=letras(f.texto).length);
function nomeEmocao(f){const m=inteira(f);if(!m)return P.automatica?automatica(f):'Neutra';const l=Object.entries(m.valor).sort((a,b)=>b[1]-a[1]);return l[0][0]+(l.length>1?' +'+(l.length-1):'')}

/* ---------- janelinha presa a um botão (27b e 28) */
let balao=null;
function fecharBalao(){if(!balao)return;balao.alvo?.classList.remove('au-foco');balao.remove();balao=null}
function abrirBalao(alvo,titulo,largura,...filhos){
  fecharBalao();const b=balao=h('div.au-balao',{role:'dialog','aria-label':titulo,style:`width:${largura}px`},h('i.bico'),h('header',null,h('b',null,titulo),h('button',{'aria-label':'Fechar',onclick:fecharBalao},ico('x',24,2))),filhos);
  b.alvo=alvo;alvo.classList.add('au-foco');raiz.append(b);b.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();fecharBalao();alvo.focus()}};porBalao();return b;
}
function porBalao(){
  if(!balao)return;const b=balao,z=escala(),r=b.alvo.getBoundingClientRect(),c=raiz.getBoundingClientRect(),w=b.offsetWidth,a=b.offsetHeight,L=c.width/z,A=c.height/z,x=(r.left-c.left)/z,y=(r.top-c.top)/z,rw=r.width/z,ra=r.height/z;
  const e=Math.max(12,Math.min(L-w-12,x+w>L-12?x+rw+80-w:x)),cima=y+ra+a+16>A&&y-a-14>8,t=cima?y-a-14:Math.max(8,Math.min(A-a-8,y+ra+14));b.style.left=e+'px';b.style.top=t+'px';b.classList.toggle('cima',cima);b.querySelector('.bico').style.left=Math.max(20,Math.min(w-40,x+rw/2-e-12))+'px';b.classList.toggle('sem',!cima&&t<y+ra);
}
document.addEventListener('pointerdown',e=>{if(balao&&!balao.contains(e.target)&&!balao.alvo.contains(e.target)&&!e.target.closest('.of-menu'))fecharBalao()},true);
addEventListener('resize',()=>porBalao());
const chave=(on,ao,rotulo)=>{const b=h('button.au-chave',{role:'switch','aria-label':rotulo,'aria-checked':!!on,class:on?'on':'',onclick:()=>ao(!on)},h('i'));return b};
function deslizar({valor,de,ate,passo=1,cor:c='#54ebbb',rotulo,ao,fim}){const x=v=>(v-de)/(ate-de),b=barra(x(valor),v=>{let n=Math.round((de+v*(ate-de))/passo)*passo;n=+n.toFixed(3);ao(n)},rotulo);b.classList.add('au-des');b.style.setProperty('--c',c);b.addEventListener('pointerup',()=>fim?.());b.addEventListener('keyup',()=>fim?.());b.por=v=>b.valor(x(v));return b}

/* ---------- ouvir */
let avulso=null;const parar=()=>{avulso?.pause();avulso=null;som.parar();for(const b of raiz?.querySelectorAll('.au-tocando')||[])b.classList.remove('au-tocando')};
async function tocarUrl(url,b){parar();document.querySelector('#audio')?.pause();const a=avulso=new Audio(url);b?.classList.add('au-tocando');a.onended=()=>{b?.classList.remove('au-tocando')};await a.play()}
const ouvirFala=tentar(async(f,b,mudanca)=>{if(b?.classList.contains('au-tocando')){parar();return}const p=JSON.parse(foto()),x=p.falas.find(y=>y.id===f.id);mudanca?.(x);b&&(b.disabled=true);try{const r=await pedir('audios/ouvir',{projeto:p,fala:f.id});await tocarUrl(r.url,b)}finally{b&&(b.disabled=false)}});
const ouvirVoz=tentar(async(fonte,b)=>{if(b.classList.contains('au-tocando')){parar();return}b.disabled=true;try{await tocarUrl((await pedir('audios/amostra',{fonte})).url,b)}finally{b.disabled=false}});

/* ---------- gerar: um arquivo por voz, já no tempo */
const assinatura=()=>JSON.stringify([P.perfil,P.automatica,P.vozes,P.falas.map(({id,...f})=>f)]);
const emDia=()=>P.locucao?.de===assinatura();
async function gerar(){
  if(obra)return;if(!P.falas.some(f=>/[\p{L}\p{N}]/u.test(f.texto)))throw Error('Escreva o texto antes de gerar.');
  const falta=P.vozes.find(v=>!v.fonte&&P.falas.some(f=>f.vozes.includes(v.id)));if(falta){aba='voz';vozSel=falta.id;pintar();throw Error('Escolha a voz de '+falta.id+' · '+falta.nome+'.')}
  parar();const p=P;obra={p:0,m:'Preparando a locução'};pintarObra();
  try{
    const {job}=await pedir('audios/gerar',{projeto:p});obra.job=job;const r=await window.OFEstudio.esperar(job,j=>{if(obra){obra.p=j.progresso||0;obra.m=j.mensagem||'Gravando';pintarObra()}});if(P!==p)return;
    for(const f of p.falas){const t=r.tempos[f.id];if(t)[f.inicio,f.fim]=t}
    p.locucao={de:assinatura(),pistas:r.pistas};window.OFMontagem.receber(p,r.pistas);guardar();
    if(r.avisos.length)avisar(r.avisos.length===1?`Uma fala não coube no tempo marcado e ficou ${num(r.avisos[0].sobra)} s maior. As seguintes andaram junto.`:r.avisos.length+' falas não couberam no tempo marcado. As seguintes andaram junto.');
  }finally{obra=null;if(viva())pintar()}
}
const pintarObra=()=>{for(const b of raiz.querySelectorAll('.au-gerar')){b.disabled=!!obra;b.style.setProperty('--n',(obra?.p||0)+'%');b.classList.toggle('obra',!!obra);b.lastChild.textContent=obra?`${obra.m} · ${Math.round(obra.p)}%`:'Gerar locução'}};
function usarSom(){
  if(aba==='montagem'||aba==='revisao'){window.OFMontagem.usarSom();return}
  if(!emDia()){som.usar(null);return}
  som.usar({pistas:P.locucao.pistas.map(x=>({id:x.voz,ganho_db:0,balanco:0,mudo:false,solo:false,fx:[],automacao:{}})),clips:P.locucao.pistas.map(x=>({id:'c'+x.voz,pista:x.voz,url:x.url,inicio_ms:0,recorte_ms:0,duracao_ms:x.duracao_ms,ganho_db:0})),master:{ganho_db:0,balanco:0,fx:[],automacao:{}}});
}
const ouvirTudo=tentar(async()=>{if(avulso)parar();if(som.tocando){som.parar();return}if(!emDia()){await gerar();if(!emDia())return}usarSom();document.querySelector('#audio')?.pause();await som.tocar()});

/* ---------- cabeçalho */
function menuProjeto(b){menu(b,[{nome:'Mudar o nome',icone:'lapis',acao:renomear},{nome:'Capa',icone:'imagem',acao:tentar(trocarCapa)},'-',{nome:'Roteiro novo',icone:'mais',acao:tentar(()=>trocarDe(VAZIO()))},{nome:'Abrir outro roteiro',icone:'pasta',acao:tentar(escolher)},{nome:'Importar texto (TXT ou DOCX)',icone:'texto',acao:importarTexto},{nome:'Exportar texto em TXT',icone:'baixar',acao:exportarTexto},{nome:'Duplicar',icone:'camadas',acao:tentar(async()=>{await salvar();const p=JSON.parse(foto());p.titulo=(p.titulo+' (cópia)').slice(0,120);usar(p);guardar();pintar()})},'-',{nome:'Estúdio de voz, painel técnico',icone:'mic',acao:()=>sair('voz')},{nome:'Clonagem, painel técnico',icone:'pessoas',acao:()=>sair('clonagem')},{nome:'Roteiro antigo, painel técnico',icone:'texto',acao:()=>sair('roteiro')},'-',{nome:'Apagar este roteiro',icone:'lixo',perigo:true,acao:tentar(apagar)}])}
const sair=i=>{parar();window.OFTelas.tecnica(i)};
function renomear(){const t=h('input',{type:'text',value:P.titulo,maxLength:120}),ok=()=>{d.close();mudar(()=>{P.titulo=t.value.trim()||P.titulo})},d=dialogo('Nome do roteiro',h('label.of-linha',null,t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:ok},'Salvar')));t.onkeydown=e=>{if(e.key==='Enter')ok()};t.select()}
async function trocarCapa(){const b=await pedir('biblioteca');if(!b.imagens?.length){avisar('A biblioteca ainda não tem imagens. Importe em Biblioteca, Imagens.');return}const d=dialogo('Escolher a capa',h('div.au-artes',null,b.imagens.map(i=>h('button',{'aria-label':i.name,onclick:()=>{d.close();mudar(()=>{P.capa=i.url})}},h('img',{src:i.url,alt:'',loading:'lazy'})))),h('div.of-acoes',null,P.capa&&h('button.of-b2',{onclick:()=>{d.close();mudar(()=>{P.capa=''})}},'Sem imagem'),h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))}
async function escolher(){await salvar();const l=(await pedir('audios')).projetos;const d=dialogo('Abrir roteiro',h('div.au-lista',null,l.map(x=>h('button',{onclick:tentar(async()=>{d.close();await abrir(x.id);darVozes();aba='roteiro';pintar()})},capa({nome:x.titulo,capa:x.capa}),h('b.of-corta',null,x.titulo),h('span',null,x.falas+(x.falas===1?' fala':' falas'))))),!l.length&&h('p',null,'Nenhum roteiro salvo ainda.'),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))}
async function apagar(){if(!await perguntar('Apagar este roteiro?','“'+P.titulo+'” sai da lista. Os arquivos que você exportou continuam na pasta.','Apagar',{perigo:true}))return;const i=ident;clearTimeout(relogio);if(i)await pedir('audios/apagar',{id:i});const l=(await pedir('audios')).projetos;if(l.length)await abrir(l[0].id);else usar(VAZIO());darVozes();aba='roteiro';pintar()}
function porFalas(l,onde=P.falas.length){
  const nomes=new Map(P.vozes.map(v=>[v.nome.toLocaleLowerCase('pt'),v.id])),base=P.falas[onde-1];let t=base?base.fim:0;
  const novas=l.map(([n,texto])=>{let v=n&&nomes.get(n.toLocaleLowerCase('pt'));if(n&&!v&&P.vozes.length<16){const k=novaVoz(n);v=k.id;nomes.set(n.toLocaleLowerCase('pt'),v)}const f={id:novoId(),texto,vozes:[v||base?.vozes[0]||P.vozes[0].id],inicio:t,fim:t+1,solta:true,marcas:[]};t=f.fim=+(t+estimar(f)).toFixed(2);P.falas.splice(onde++,0,f);return f});darVozes();return novas;
}
const importarTexto=()=>escolherArquivos('.txt,.docx,.srt,.md,.lrc',false,tentar(async([a])=>{const c=new FormData();c.append('arquivo',a);const {falas:l}=await pedir('audios/ler-arquivo',c);const vazio=!P.falas.some(f=>f.texto.trim());mudar(()=>{if(vazio){P.falas=[];if(P.vozes.every(v=>/^Voz \d+$/.test(v.nome))&&l.some(([n])=>n))P.vozes=[]}if(!P.vozes.length&&!l[0][0])P.vozes=[{id:'V1',nome:'Voz 1',fonte:''}];porFalas(l.slice(0,500-P.falas.length))});avisar(l.length+(l.length===1?' fala entrou no roteiro.':' falas entraram no roteiro.'))}));
function exportarTexto(){const t=P.falas.map(f=>f.vozes.map(v=>voz(v).nome).join(' e ')+': '+f.texto).join('\r\n\r\n'),a=h('a',{href:URL.createObjectURL(new Blob(['\ufeff'+t],{type:'text/plain;charset=utf-8'})),download:P.titulo.replace(/[<>:"/\\|?*]/g,' ')+'.txt'});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
const ir=v=>{if(v===aba)return;parar();fecharBalao();aba=v;pintar()};
const botaoSalvar=()=>h('button.of-b2.au-salvar',{onclick:tentar(async()=>{await salvar();avisar('Roteiro salvo.')})},ico('disquete',28),'Salvar');
const perfil=()=>h('select.au-perfil',{'aria-label':'Perfil',onchange:e=>mudar(()=>{P.perfil=e.target.value})},info.perfis.map(p=>h('option',{value:p,selected:p===P.perfil},p)));
function cabecalho(){
  return h('header.au-cab',null,h('button.nm',{title:'Opções do roteiro',onclick:e=>menuProjeto(e.currentTarget)},h('b.of-corta',null,P.titulo),ico('baixo',22,2.4)),h('span.of-risco'),h('nav',{'aria-label':'Etapas'},ABAS.map(([i,n])=>h('button',{class:i===aba?'on':'','aria-current':i===aba?'page':null,onclick:()=>ir(i)},n))),h('span.of-risco.r2'),h('span.vao'),botaoSalvar());
}

/* ---------- 27: roteiro */
function novaVoz(nome){let n=1;while(P.vozes.some(v=>v.id==='V'+n))n++;const v={id:'V'+n,nome:nome||'Voz '+n,fonte:''};P.vozes.push(v);return v}
function menuVoz(b,v){menu(b,[{nome:'Voz: '+nomeFonte(v.fonte),icone:'mic',acao:()=>{vozSel=v.id;ir('voz')}},{nome:'Ouvir esta voz',icone:'tocar',acao:()=>v.fonte?ouvirVoz(v.fonte,b):avisar('Escolha a voz primeiro.')},{nome:'Mudar o nome',icone:'lapis',acao:()=>nomearVoz(v)},'-',P.vozes.length>1&&{nome:'Tirar do roteiro',icone:'lixo',perigo:true,acao:()=>{const so=P.falas.filter(f=>f.vozes.length===1&&f.vozes[0]===v.id);if(so.length&&so.some(f=>f.texto.trim())){avisar(`${v.nome} ainda tem ${so.length===1?'uma fala':so.length+' falas'}. Troque a voz antes.`,true);return}mudar(()=>{P.vozes=P.vozes.filter(x=>x!==v);P.falas=P.falas.filter(f=>!so.includes(f));for(const f of P.falas)f.vozes=f.vozes.filter(x=>x!==v.id);if(vozSel===v.id)vozSel=P.vozes[0].id})}}])}
function nomearVoz(v){const t=h('input',{type:'text',value:v.nome,maxLength:60}),ok=()=>{d.close();mudar(()=>{v.nome=t.value.trim()||v.nome})},d=dialogo('Nome da voz '+v.id,h('label.of-linha',null,t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:ok},'Salvar')));t.onkeydown=e=>{if(e.key==='Enter')ok()};t.select()}
function menuFala(b,f){
  menu(b,[...P.vozes.map(v=>({nome:`${v.id} · ${v.nome}`,icone:f.vozes.length===1&&f.vozes[0]===v.id?'certo':'mic',acao:()=>mudar(()=>{f.vozes=[v.id]})})),P.vozes.length>1&&{nome:'Vozes juntas',icone:f.vozes.length>1?'certo':'juntas',acao:()=>juntas(f,b)},'-',{nome:'Nova fala abaixo',icone:'mais',acao:()=>novaFala(P.falas.indexOf(f)+1)},P.falas.length>1&&{nome:'Apagar fala',icone:'lixo',perigo:true,acao:()=>tirarFala(f)}]);
}
function juntas(f,b){if(P.vozes.length===2){mudar(()=>{f.vozes=f.vozes.length>1?[P.vozes[0].id]:P.vozes.map(v=>v.id)});return}
  const m=new Set(f.vozes),d=dialogo('Quem fala junto',P.vozes.map(v=>marcar(`${v.id} · ${v.nome}`,m.has(v.id),on=>on?m.add(v.id):m.delete(v.id))),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{if(!m.size)return;d.close();mudar(()=>{f.vozes=P.vozes.map(v=>v.id).filter(v=>m.has(v))})}},'Aplicar')))}
function novaFala(onde,texto='',de){if(P.falas.length>=500){avisar('O roteiro aceita até 500 falas.',true);return}mudar(()=>{const [f]=porFalas([['',texto]],onde);f.vozes=[...(de||P.falas[onde-1]||f).vozes];sel=f.id;ajeitar()});focar(sel,0)}
function tirarFala(f){const i=P.falas.indexOf(f);mudar(()=>{P.falas.splice(i,1);sel=(P.falas[i-1]||P.falas[0]).id;ajeitar()});focar(sel)}
function focar(i,pos){const e=raiz.querySelector(`.tx[data-id="${i}"]`);if(!e)return;e.focus();const s=getSelection();s.selectAllChildren(e);if(pos===0)s.collapseToStart();else s.collapseToEnd();if(pos>0&&e.firstChild)s.collapse(e.firstChild,Math.min(pos,e.firstChild.length))}
/* posição da seleção em letras, para as marcações baterem com o motor */
function lerTrecho(){const s=getSelection();if(!s.rangeCount)return;const e=(s.anchorNode?.nodeType===1?s.anchorNode:s.anchorNode?.parentElement)?.closest?.('.au .tx');if(!e||!e.contains(s.focusNode))return;const r=s.getRangeAt(0),p=r.cloneRange();p.selectNodeContents(e);p.setEnd(r.startContainer,r.startOffset);const de=letras(p.toString()).length;trecho={id:e.dataset.id,de,ate:de+letras(r.toString()).length};if(sel!==e.dataset.id){sel=e.dataset.id;raiz.querySelectorAll('.fa0').forEach(x=>x.classList.toggle('on',x.dataset.id===sel))}}
document.addEventListener('selectionchange',()=>{if(viva()&&aba==='roteiro'&&!balao)lerTrecho()});
const alvoMarca=()=>{const f=fala(sel)||P.falas[0];if(!f)return null;const t=trecho?.id===f.id?trecho:{de:0,ate:0};return {f,de:t.de,ate:t.ate}};
/* as palavras marcadas ganham cor sem mexer no texto */
function pintarMarcas(){
  if(!window.Highlight)return;const g={tom:[],volume:[],pronuncia:[],emocao:[],direcao:[],pausa:[]};
  for(const e of raiz.querySelectorAll('.tx')){const f=fala(e.dataset.id),n=e.firstChild;if(!f||!n||n.nodeType!==3)continue;const l=letras(f.texto),pos=k=>l.slice(0,k).join('').length;for(const m of f.marcas){let a=m.de,b=m.ate;if(m.tipo==='pausa'){a=Math.max(0,m.ate-1);b=m.ate}if(b<=a||m===inteira(f)||a===0&&b>=l.length)continue;const r=new Range();try{r.setStart(n,pos(a));r.setEnd(n,pos(b));g[m.tipo].push(r)}catch(_){}}}
  for(const k in g)CSS.highlights.set('au-'+k,new Highlight(...g[k]));
}
const NOMES={pausa:'Pausa',pronuncia:'Pronúncia',tom:'Tom',volume:'Volume',emocao:'Emoção',direcao:'Direção'},ICOS={pausa:'pausar',pronuncia:'falar',tom:'onda1',volume:'som',emocao:'estrela',direcao:'lapisL'};
const valorMarca=m=>m.tipo==='pausa'?num(m.valor)+' s':m.tipo==='tom'?(m.valor>0?'+':'')+num(m.valor)+' semitons':m.tipo==='volume'?(m.valor>0?'+':'')+num(m.valor)+' dB':m.tipo==='emocao'?Object.keys(m.valor).join(' e '):m.valor;
function etiquetas(f){const t=letras(f.texto),l=f.marcas.filter(m=>m!==inteira(f));return l.length?h('div.mk0',null,l.map(m=>h('span',{class:m.tipo},h('button',{title:'Mudar',onclick:e=>marcarTexto(e.currentTarget,m.tipo,m,f)},ico(ICOS[m.tipo],20),m.tipo==='pausa'||m.ate===m.de||m.de===0&&m.ate>=t.length?null:h('i',null,'“'+t.slice(m.de,m.ate).join('').trim()+'” '),valorMarca(m)),h('button',{'aria-label':'Tirar '+NOMES[m.tipo].toLowerCase(),onclick:()=>mudar(()=>{f.marcas=f.marcas.filter(x=>x!==m)})},ico('x',16,2.6))))):null}
/* ferramentas da barra: valem para as palavras escolhidas; sem escolha, para a frase */
function marcarTexto(b,tipo,m,dona){
  let a=m?{f:dona,de:m.de,ate:m.ate}:alvoMarca();if(!a){avisar('Escreva uma fala primeiro.');return}const f=a.f,t=letras(f.texto);
  if(tipo==='emocao'){interpretar(b,f,!m&&a.ate>a.de&&!(a.de===0&&a.ate>=t.length)?a:m&&m!==inteira(f)?m:null);return}
  const parte=a.ate>a.de?t.slice(a.de,a.ate).join('').trim():'',onde=h('p.on0',null,tipo==='pausa'?(a.ate?`Depois de “${t.slice(Math.max(0,a.ate-22),a.ate).join('').trim()}”.`:'Antes da fala começar.'):parte?`Em “${parte}”.`:'Na frase inteira. Para marcar só uma parte, selecione as palavras.');
  let v=m?.valor,campo,extra=null;
  if(tipo==='tom'||tipo==='volume'){const [lo,hi,u]=tipo==='tom'?[-12,12,'semitons']:[-24,12,'dB'];v??=0;const o=h('output',null,num(v)+' '+u);campo=h('div.sl0',null,deslizar({valor:v,de:lo,ate:hi,passo:tipo==='tom'?.5:1,rotulo:NOMES[tipo],ao:n=>{v=n;o.textContent=(n>0?'+':'')+num(n)+' '+u}}),o)}
  else if(tipo==='pausa'){v??=.6;const o=h('output',null,num(v)+' s');campo=h('div.sl0',null,deslizar({valor:v,de:.1,ate:4,passo:.1,rotulo:'Pausa',ao:n=>{v=n;o.textContent=num(n)+' s'}}),o)}
  else{v??='';campo=h('input',{type:'text',value:v,maxLength:300,placeholder:tipo==='pronuncia'?'Escreva como se fala':'Comece com energia e termine em voz baixa.',oninput:e=>{v=e.target.value;if(extra)entender(v,extra)}});if(tipo==='direcao'){extra=h('p.on0');entender(v,extra)}if(tipo==='pronuncia'&&!parte&&!m){avisar('Selecione no texto a palavra que precisa de pronúncia.');return}}
  const nova=()=>({tipo,valor:v,de:tipo==='pausa'?a.ate:a.de,ate:a.ate}),por=x=>{x.marcas=x.marcas.filter(y=>!(m?JSON.stringify(y)===JSON.stringify(m):y.tipo===tipo&&y.de===nova().de&&y.ate===a.ate));const vazio=typeof v==='string'?!v.trim():!v;if(!vazio)x.marcas.push(nova())};
  const ouvir=h('button.of-b2',{onclick:e=>ouvirFala(f,e.currentTarget,por)},ico('tocar',22),'Ouvir');
  const d=abrirBalao(b,NOMES[tipo]+(tipo==='direcao'?' livre':''),560,onde,campo,extra,h('div.ac0',null,ouvir,h('button.of-b1',{onclick:()=>{fecharBalao();mudar(()=>{por(f);ajeitar()})}},'Aplicar')));(d.querySelector('input')||d.querySelector('.of-barra'))?.focus();
}
let esperaDir=0;function entender(v,e){clearTimeout(esperaDir);const t=v.trim();if(!t){e.textContent='Fale de volume, ritmo, energia, tom ou sentimento.';return}esperaDir=setTimeout(async()=>{const r=await pedir('audios/entender',{texto:v}).catch(()=>null);if(r)e.textContent=r.entendi.length?'Entendi: '+r.entendi.join('; ')+'.':'Não entendi. Fale de volume, ritmo, energia, tom ou sentimento.';porBalao()},350)}

/* ---------- 27b: tempo da fala */
const lerSeg=t=>{const m=/^\s*(?:(\d+):)?(\d+(?:[.,]\d+)?)\s*s?\s*$/i.exec(t);return m?(+(m[1]||0))*60+parseFloat(m[2].replace(',','.')):null},segTxt=n=>n.toFixed(Math.abs(n*10-Math.round(n*10))<.001?1:2).replace('.',',')+' s';
function tempoDa(b,f,sobre){
  let a=f.inicio,z=f.fim;const i=P.falas.indexOf(f),ant=P.falas[i-1];if(sobre&&ant){const d=z-a;a=Math.max(0,+(ant.fim-.5).toFixed(2));z=+(a+d).toFixed(2)}
  const frase=h('p.on0'),c=(rot,v,ao)=>h('label',null,rot,h('input',{type:'text',value:segTxt(v),inputMode:'decimal',onchange:e=>{const n=lerSeg(e.target.value);if(n!==null)ao(n);e.target.value=segTxt(rot==='Início'?a:z);ver()},onkeydown:e=>{if(e.key==='Enter'){e.target.onchange?.();e.target.blur()}}})),ver=()=>{const o=P.falas.find(x=>x!==f&&x.inicio<=a&&x.fim>a);frase.textContent=z<=a?'O fim precisa vir depois do início.':o?`Entra ${num(o.fim-a,2)} s antes do fim de ${o.vozes.join(' + ')}.`:ant&&a>ant.fim+.05?`Começa ${num(a-ant.fim,2)} s depois de ${ant.vozes.join(' + ')}.`:ant?`Começa logo depois de ${ant.vozes.join(' + ')}.`:`Dura ${num(z-a,2)} s.`};ver();
  const por=x=>{x.inicio=a;x.fim=z;delete x.solta};
  abrirBalao(b,'Tempo da fala · '+f.vozes.join(' + '),444,h('div.tp1',null,c('Início',a,n=>{const d=z-a;a=n;if(z<=a)z=+(a+d).toFixed(2);const y=balao.querySelectorAll('input')[1];y.value=segTxt(z)}),c('Fim',z,n=>{z=n})),frase,h('div.ac0',null,h('button.of-b2',{onclick:e=>ouvirFala(f,e.currentTarget,por)},ico('tocar',22),'Ouvir'),h('button.of-b1',{onclick:()=>{if(z<=a)return;fecharBalao();mudar(()=>{por(f);if(sobre||!f.solta)ajeitar()})}},'Aplicar')),!f.solta&&h('button.ln0',{onclick:()=>{fecharBalao();mudar(()=>{f.solta=true;const p=P.falas[i-1];f.inicio=p?p.fim:0;f.fim=f.inicio+1;ajeitar()})}},'Deixar o tempo automático')).querySelector('input').select();
}

/* ---------- 28: interpretação desta frase */
const CORSL=['#b57cff','#56ddeb','#54ebbb','#f1c775','#f29d90','#8fb4ff'];
function interpretar(b,f,parte){
  const t=letras(f.texto),m=parte?(parte.tipo?parte:null):inteira(f),dir=f.marcas.find(x=>x.tipo==='direcao'&&x.de===(parte?.de??0)&&x.ate===(parte?.ate??t.length));let auto=!m&&!parte,pesos={...(m?.valor||{[P.automatica?automatica(f):'Neutra']:100})},livre=dir?.valor||'';if(pesos.Neutra&&!m)pesos={Acolhedora:50};
  const de=parte?.de??0,ate=parte?.ate??t.length,area=h('div.em0'),ent=h('p.on0'),txt=h('input',{type:'text',value:livre,maxLength:300,'aria-label':'Direção livre',placeholder:'Comece com energia e termine em voz baixa.',oninput:e=>{livre=e.target.value;ent.hidden=!livre.trim();entender(livre,ent)}});ent.hidden=!livre;if(livre)entender(livre,ent);
  const por=x=>{x.marcas=x.marcas.filter(y=>!(y.tipo==='emocao'&&y.de===de&&(y.ate===ate||!parte&&y.ate>=ate))&&!(y.tipo==='direcao'&&y.de===de&&y.ate===ate));const l=Object.fromEntries(Object.entries(pesos).filter(([,v])=>v>0));if(!auto&&Object.keys(l).length)x.marcas.push({tipo:'emocao',valor:l,de,ate});if(livre.trim())x.marcas.push({tipo:'direcao',valor:livre.trim(),de,ate})};
  const modo=h('div.md0',{role:'radiogroup'});
  const ver=()=>{
    modo.replaceChildren(...[[true,'Auto'],[false,'Personalizar']].map(([v,n])=>h('button',{role:'radio','aria-checked':auto===v,class:auto===v?'on':'',onclick:()=>{auto=v;ver()}},n)));
    area.replaceChildren(...(auto?[h('p',null,P.automatica?`Pelo texto e pelo perfil ${P.perfil}: `:'A emoção automática está desligada: ',h('b',null,P.automatica?automatica(f):'Neutra'),'.')]:[...Object.keys(pesos).map((n,i)=>{const o=h('output',null,pesos[n]+'%'),d=deslizar({valor:pesos[n],de:0,ate:100,cor:CORSL[i%6],rotulo:n,ao:v=>{pesos[n]=v;o.textContent=v+'%'}});return h('div.sl1',null,h('button.of-corta',{title:'Trocar ou tirar',onclick:e=>menu(e.currentTarget,[...info.emocoes.filter(x=>x!=='Neutra'&&!(x in pesos)).slice(0,14).map(x=>({nome:x,acao:()=>{pesos=Object.fromEntries(Object.entries(pesos).map(([k,v])=>[k===n?x:k,v]));ver()}})),Object.keys(pesos).length>1&&{nome:'Tirar',icone:'lixo',perigo:true,acao:()=>{delete pesos[n];ver()}}])},n),d,o)}),Object.keys(pesos).length<6&&h('button.ad0',{onclick:e=>menu(e.currentTarget,info.emocoes.filter(x=>x!=='Neutra'&&!(x in pesos)).map(x=>({nome:x,acao:()=>{pesos[x]=50;ver()}})))},'+ Adicionar emoção')]));porBalao();
  };
  abrirBalao(b,parte?'Interpretação do trecho':'Interpretação desta frase',594,modo,area,txt,ent,h('div.ac0.c',null,h('button.of-b2',{onclick:e=>ouvirFala(f,e.currentTarget,por)},ico('tocar',22),'Ouvir frase'),h('button.of-b1',{onclick:()=>{fecharBalao();mudar(()=>{por(f);ajeitar()});if(P.aprender&&!auto&&!parte){const n=Object.entries(pesos).sort((a,b)=>b[1]-a[1])[0][0];pedir('audios/aprender',{perfil:P.perfil,emocao:n,texto:f.texto,ultima:situacao(f)===2}).then(r=>{info.gosto=r.gosto}).catch(()=>{})}}},'Aplicar só aqui')));ver();
}

/* ---------- sincronização */
function sincronizacao(){
  const T=Math.max(3,Math.ceil(total()-.01)),dentro=raiz.clientWidth/escala()-185,px=Math.max(T<=24?0:Math.min(60,dentro/24),dentro/T),L=px*T,ps=[1,2,5,10,15,30,60].find(s=>s*px>=74)||60;
  const usadas=P.vozes,al=62,cx=h('div.sy2',null),miolo=h('div.sy3',{style:`width:${L+40}px;height:${usadas.length*al+4}px`});
  const regua=h('div.rg0',{style:`width:${L}px`,onpointerdown:e=>{if(!som.fim())return;const r=e.currentTarget.getBoundingClientRect();som.ir((e.clientX-r.left)/r.width*T)}},Array.from({length:Math.floor(T/ps)+1},(_,i)=>h('span',{style:`left:${i*ps*px}px`},T>90?tempo(i*ps):i*ps+' s')));
  const sb=sobrepostas();for(const [a,b] of sb)miolo.append(h('i.sb0',{style:`left:${a*px}px;width:${(b-a)*px}px`}));for(const [a,b,f] of sb)for(const v of f.vozes)miolo.append(h('i.sb1',{style:`left:${a*px}px;width:${(b-a)*px}px;top:${usadas.findIndex(x=>x.id===v)*al}px;height:${al-17}px;bottom:auto`}));
  for(const f of P.falas){const ls=f.vozes.map(v=>usadas.findIndex(x=>x.id===v)).sort((a,b)=>a-b),seguidas=ls.every((n,i)=>!i||n===ls[i-1]+1);
    for(const [n,k] of (seguidas?[[ls[0],ls.length]]:ls.map(n=>[n,1]))){const e=h('button.bl0',{class:(k>1?'alto ':'')+(f.id===sel?'on':''),'data-id':f.id,title:f.texto,style:`left:${f.inicio*px}px;width:${Math.max(8,(f.fim-f.inicio)*px-1)}px;top:${n*al}px;height:${k*al-17}px;background:${corFala(f)}`},h('span.of-corta',null,f.texto||'…'),h('i.pg'),h('i.pg.d'));arrastar(e,f,px);miolo.append(e)}}
  const ag=h('i.ag0');miolo.append(ag);const corpo=h('div.sy1',null,h('div.sy4',null,usadas.map(v=>h('b',{title:v.nome},v.id))),cx);cx.append(h('div.sy5',null,regua,miolo));
  const rel=h('span.tn0'),bt=h('button.bt0',{'aria-label':'Ouvir a locução',onclick:ouvirTudo}),maior=sb.length?Math.max(...sb.map(([a,b])=>b-a)):0;
  const anda=()=>{const t=som.fim()?som.agora():0,k=som.tocando;if(bt.k!==k){bt.k=k;bt.replaceChildren(ico(k?'pausar':'tocar',27))}rel.textContent=tempo(t)+' / '+tempo(total());ag.style.transform=`translateX(${t*px}px)`;ag.hidden=!t};anda();limpar.push(som.ouvir(anda));
  cx.onscroll=()=>{corpo.firstChild.scrollTop=cx.scrollTop};
  return h('section.sy0',{class:P.recolhida?'fe':''},h('header',null,h('button.rc0',{'aria-expanded':!P.recolhida,onclick:()=>{P.recolhida=!P.recolhida;guardar();pintar()}},ico('baixo',24,2.2),h('b',null,'Sincronização')),h('span.of-risco'),bt,rel,h('span.of-risco'),h('span',null,sb.length>1?`${sb.length} sobreposições, a maior de ${num(maior)} s`:sb.length?`Sobreposição de ${num(maior)} s`:'Sem sobreposição')),!P.recolhida&&corpo);
}
function arrastar(e,f,px){
  e.onpointerdown=d=>{if(d.button)return;d.preventDefault();e.setPointerCapture(d.pointerId);const lado=d.target.classList.contains('pg')?(d.target.classList.contains('d')?1:-1):0,x0=d.clientX,z=escala(),a0=f.inicio,b0=f.fim;let andou=false,antes=foto();
    const ima=t=>{let r=Math.round(t*20)/20;for(const o of P.falas)if(o!==f)for(const k of [o.inicio,o.fim])if(Math.abs(k-t)*px<7)r=k;return Math.max(0,r)};
    e.onpointermove=m=>{const dx=(m.clientX-x0)/z/px;if(!andou&&Math.abs(m.clientX-x0)<4)return;andou=true;if(lado<0)f.inicio=Math.min(b0-.2,ima(a0+dx));else if(lado>0)f.fim=Math.max(a0+.2,ima(b0+dx));else{f.inicio=ima(a0+dx);f.fim=+(f.inicio+b0-a0).toFixed(3)}e.style.left=f.inicio*px+'px';e.style.width=(f.fim-f.inicio)*px-1+'px';const l=raiz.querySelector(`.fa0[data-id="${f.id}"] .tm0`);if(l)l.textContent=faixa(f)};
    e.onpointerup=()=>{e.onpointermove=e.onpointerup=null;if(andou){delete f.solta;passado.push(antes);futuro=[];usarSom();guardar();pintar()}else{sel=f.id;const l=raiz.querySelector(`.fa0[data-id="${f.id}"]`);l?.scrollIntoView({block:'nearest'});raiz.querySelectorAll('.fa0,.bl0').forEach(x=>x.classList.toggle('on',x.dataset.id===sel))}}};
  e.ondblclick=()=>{const b=raiz.querySelector(`.fa0[data-id="${f.id}"] .tm0`);b?.scrollIntoView({block:'nearest'});b&&tempoDa(b,f)};
}
const faixa=f=>f.fim>=100?tempo(f.inicio)+'–'+tempo(f.fim):num(f.inicio)+'–'+num(f.fim)+' s';
function linhaFala(f){
  const tx=h('div.tx',{contentEditable:'plaintext-only',spellcheck:false,role:'textbox','aria-label':'Texto da fala','data-id':f.id,'data-vazio':'Escreva a fala'});tx.textContent=f.texto;let antes='';
  tx.onfocus=()=>{antes=foto()};tx.oninput=()=>{const t=tx.textContent.replace(/\n/g,' ');novoTexto(f,t);if(tx.childNodes.length>1||tx.firstChild?.nodeType===1){const p=trecho?.ate||0;tx.textContent=t;focar(f.id,p)}ajeitar();guardar();miudezas()};
  tx.onblur=()=>{if(antes&&antes!==foto()&&JSON.parse(antes).falas.find(x=>x.id===f.id)?.texto!==f.texto){passado.push(antes);futuro=[]}antes=''};
  tx.onkeydown=e=>{
    const i=P.falas.indexOf(f),vaz=!f.texto;
    if(e.key==='Enter'){e.preventDefault();lerTrecho();const l=letras(f.texto),k=trecho?.id===f.id?trecho.ate:l.length,resto=l.slice(k).join('').trim();mudar(()=>{novoTexto(f,l.slice(0,k).join('').trimEnd());ajeitar()},false);novaFala(i+1,resto,f)}
    else if(e.key==='Backspace'&&vaz&&P.falas.length>1){e.preventDefault();tirarFala(f)}
    else if((e.key==='ArrowDown'||e.key==='ArrowUp')&&tx.clientHeight<70){const o=P.falas[i+(e.key==='ArrowDown'?1:-1)];if(o){e.preventDefault();focar(o.id)}}
  };
  tx.onpaste=tentar(async e=>{const t=e.clipboardData.getData('text');if(!/\n/.test(t.trim()))return;e.preventDefault();const {falas:l}=await pedir('audios/ler-texto',{texto:t});mudar(()=>{const i=P.falas.indexOf(f);if(!f.texto)P.falas.splice(i,1);porFalas(l,f.texto?i+1:i);ajeitar()})});
  return h('div.fa0',{'data-id':f.id,class:f.id===sel?'on':''},h('button.vz0',{style:`background:${corFala(f)}`,'aria-label':'Voz desta fala',onclick:e=>menuFala(e.currentTarget,f)},f.vozes.join('+'),ico('baixo',19,2.8)),h('button.tm0',{title:f.solta?'Tempo automático. Clique para marcar.':'Tempo marcado',onclick:e=>{sel=f.id;tempoDa(e.currentTarget,f)}},faixa(f)),h('div.tx0',null,tx,etiquetas(f)),h('button.em1',{onclick:e=>{sel=f.id;interpretar(e.currentTarget,f)}},ico('estrela',30,1.6),h('span.of-corta',null,nomeEmocao(f)),ico('baixo',20,2.4)));
}
/* durante a digitação só o que depende do texto muda; o cursor fica onde está */
let esperaMi=0;function miudezas(){for(const f of P.falas){const l=raiz.querySelector(`.fa0[data-id="${f.id}"]`);if(l){l.querySelector('.tm0').textContent=faixa(f);l.querySelector('.em1 .of-corta').textContent=nomeEmocao(f)}}pintarMarcas();clearTimeout(esperaMi);esperaMi=setTimeout(()=>{if(viva()&&aba==='roteiro'){som.usar(null);const s=raiz.querySelector('.sy0'),r=s?.querySelector('.sy2')?.scrollLeft;if(s){s.replaceWith(sincronizacao());if(r)raiz.querySelector('.sy2').scrollLeft=r}}},450)}
TELAS.roteiro=()=>{
  const fer=(i,n,ao,seta)=>h('button',{onpointerdown:e=>{lerTrecho();e.preventDefault()},onclick:ao},ico(i,27,1.7),n,seta&&ico('baixo',19,2.4)),m=t=>e=>marcarTexto(e.currentTarget,t);
  const pe=h('footer.pe0',null,h('span',null,'Aprender com minhas marcações'),chave(P.aprender,v=>mudar(()=>{P.aprender=v}),'Aprender com minhas marcações'),h('span.vao'),h('button.of-b2.ou0',{onclick:ouvirTudo}),h('button.of-b1.au-gerar',{onclick:tentar(async()=>{await gerar();if(emDia())ir('montagem')})},h('span')));
  const ob=pe.querySelector('.ou0'),anda=()=>{if(ob.k===som.tocando)return;ob.k=som.tocando;ob.replaceChildren(ico(ob.k?'pausar':'tocar',26),ob.k?'Pausar':'Ouvir')};anda();limpar.push(som.ouvir(anda));
  const lista=h('div.fs0',{onclick:e=>{if(e.target===lista)focar(P.falas.at(-1).id)}},P.falas.map(linhaFala),h('button.nf0',{onclick:()=>novaFala(P.falas.length)},ico('mais',24,2.2),'Nova fala'));
  raiz.replaceChildren(h('div.au.ro0',null,cabecalho(),
    h('div.vs0',null,h('div.vs1',null,P.vozes.map(v=>h('button.vz0',{style:`background:${cor(v.id)}`,title:nomeFonte(v.fonte),onclick:e=>menuVoz(e.currentTarget,v)},h('span.of-corta',null,`${v.id} · ${v.nome}`),ico('baixo',19,2.8)))),h('button.vz0.ma0',{'aria-label':'Nova voz',disabled:P.vozes.length>=16,onclick:()=>{let v;mudar(()=>{v=novaVoz();darVozes()});nomearVoz(v)}},ico('mais',24,2.6)),h('span.of-risco'),h('span',null,'Perfil'),perfil(),h('span.of-risco'),h('span.vao'),h('span',null,'Emoção automática'),chave(P.automatica,v=>mudar(()=>{P.automatica=v}),'Emoção automática')),
    h('div.fe0',null,fer('pausar','Pausa',m('pausa')),fer('falar','Pronúncia',m('pronuncia')),fer('onda1','Tom',m('tom'),1),fer('som','Volume',m('volume'),1),fer('estrela','Emoção',m('emocao'),1),fer('lapisL','Direção livre',m('direcao')),h('span.of-risco'),fer('camadas','Sobrepor',e=>{const f=fala(sel);if(!f||P.falas.indexOf(f)===0){avisar('Escolha a segunda fala em diante: ela entra antes do fim da anterior.');return}tempoDa(e.currentTarget,f,true)}),fer('juntas','Juntas',e=>{const f=fala(sel);if(P.vozes.length<2){avisar('Adicione outra voz no + para falarem juntas.');return}if(f)juntas(f,e.currentTarget)})),
    lista,sincronizacao(),pe));
  pintarObra();pintarMarcas();
};

/* ---------- voz e interpretação: a escolha da voz de cada pessoa do roteiro */
TELAS.voz=()=>{
  const v=voz(vozSel)||P.vozes[0];vozSel=v.id;const grupos=new Map();for(const x of vozes||[])(grupos.get(x.grupo)||grupos.set(x.grupo,[]).get(x.grupo)).push(x);
  const usa=P.falas.filter(f=>f.vozes.includes(v.id)),aj=(k,n,de,ate,u,passo=1)=>{const o=h('output',null,(v[k]>0?'+':'')+num(v[k]||0)+' '+u);let antes='';const d=deslizar({valor:v[k]||0,de,ate,passo,cor:cor(v.id),rotulo:n,ao:x=>{antes||=foto();v[k]=x;o.textContent=(x>0?'+':'')+num(x)+' '+u},fim:()=>{if(antes){passado.push(antes);futuro=[];antes='';ajeitar();guardar()}}});return h('div.aj0',null,h('div',null,h('span',null,n),o),d)};
  raiz.replaceChildren(h('div.au.vo1',null,cabecalho(),h('div.gv0',null,
    h('section.of-painel.gv1',null,h('h2',null,'Vozes do roteiro'),h('div.rl0',null,P.vozes.map(x=>h('button.cv0',{class:x===v?'on':'',style:`--c:${cor(x.id)}`,onclick:()=>{vozSel=x.id;pintar()}},h('b.id0',null,x.id),h('span',null,h('b.of-corta',null,x.nome),h('small.of-corta',{class:x.fonte?'':'fal'},nomeFonte(x.fonte)))))),h('button.of-b2',{disabled:P.vozes.length>=16,onclick:()=>{let n;mudar(()=>{n=novaVoz();vozSel=n.id});nomearVoz(n)}},ico('mais',26,2.4),'Nova voz')),
    h('section.of-painel.gv2',null,h('h2',null,'Quem faz a voz de ',h('em',{style:`color:${cor(v.id)}`},v.nome)),h('div.rl0',null,!vozes?.length&&h('p.of-nada',null,'Nenhum motor de voz pronto neste computador. Abra o Estúdio de voz para instalar uma voz.'),[...grupos].map(([g,l])=>[h('h3',null,g),l.map(x=>h('div.lv0',{class:(x.fonte===v.fonte?'on ':'')+(x.indisponivel?'des':''),title:x.indisponivel||'',onclick:e=>{if(e.target.closest('.oz0')||x.indisponivel||x.fonte===v.fonte)return;mudar(()=>{v.fonte=x.fonte})}},h('button.oz0',{'aria-label':'Ouvir '+x.nome,disabled:!!x.indisponivel,onclick:e=>ouvirVoz(x.fonte,e.currentTarget)},ico('tocar',22)),h('b.of-corta',null,x.nome),h('span.of-corta',null,x.indisponivel||{pt:'Português',en:'Inglês',es:'Espanhol'}[x.idioma]||''),h('button.us0',{disabled:!!x.indisponivel},x.fonte===v.fonte?[ico('certo',22,3),'Em uso']:'Usar')))])),h('div.ac0',null,h('button.of-b2',{onclick:()=>window.irPara('bibliotecaR5')},ico('pasta',26),'Vozes da biblioteca'),h('button.of-b2',{onclick:()=>sair('clonagem')},ico('pessoas',26),'Clonagem'))),
    h('section.of-painel.gv3',null,h('h2',null,'Jeito de falar'),h('div.rl0',null,aj('ritmo','Ritmo',-40,40,'%'),aj('tom','Tom',-12,12,'semitons',.5),aj('volume','Volume',-24,12,'dB'),h('div.aj1',null,h('span',null,'Perfil'),perfil()),h('div.aj1',null,h('span',null,'Emoção automática'),chave(P.automatica,x=>mudar(()=>{P.automatica=x}),'Emoção automática')),h('h3',null,usa.length?'Falas desta voz':'Esta voz ainda não tem falas'),usa.map(f=>h('div.fv0',null,h('button.oz0',{'aria-label':'Ouvir a fala',onclick:e=>ouvirFala(f,e.currentTarget)},ico('tocar',22)),h('span.of-corta',null,f.texto||'…'),h('button.em1',{onclick:e=>interpretar(e.currentTarget,f)},h('span',null,nomeEmocao(f)),ico('baixo',18,2.4))))),h('div.ac0',null,h('button.of-b1.au-gerar',{onclick:tentar(async()=>{await gerar();if(emDia())ir('montagem')})},h('span')))))));
  pintarObra();
};

function pintar(){
  for(const f of limpar.splice(0))f();if(!viva()||!P)return;fecharBalao();const l=raiz.querySelector('.fs0,.gv2 .rl0'),r=l?.scrollTop,s=raiz.querySelector('.sy2')?.scrollLeft;usarSom();
  try{TELAS[aba]()}catch(e){console.error(e);raiz.replaceChildren(h('div.of-nada',{role:'alert',style:'margin:40px'},'Não consegui abrir esta tela. '+e.message));return}
  const n=raiz.querySelector('.fs0,.gv2 .rl0');if(n&&r)n.scrollTop=r;if(s&&raiz.querySelector('.sy2'))raiz.querySelector('.sy2').scrollLeft=s;pintarSalvar();
}
addEventListener('keydown',e=>{if(!viva()||document.querySelector('dialog[open]'))return;const texto=/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||e.target.isContentEditable,c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase();
  if(c&&k==='s'){e.preventDefault();salvar().then(()=>avisar('Roteiro salvo.')).catch(x=>avisar(x,true))}
  else if(!texto&&c&&k==='z'){e.preventDefault();e.stopImmediatePropagation();e.shiftKey?andar(futuro,passado):andar(passado,futuro)}else if(!texto&&c&&k==='y'){e.preventDefault();andar(futuro,passado)}
  else if(!texto&&e.key===' '&&e.target.tagName!=='BUTTON'){e.preventDefault();e.stopImmediatePropagation();aba==='montagem'||aba==='revisao'?window.OFMontagem.alternar():ouvirTudo()}
  else if(!texto&&e.key==='Delete')window.OFMontagem.apagar?.()},true);
new MutationObserver(()=>{if(document.body.dataset.of!=='telaAudios'&&P){som.parar();avulso?.pause();for(const f of limpar.splice(0))f();if(P&&ident&&foto()!==salvo)salvar().catch(()=>{})}}).observe(document.body,{attributes:true,attributeFilter:['data-of']});
let larg=0;new ResizeObserver(()=>{if(viva()&&raiz.clientWidth!==larg&&!raiz.contains(document.activeElement?.closest?.('.tx')||null)){larg=raiz.clientWidth;pintar()}}).observe(document.documentElement);
window.OFAudios={som,ir,abrir,pintar,mudar,guardar,salvar,cor,num,chave,deslizar,perfil,menuProjeto,botaoSalvar,ABAS,TELAS,gerar,emDia,parar,tocarUrl,abrirBalao,fecharBalao,limpar,importarTexto,get P(){return P},get raiz(){return raiz},get aba(){return aba},get passado(){return passado},foto,usar:(p,i)=>{usar(p,i);darVozes();pintar()}};
window.OFTelas.nova('telaAudios',{nome:'Áudios',abrir:tentar(async r=>{
  raiz=r;document.body.dataset.of='telaAudios';if(window.OF.externo)window.OF.usarExterno(null);const [i]=await Promise.all([pedir('audios'),lerVozes().catch(()=>{vozes=[]})]);info=i;
  if(!P){let u='';try{u=localStorage.getItem('of_audios')||''}catch(_){}const a=i.projetos.find(x=>x.id===u)||i.projetos[0];if(a)await abrir(a.id);else usar(i.antigo?{...i.antigo,capa:''}:EXEMPLO());}
  darVozes();pintar();
})},{troca:['roteiro'],area:'roteiro',ajuda:()=>window.OF.guia(aba==='montagem'?[{alvo:'.mo-ace',titulo:'Traga os sons',texto:'Importe do computador ou da biblioteca. Depois arraste o som para uma pista.'},{alvo:'.mo-tl',titulo:'Organize no tempo',texto:'Arraste os trechos para mudar de lugar e puxe as bordas para encurtar.'},{alvo:'.mo-pn',titulo:'Trilha embaixo da voz',texto:'A trilha baixa sozinha quando alguém fala e volta depois.'},{alvo:'.mo-mx',titulo:'Volumes',texto:'M silencia, S deixa só aquela pista tocando.'}]:aba==='revisao'?[{alvo:'.rv-ab',titulo:'Compare',texto:'Ouça só a locução ou a mistura inteira e escolha qual vai para o arquivo.'},{alvo:'.rv-sa',titulo:'Grave o arquivo',texto:'Escolha formato, nome e pasta. Nada é sobrescrito.'}]:aba==='voz'?[{alvo:'.gv1',titulo:'As vozes do roteiro',texto:'Clique em V1, V2 ou outra para escolher quem fala.'},{alvo:'.gv2',titulo:'Quem faz a voz',texto:'Ouça uma amostra e clique em Usar.'},{alvo:'.gv3',titulo:'Jeito de falar',texto:'Ritmo, tom e volume valem para todas as falas desta voz.'}]:[{alvo:'.vs1',titulo:'As vozes',texto:'Cada pessoa do roteiro tem uma cor. Use o + para trazer mais uma.'},{alvo:'.fs0',titulo:'O texto',texto:'Escreva a fala e aperte Enter para a próxima. Clique em V1 para trocar a voz e no tempo para marcar a entrada.'},{alvo:'.fe0',titulo:'Marcações',texto:'Selecione palavras e escolha pausa, pronúncia, tom, volume ou emoção.'},{alvo:'.sy0',titulo:'Sincronização',texto:'Arraste as falas para mudar quando cada uma entra. A parte clara mostra as vozes ao mesmo tempo.'},{alvo:'.au-gerar',titulo:'Gere a locução',texto:'As vozes ficam prontas e vão para a montagem.'}])});
})();
