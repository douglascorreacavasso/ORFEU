/* Estúdio, telas 23, 26 e 26b: exportar áudio, karaokê e vídeo de karaokê. */
(()=>{'use strict';
const {h,ico,tempo,pedir,capa,onda,menu,avisar,tentar,marcar,barra,escolherArquivos}=window.OF,S=window.OFEstudio,MS=window.OFMaster,som=S.som;
const Pj=()=>window.OFMusica.projeto,M=()=>window.OFMusica.pecas,E=()=>S.E,ver=()=>S.versaoAtiva()||{};
const num=(v,c=1)=>(v<0?'−':'')+Math.abs(v).toFixed(c).replace('.',',');
const ehVoz=p=>/^(voz|vocal)|vocais/i.test(p.nome),ehCoro=p=>/coro|backing|segunda voz/i.test(p.nome);
let pastaPadrao='';const pasta0=async()=>pastaPadrao||(pastaPadrao=(await pedir('estudio/pasta')).pasta);
const radio=(v,atual,ao,...c)=>h('button.rd1',{role:'radio','aria-checked':v===atual,class:v===atual?'on':'',onclick:()=>ao(v)},h('i'),h('span',null,...c));
const escolha=MS.escolha;
const campoPasta=(o,k)=>h('div.pt0',null,h('input',{type:'text','aria-label':'Pasta de destino',value:o[k]||pastaPadrao,onchange:e=>{o[k]=e.target.value.trim();S.guardar()}}),h('button',{'aria-label':'Escolher a pasta',onclick:tentar(async()=>{const r=await pedir('estudio/escolher-pasta',{});if(r.pasta){o[k]=r.pasta;S.guardar();S.pintar()}})},ico('pasta',28)));

/* ================= 23: exportar áudio */
const Q={wav:[[16,'16 bits'],[24,'24 bits'],[32,'32 bits']],flac:[[16,'16 bits'],[24,'24 bits']],mp3:[[128,'128 kbps'],[192,'192 kbps'],[256,'256 kbps'],[320,'320 kbps']]},NF={wav:'WAV (PCM)',flac:'FLAC',mp3:'MP3'};
const DICA={wav:'Sem perda nenhuma. Arquivo grande, bom para guardar ou mandar para outro programa.',flac:'Sem perda, com cerca de metade do tamanho do WAV.',mp3:'Menor e toca em qualquer aparelho. Perde um pouco de som.'};
function X(){const e=E(),a=new Date().getFullYear();return e.exportar??={conteudo:'mix',stems:null,formatos:[{on:true,tipo:'wav',qualidade:24,taxa:48000},{on:true,tipo:'flac',qualidade:24,taxa:48000},{on:true,tipo:'mp3',qualidade:320,taxa:48000}],tags:{titulo:Pj().titulo,artista:'ORFEU',album:Pj().titulo,genero:'',ano:String(a)},pasta:'',abrir:true,biblioteca:true,capa:true}}
let med={k:'',v:null},fila=null;
const GEN=['','MPB','Rock','Pop','Bossa nova','Samba','Sertanejo','Forró','Funk','Eletrônica','Hip hop','Jazz','Clássica','Trilha','Outro'];
const usaMaster=()=>E().mestre?.exportar&&E().mestre?.ligada;
const operacao=x=>x.conteudo==='instrumental'?{pistas:E().pistas.filter(p=>!ehVoz(p)&&!ehCoro(p))}:{};
async function produzir(op){const url=await S.misturar(op);return usaMaster()?(await pedir('estudio/master',{url,etapas:MS.cadeia(),previa:true,inteira:true})).url:url}
async function verificar(){
  const x=X(),k=JSON.stringify([S.paraMotor(operacao(x)),usaMaster()?MS.cadeia():0]);if(x.conteudo==='pistas'||med.k===k)return;med={k,v:null};
  try{const url=await produzir(operacao(x)),v=await pedir('estudio/medidas',{url});if(med.k===k){med.v=v;med.url=url}}catch(e){if(med.k===k)med.erro=e.message}if(S.tela==='exportar')S.pintar();
}
const taxaBytes=f=>f.tipo==='mp3'?f.qualidade*125:f.taxa*2*f.qualidade/8*(f.tipo==='flac'?.6:1);
const tamanho=b=>b>1e9?num(b/1e9)+' GB':Math.max(1,Math.round(b/1e6))+' MB';
function lista(){
  const x=X(),fs=x.formatos.filter(f=>f.on),ps=x.conteudo==='pistas'?E().pistas.filter(p=>!x.stems||x.stems.includes(p.id)).map(p=>p.nome):[x.conteudo==='instrumental'?'Instrumental':''];
  return ps.flatMap(p=>fs.map(f=>({nome:(x.tags.titulo||Pj().titulo)+(p?' - '+p:'')+'.'+f.tipo,f})));
}
async function exportar(){
  const x=X(),l=lista();if(!l.length){avisar('Marque pelo menos um formato.');return}
  fila={n:0,m:'Juntando as pistas…',l:l.map(()=>'espera')};S.pintar();
  try{
    let itens;if(x.conteudo==='pistas'){itens=[];const ps=E().pistas.filter(p=>!x.stems||x.stems.includes(p.id));for(const p of ps){fila.m='Preparando '+p.nome+'…';fila.ao?.();itens.push({url:await S.misturar({pistas:[{...p,mudo:false,solo:false}]}),nome:p.nome})}}
    else itens=[{url:await produzir(operacao(x)),nome:x.conteudo==='instrumental'?'Instrumental':''}];
    const r=await pedir('estudio/exportar',{nome:x.tags.titulo||Pj().titulo,pasta:x.pasta||pastaPadrao,itens,formatos:x.formatos.filter(f=>f.on),capa:x.capa?Pj().capa:'',tags:x.tags,abrir:x.abrir,biblioteca:x.biblioteca&&x.conteudo==='mix'?itens[0].url:'',letra:ver().letra||Pj().letra||''});
    const f=await S.esperar(r.job,j=>{const n=Math.floor((j.progresso||0)/100*l.length+.001);fila.l=fila.l.map((_,i)=>i<n?'ok':i===n?'vai':'espera');fila.m=j.mensagem||'Gravando…';fila.ao?.()});
    fila={fim:true,l:l.map(()=>'ok'),nomes:f.arquivos.map(a=>a.arquivo),m:'Gravado em '+f.pasta};avisar(f.arquivos.length===1?'Arquivo gravado em '+f.pasta:f.arquivos.length+' arquivos gravados em '+f.pasta);
  }catch(e){fila={erro:true,l:l.map(()=>'erro'),m:e.message};throw e}finally{S.pintar()}
}
const subAbas=on=>h('div.sb0',null,h('button.of-b2',{onclick:()=>S.ir(on==='exportar'?'master':'karaoke')},ico('seta',26,2.4),on==='exportar'?'Voltar à masterização':'Voltar ao karaokê'),h('span.of-risco'),h('button.sa0',{class:on==='exportar'?'on':'','aria-current':on==='exportar',onclick:()=>S.ir('exportar')},ico('ondas',28),'Exportar áudio'),h('button.sa0',{class:on==='video'?'on':'','aria-current':on==='video',onclick:()=>S.ir('video')},ico('filme',28),'Vídeo de karaokê'));
function telaExportar(){
  const x=X(),T=som.fim(),m=fn=>{fn();if(fila?.fim||fila?.erro)fila=null;S.guardar();S.pintar()},l=lista(),bytes=l.reduce((s,i)=>s+taxaBytes(i.f)*T,0),ocupado=fila&&!fila.fim&&!fila.erro;
  if(!pastaPadrao)pasta0().then(()=>S.tela==='exportar'&&S.pintar()).catch(()=>{});setTimeout(verificar,50);
  const tag=(k,n,c)=>h('label',null,n,c||h('input',{type:'text',value:x.tags[k],maxLength:200,onchange:e=>m(()=>{x.tags[k]=e.target.value.trim()})})),v=x.conteudo==='pistas'?null:med.v;
  const linhas=h('div.lq1',null,l.map((i,n)=>{const e=h('span.es0');const pinta=()=>{const s=fila?.l[n];e.className='es0 '+(s||'pronto');e.replaceChildren(...(s==='vai'?['Gravando…']:s==='espera'?['Na vez']:s==='erro'?['Não gravou']:[ico('certo',22,3),s==='ok'?'Gravado':'Pronto']))};pinta();i.pinta=pinta;return h('div.ln0',null,h('span',null,n+1),h('span.nm0',null,ico('ondas',24),h('b.of-corta',null,fila?.nomes?.[n]||i.nome)),h('span',null,`${i.f.tipo.toUpperCase()} (${Q[i.f.tipo].find(q=>q[0]===i.f.qualidade)?.[1]} / ${num(i.f.taxa/1000,i.f.taxa%1000?1:0)} kHz)`),h('span',null,tempo(T,true)),e)})),msg=h('p.mg0',{role:'status'},fila?.m||'Arquivos que serão gerados nesta exportação:');
  if(fila)fila.ao=()=>{msg.textContent=fila.m;l.forEach(i=>i.pinta())};
  S.raiz.replaceChildren(h('div.mu.es.dn.ex',null,S.cabDenso(),subAbas('exportar'),h('div.g23',null,
    h('section.of-painel',null,h('h2',null,ico('camadas',28),'Conteúdo'),h('p',null,'Selecione o que será exportado:'),radio('mix',x.conteudo,v=>m(()=>{x.conteudo=v}),h('b',null,'Mixagem final (estéreo)'),h('small',null,usaMaster()?'Todas as pistas, com efeitos e masterização.':'Todas as pistas e efeitos, sem masterização.')),radio('instrumental',x.conteudo,v=>m(()=>{x.conteudo=v}),h('b',null,'Instrumental (estéreo)'),h('small',null,'Versão sem as vozes.')),radio('pistas',x.conteudo,v=>m(()=>{x.conteudo=v}),h('b',null,'Pistas separadas'),h('small',null,'Cada pista em um arquivo.')),
      h('div.ps1',{class:x.conteudo==='pistas'?'':'des'},E().pistas.map(p=>h('div',{style:`--c:${p.cor}`},marcar('',!x.stems||x.stems.includes(p.id),on=>m(()=>{const t=x.stems||E().pistas.map(q=>q.id);x.stems=on?[...t,p.id]:t.filter(i=>i!==p.id);x.conteudo='pistas'})),ico('ondas',26),h('span.of-corta',null,p.nome))))),
    h('section.of-painel',null,h('h2',null,ico('arqSom',28),'Formatos'),h('p',null,'Marque um ou mais formatos:'),h('div.fm0',null,x.formatos.map((f,i)=>h('div',{class:f.on?'':'des'},marcar('',f.on,v=>m(()=>{f.on=v})),escolha(Object.entries(NF),f.tipo,v=>m(()=>{f.tipo=v;f.qualidade=Q[v].at(v==='mp3'?-1:1)[0];if(v==='mp3'&&f.taxa>48000)f.taxa=48000}),'Formato '+(i+1)),escolha(Q[f.tipo],f.qualidade,v=>m(()=>{f.qualidade=+v}),'Qualidade'),escolha([[44100,'44,1 kHz'],[48000,'48 kHz'],...(f.tipo==='mp3'?[]:[[96000,'96 kHz']])],f.taxa,v=>m(()=>{f.taxa=+v}),'Taxa'),h('button',{'aria-label':'Sobre '+NF[f.tipo],title:DICA[f.tipo],onclick:()=>avisar(DICA[f.tipo])},ico('info',26))))),
      h('div.cm1',null,h('div.cp0',null,h('h3',null,ico('imagem',26),'Capa'),h('div',null,x.capa?capa({nome:Pj().titulo,capa:Pj().capa}):h('div.of-nada',null,'Sem capa'),h('div.cb1',null,h('button.of-b2',{onclick:tentar(async()=>{x.capa=true;await M().trocarCapa()})},ico('pasta',24),'Alterar'),h('button.of-b2',{onclick:()=>window.irPara('bibliotecaR5')},ico('recortar',24),'Recortar'),h('button.of-b2',{onclick:()=>m(()=>{x.capa=!x.capa})},ico(x.capa?'lixo':'mais',24),x.capa?'Remover':'Usar')))),
        h('div.mt0',null,h('h3',null,ico('etiqueta',26),'Informações'),tag('titulo','Título'),tag('artista','Artista'),tag('album','Álbum'),tag('genero','Gênero',escolha((GEN.includes(x.tags.genero)?GEN:[...GEN,x.tags.genero]).map(g=>[g,g||'Sem gênero']),x.tags.genero,v=>m(()=>{x.tags.genero=v}),'Gênero')),tag('ano','Ano')))),
    h('section.of-painel.vf0',null,h('h2',null,ico('ondas',28),'Verificação'),h('div.vf1',null,h('div',null,h('p',null,med.erro&&x.conteudo!=='pistas'?med.erro:'Som que vai para o arquivo:'),h('div.dn0',null,h('div',null,'Pico (dBTP)',h('b',null,v?v.pico==null?'−∞':num(v.pico):x.conteudo==='pistas'?'—':'…')),h('div',null,'Volume (LUFS)',h('b',null,v?v.lufs==null?'−∞':num(v.lufs):x.conteudo==='pistas'?'—':'…'))),h('div.lv0',null,ico('relogio',26),'Duração',h('b',null,tempo(T,true))),h('div.lv0',null,ico('disco',26),l.length===1?'Espaço (1 arquivo)':`Espaço (${l.length} arquivos)`,h('b',null,'≈ '+tamanho(bytes)))),h('div.vu0',null,h('div.vl0',null,h('span'),h('span',null,'L'),h('span',null,'R')),h('div.vb0',null,h('div.vt0',null,[0,-6,-12,-18,-24,-36,-48,-60].map(t=>h('span',{style:`top:${(1-MS.nivel(t))*100}%`},t?'−'+-t:'0'))),[0,1].map(i=>h('i',{style:`--n:${MS.nivel(v?.niveis[i])}`}))))),
      h('div.lv0.sm',null,ico('pasta',26),'Pasta de destino:'),campoPasta(x,'pasta'),marcar('Abrir a pasta ao concluir',x.abrir,v=>m(()=>{x.abrir=v})),marcar('Guardar também na Biblioteca',x.biblioteca,v=>m(()=>{x.biblioteca=v})))),
    h('section.of-painel.fl0',null,h('h2',null,ico('lista',26),'Fila de exportação'),h('div.fl1',null,h('div',null,msg,h('div.tq0',null,h('div.ln0.cab',null,['#','Arquivo','Formato','Duração','Estado'].map(t=>h('span',null,t))),linhas)),h('button.of-b1.gx0',{disabled:ocupado||!l.length,onclick:tentar(exportar)},ico('baixar',34),ocupado?'Exportando…':l.length===1?'Exportar 1 arquivo':`Exportar ${l.length} arquivos`)))));
}

/* ================= 26: karaokê */
function K(){return E().karaoke??={voz:0,coros:1,inst:1,tom:0,vel:1,video:{fundo:'preto',videoUrl:'',fonte:'Segoe UI Semibold',ativa:'#00f5b0',letra:'#ffffff',som:'coros',mudo:false,saida:'mp4',fps:30,altura:1080,formato:'16:9',pasta:'',abrir:true}}}
const linhas=()=>(ver().linhas||[]).filter(l=>l.fim>l.inicio).sort((a,b)=>a.inicio-b.inicio);
const fatores=k=>Object.fromEntries(E().pistas.map(p=>[p.id,ehVoz(p)?k.voz:ehCoro(p)?k.coros:k.inst]));
let mapas={};
async function aplicar(){
  const k=K(),tom=k.tom;som.ajustar({fator:fatores(k),vel:k.vel,mapa:mapas[tom]||{}});som.acertar();
  if(tom&&!mapas[tom]?.pronto){const us=[...new Set(E().clips.map(c=>c.url))],m=mapas[tom]={};const toca=som.tocando;if(toca)som.parar();avisar('Mudando o tom…');for(const u of us)m[u]=(await pedir('estudio/transpor',{url:u,tom,velocidade:1})).url;m.pronto=true;if(E()&&K().tom===tom){som.ajustar({fator:fatores(K()),vel:K().vel,mapa:m});avisar('Tom pronto.');if(toca)som.tocar()}}
}
/* letra pintada no tempo: a parte já cantada muda de cor */
const encolher=t=>Math.max(.4,Math.min(1,17/Math.max(1,...t.split(/\s+/).map(p=>p.length)),34/Math.max(1,t.length)));
function letreiro(n,estilo={}){
  const el=h('div.lt1',{'aria-live':'off'});let ant=-2,ls=linhas(),spans=[];
  el.andar=t=>{let i=ls.findIndex(l=>t<l.fim+.25);if(i<0)i=ls.length;if(i!==ant){ant=i;spans=ls.slice(i,i+n).map(l=>h('p',{style:'--f:'+encolher(l.texto)},h('span',{'data-t':l.texto,style:estilo.letra?`color:${estilo.letra}`:''},l.texto,h('i',{style:estilo.ativa?`color:${estilo.ativa}`:'','aria-hidden':'true'},l.texto))));el.replaceChildren(...(ls.length?spans:[h('p.sem',null,'A letra desta música ainda não tem tempos.')]))}
    const l=ls[i];if(l&&spans[0])spans[0].firstChild.style.setProperty('--p',Math.max(0,Math.min(1,(t-l.inicio)/(l.fim-l.inicio)))*100+'%')};
  el.dataset.agora='';return el;
}
const tela0=e=>document.fullscreenElement?document.exitFullscreen():e.requestFullscreen?.().catch(()=>avisar('Não consegui abrir em tela cheia.',true));
function telaKaraoke(){
  const k=K(),um=E().pistas.length<2,temCoro=E().pistas.some(ehCoro);aplicar().catch(e=>avisar(e,true));
  const lin=(c,n,des)=>{const o=h('output',null,Math.round(k[c]*100)+'%'),b=barra(k[c],v=>{k[c]=Math.round(v*100)/100;o.textContent=Math.round(v*100)+'%';som.ajustar({fator:fatores(k),vel:k.vel,mapa:mapas[k.tom]||{}});som.acertar();S.guardar()},n);return h('div.kv0',{class:des?'des':'',title:des||''},h('div',null,h('span',null,n),o),b)};
  const mais=(c,n,ps,lo,hi,mo)=>h('div.ks0',null,h('span',null,n),h('div',null,h('button',{'aria-label':'Diminuir '+n,onclick:()=>{k[c]=Math.max(lo,+(k[c]-ps).toFixed(2));S.guardar();S.pintar()}},ico('menos',30,2.6)),h('b',null,mo(k[c])),h('button',{'aria-label':'Aumentar '+n,onclick:()=>{k[c]=Math.min(hi,+(k[c]+ps).toFixed(2));S.guardar();S.pintar()}},ico('mais',30,2.6))));
  const palco=h('div.pk0',null,h('div.lz0',{'aria-hidden':'true'},Array.from({length:6},(_,i)=>h('i',{class:'f'+i}))),letreiro(3),h('button.fs1',{'aria-label':'Tela cheia',onclick:()=>tela0(palco)},ico('ampliar',34)));
  S.raiz.replaceChildren(h('div.mu.es.ka',null,h('div.mu-cab.es-cab',null,h('button.cp',{'aria-label':'Trocar a capa',onclick:tentar(M().trocarCapa)},capa({nome:Pj().titulo,capa:Pj().capa})),h('span.of-risco'),h('div.tit.longo',null,h('b.of-corta.nk0',null,Pj().titulo),h('span.sub.of-corta',null,Pj().estilo||'')),h('span.of-risco'),M().seg([['compor','Compor'],['editar','Editar versão'],['estudio','Estúdio']],'estudio',i=>{if(i!=='estudio'){window.irPara('compositor');M().irPasso(i)}},'','Etapas da música'),h('span.of-risco'),h('button.of-b1',{onclick:()=>S.ir('multi')},ico('seta',32,2.6),'Voltar às pistas')),
    h('div.g26',null,h('section.of-painel.kp0',null,h('h2',null,h('span.qi',null,ico('mic',34)),'Multipistas › Karaokê'),palco),h('aside.of-painel.ka0',null,h('h2',null,h('span.qi',null,ico('ajustes',34)),'Acompanhamento'),um?h('p',null,'Esta música está em uma pista só. Separe as pistas para baixar a voz.'):null,lin('voz','Voz principal',um&&'Separe as pistas primeiro'),temCoro&&lin('coros','Coros'),lin('inst','Instrumental'),h('hr'),h('div.kt0',null,mais('tom','Tom',1,-12,12,v=>v?(v>0?'+':'−')+Math.abs(v):'0'),h('span.of-risco'),mais('vel','Velocidade',.05,.5,1.5,v=>String(v).replace('.',',')+'×')),!linhas().length&&h('button.of-b2',{onclick:()=>{window.irPara('compositor');M().irPasso('editar')}},'Sincronizar a letra'),h('button.of-b1.kx0',{onclick:()=>S.ir('video')},ico('baixar',40),'Exportar karaokê')))));
}

/* ================= 26b: vídeo de karaokê */
let trabalho=null;
const NS={coros:'Instrumental e coros',inst:'Só instrumental',tudo:'Música completa'};
function fatorVideo(p,v,k){return v.som==='tudo'?1:ehVoz(p)?0:ehCoro(p)?(v.som==='coros'?1:0):1}
async function gravarVideo(){
  const k=K(),v=k.video,ls=linhas();if(!ls.length)throw Error('Sincronize a letra antes, em Editar versão.');if(v.fundo==='video'&&!v.videoUrl)throw Error('Escolha o vídeo de fundo.');
  trabalho={p:0,m:'Preparando o som…'};S.pintar();
  try{let url=await S.misturar(v.mudo?{}:{fator:p=>fatorVideo(p,v,k)});url=(await pedir('estudio/transpor',{url,tom:k.tom,velocidade:k.vel})).url;
    const r=await pedir('estudio/video',{url,linhas:ls.map(l=>({inicio:l.inicio/k.vel,fim:l.fim/k.vel,texto:l.texto})),formato:v.formato,altura:v.altura,fps:v.fps,fundo:v.fundo,video:v.videoUrl,fonte:v.fonte,cor_ativa:v.ativa,cor_letra:v.letra,duracao:som.fim()/k.vel,sem_audio:v.mudo,saida:v.saida,nome:Pj().titulo,pasta:v.pasta||pastaPadrao,abrir:v.abrir});
    trabalho.job=r.job;const f=await S.esperar(r.job,j=>{if(!trabalho)return;trabalho.p=j.progresso||0;trabalho.m=j.mensagem||'Gravando o vídeo';trabalho.ao?.()});avisar('Vídeo gravado em '+f.pasta+': '+f.arquivos[0].arquivo);
  }finally{trabalho=null;S.pintar()}
}
function telaVideo(){
  const k=K(),v=k.video,T=som.fim(),m=fn=>{fn();S.guardar();S.pintar()};if(!pastaPadrao)pasta0().catch(()=>{});
  som.ajustar({fator:Object.fromEntries(E().pistas.map(p=>[p.id,v.mudo?0:fatorVideo(p,v,k)])),vel:k.vel,mapa:mapas[k.tom]||{}});som.acertar();
  const [a,b]=v.formato.split(':').map(Number),let1=letreiro(2,{ativa:v.ativa,letra:v.letra});let1.style.fontFamily=`"${v.fonte}",Figtree,sans-serif`;
  const quadro=h('div.qv0',{class:v.fundo,style:`--r:${a}/${b}`},v.fundo==='video'&&v.videoUrl&&h('video',{src:v.videoUrl,muted:true,loop:true}),let1),vd=quadro.querySelector('video');if(vd){vd.muted=true;vd.dataset.agora='';vd.andar=t=>{const d=vd.duration||1,x=t%d;if(Math.abs(vd.currentTime-x)>.3)vd.currentTime=x;if(som.tocando&&vd.paused)vd.play().catch(()=>{});else if(!som.tocando&&!vd.paused)vd.pause()}}
  const pos=barra(0,x=>som.ir(x*T),'Posição');pos.dataset.agora='';pos.andar=t=>pos.valor(t/T);
  const cor=(kk,n)=>h('label.co1',null,n,h('span',null,h('input',{type:'color',value:v[kk],'aria-label':n,onchange:e=>m(()=>{v[kk]=e.target.value})}),ico('baixo',18,2.6)));
  const ag=h('div.es-agora',{'data-agora':''},h('b'));ag.andar=t=>{ag.style.left=t/T*100+'%'};const ps=[5,10,15,30,60].find(s=>T/s<=11)||60;
  const inst=E().pistas.find(p=>!ehVoz(p))||E().pistas[0],olho=(on,ao,n)=>h('button',{'aria-pressed':on,'aria-label':n,title:n,onclick:ao},ico(on?'olho':'olhoFechado',26));
  const bt=h('button.of-b1.ev0',{disabled:!!trabalho,onclick:tentar(gravarVideo)}),pinta=()=>{bt.replaceChildren(...(trabalho?[trabalho.m+' '+Math.round(trabalho.p)+'%']:[ico('subir',34),'Exportar '+v.saida.toUpperCase()]));bt.style.setProperty('--n',(trabalho?.p||0)+'%')};if(trabalho)trabalho.ao=pinta;pinta();
  S.raiz.replaceChildren(h('div.mu.es.dn.ex.vi',null,S.cabDenso(),subAbas('video'),h('div.g26b',null,h('div.vc0',null,h('div.qx0',null,quadro),
      h('div.tb1',null,S.botaoPP(30),h('button',{'aria-label':'Parar e voltar ao início',onclick:()=>{som.parar();som.ir(0)}},ico('pararQ',24)),h('output.es-relogio'),pos,escolha([['16:9','16:9'],['9:16','9:16'],['1:1','1:1'],['4:3','4:3']],v.formato,x=>m(()=>{v.formato=x}),'Formato da tela'),h('button',{'aria-label':'Tela cheia',onclick:()=>tela0(quadro)},ico('ampliar',28))),
      h('div.of-painel.lk0',null,h('div.ld0',null,h('span'),h('div.tp0',{onpointerdown:e=>{const r=e.currentTarget.getBoundingClientRect();som.ir((e.clientX-r.left)/r.width*T)}},Array.from({length:Math.floor(T/ps+.01)+1},(_,i)=>h('span',{style:`left:${i*ps/T*100}%`},tempo(i*ps))))),
        h('div.ld0',null,h('span',null,ico('texto',26),'Letra'),h('div.lw1',null,linhas().map(l=>h('button',{title:l.texto,style:`left:${l.inicio/T*100}%;width:${(l.fim-l.inicio)/T*100}%`,onclick:()=>som.ir(l.inicio)},(l.fim-l.inicio)/T>.05&&h('span.of-corta',null,l.texto))))),
        h('div.ld0',null,h('span',null,ico('nota',26),NS[v.som].split(' ')[0]==='Música'?'Música':'Instrumental',olho(!v.mudo,()=>m(()=>{v.mudo=!v.mudo}),v.mudo?'Colocar som':'Tirar o som')),h('div.lw1.in',{class:v.mudo?'des':''},E().clips.filter(c=>c.pista===inst.id).map(c=>h('div',{style:`left:${c.inicio_ms/10/T}%;width:${c.duracao_ms/10/T}%`},onda(c.url,{n:Math.max(20,Math.min(300,Math.round(c.duracao_ms/1000/T*230))),cor:'#00f5dc',grosso:.6,de:c.recorte_ms/1000,ate:(c.recorte_ms+c.duracao_ms)/1000}))))),h('div.lg2',null,ag))),
    h('aside.of-painel.op0',null,h('h2',null,ico('subir',30),'Exportar karaokê'),h('div.o1',null,h('h3',null,ico('imagem',28),'Fundo'),h('div.r3',{role:'radiogroup'},[['preto','Preto'],['verde','Verde chroma'],['video','Vídeo']].map(([i,n])=>radio(i,v.fundo,x=>{if(x==='video'&&!v.videoUrl)escolherVideo();else m(()=>{v.fundo=x})},n))),v.fundo==='video'&&h('button.of-b2.tv',{onclick:()=>escolherVideo()},ico('filme',24),'Trocar o vídeo')),
      h('div.o1.o2',null,h('label',null,h('h3',null,h('em',null,'Aa'),'Fonte'),escolha(['Segoe UI Semibold','Segoe UI','Arial','Verdana','Georgia','Trebuchet MS','Impact'].map(f=>[f,f]),v.fonte,x=>m(()=>{v.fonte=x}),'Fonte')),cor('ativa','Cor ativa'),cor('letra','Cor da letra')),
      h('div.o1',null,h('h3',null,ico('ondas',28),'Som'),escolha(Object.entries(NS),v.som,x=>m(()=>{v.som=x}),'Som do vídeo'),marcar('Somente letra, sem áudio',v.mudo,x=>m(()=>{v.mudo=x}))),
      h('div.o1.o3',null,h('label',null,h('h3',null,ico('filme',28),'Saída'),escolha([['mp4','MP4'],['mkv','MKV']],v.saida,x=>m(()=>{v.saida=x}),'Saída')),h('label',null,h('h3',null,'Quadros'),escolha([24,25,30,60].map(f=>[f,f+' fps']),v.fps,x=>m(()=>{v.fps=+x}),'Quadros por segundo'))),
      h('div.o1',null,h('h3',null,ico('monitor',28),'Resolução'),h('div.rs0',{role:'radiogroup'},[[720,'720p'],[1080,'1080p'],[2160,'4K'],[4320,'8K']].map(([n,t])=>h('button',{role:'radio','aria-checked':v.altura===n,class:v.altura===n?'on':'',title:n===4320?'8K demora bem mais e gera um arquivo grande':'',onclick:()=>m(()=>{v.altura=n})},t)))),
      h('div.o1.pz',null,campoPasta(v,'pasta')),bt))));
}
const escolherVideo=()=>escolherArquivos('video/*,.mkv,.mov,.avi',false,tentar(async([f])=>{const c=new FormData();c.append('arquivo',f);avisar('Trazendo o vídeo…');const r=await pedir('estudio/video-fundo',c),v=K().video;v.videoUrl=r.url;v.fundo='video';S.guardar();S.pintar()}));
Object.assign(S.TELAS,{exportar:telaExportar,karaoke:telaKaraoke,video:telaVideo});
S.aoSair(t=>{if(!['karaoke','video'].includes(t))som.ajustar(null)});
})();
