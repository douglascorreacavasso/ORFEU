/* Estúdio: telas 19 a 21 do guia. Multipistas (com mesa e automação juntas ou em vista ampliada), mixagem e automação. */
(()=>{'use strict';
const {h,ico,tempo,pedir,outro,onda,capa,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra}=window.OF;
const {criarSom,valorEm}=window.OFSom,som=criarSom(),M=()=>window.OFMusica.pecas,Pj=()=>window.OFMusica.projeto;
const CORES=['#00f5dc','#d58cff','#ffa63d','#4dabff','#ff7ac2','#8eff6b','#ffd84d','#ff7b6b'];
const COR={vocals:0,guitar:2,bass:3,drums:4,other:5,piano:6};
const NOMEFX={eq:'Equalizador',compressor:'Compressor',reverb:'Reverb',delay:'Delay',gate:'Porta de ruído',deesser:'Suavizar "s"',limiter:'Limitador'};
const PARAMS={hz:['Frequência','Hz'],db:['Ganho','dB'],q:['Largura (Q)',''],threshold_db:['Limiar','dB'],ratio:['Razão',':1'],attack_ms:['Ataque','ms'],release_ms:['Soltura','ms'],makeup_db:['Ganho de saída','dB'],range_db:['Redução','dB'],ms:['Tempo','ms'],feedback:['Repetição','%'],mix:['Mistura','%'],room:['Tamanho','%'],ceiling_db:['Teto','dB']};
const AUTOS={ganho_db:['Volume',-60,12,'dB'],balanco:['Panorama',-1,1,''],reverb:['Reverb',0,1,'%']};
const num=(v,c=1)=>(v<0?'−':v>0?'+':'')+Math.abs(v).toFixed(c).replace('.',','),semSinal=(v,c=0)=>v.toFixed(c).replace('.',',');
const db=v=>v<=-60?'−∞ dB':(Math.abs(v)<.05?'0,0':num(v))+' dB';
const mostra=(k,v)=>{const u=PARAMS[k][1];return u==='%'?Math.round(v*100)+'%':u==='dB'?(v<0?'−':v>0?'+':'')+semSinal(Math.abs(v),v%1?1:0)+' dB':u===':1'?semSinal(v,v%1?1:0)+':1':u==='Hz'&&v>=1000?semSinal(v/1000,2)+' kHz':semSinal(v,v%1?1:0)+(u?' '+u:'')};
/* quem toca agora: as pistas ou, na masterização, a comparação A/B */
let tp=som;
let raiz,tela='multi',E=null,catalogo=null,sel='',clip='',param='ganho_db',param2='reverb',ponto=null,fxAberto=null,ferramenta='cursor',copia=null,ima=true,grade=true,passado=[],futuro=[],limpar=[];
const id=p=>p+Math.random().toString(36).slice(2,9);
const pista=()=>sel==='master'?E.master:E.pistas.find(p=>p.id===sel)||E.pistas[0];
const cor=p=>p===E.master?'#f2f6f7':p.cor;

/* ---------- guardar, desfazer */
const foto=()=>JSON.stringify([E.pistas,E.clips,E.master,E.mestre]);
let antes='';
function guardar(){Pj().estudio=E;M().mudou()}
/* chama antes de mexer; gestos longos (arrastar) chamam uma vez só */
function marco(){antes=foto()}
function feito(refaz=true){const f=foto();if(antes&&f!==antes){passado.push(antes);if(passado.length>60)passado.shift();futuro=[]}antes='';som.acertar();guardar();if(refaz)pintar()}
const mudar=(fn,refaz=true)=>{marco();fn();feito(refaz)};
function voltar(de,para){if(!de.length)return;para.push(foto());[E.pistas,E.clips,E.master,E.mestre]=JSON.parse(de.pop());som.acertar();guardar();pintar()}
const desfazer=()=>voltar(passado,futuro),refazer=()=>voltar(futuro,passado);

/* ---------- montar a partir da música */
const padraoFx=(tipo,ativo=true,params={})=>({tipo,ativo,chave:'',params:{...Object.fromEntries(Object.entries(catalogo[tipo].params).map(([k,v])=>[k,v[0]])),...params}});
const novaPista=(nome,c)=>({id:id('p'),nome:nome.slice(0,120),cor:CORES[c%CORES.length],ganho_db:0,balanco:0,mudo:false,solo:false,automacao:{},fx:[padraoFx('eq',false),padraoFx('compressor',false,{threshold_db:-18,ratio:3}),padraoFx('reverb',false),padraoFx('delay',false)]});
const novoEstudio=v=>({v:1,url:v?.url||'',pistas:[],clips:[],master:{id:'master',nome:'Master',ganho_db:0,balanco:0,mudo:false,solo:false,automacao:{},fx:[padraoFx('limiter',true)]},secoes:v?.secoes||[],bpm:Pj().bpm||120,compasso:4,zoom:0});
function porClip(p,f,inicio=0){E.clips.push({id:id('c'),pista:p.id,nome:p.nome,url:f.url,identidade:f.identidade,fonte_ms:f.duracao_ms,inicio_ms:inicio,recorte_ms:0,duracao_ms:Math.min(f.duracao_ms,300000-inicio),fade_in_ms:0,fade_out_ms:0,ganho_db:0,warp:[]})}
const versaoAtiva=()=>{const p=Pj();return p?.versoes[p.ativa]||p?.versoes[0]||null};
async function esperar(job,ao){for(;;){await new Promise(r=>setTimeout(r,900));const j=await outro('/api/fila/status?id='+job);ao?.(j);if(j.estado==='ok')return j.resultado;if(j.estado==='erro'||j.estado==='cancelado')throw Error(j.erro||'Cancelado.')}}
let separando=null;
async function separar(){
  const v=versaoAtiva(),dono=Pj();if(!v)return;separando={url:v.url,p:0,m:'Preparando…'};pintar();
  try{let r=await pedir('estudio/separar',{url:v.url});if(r.job)r=await esperar(r.job,j=>{if(separando){separando.p=j.progresso;separando.m=j.mensagem||'Separando…';separando.ao?.()}});
    const e=novoEstudio(v),certo=Pj()===dono;for(const x of r.pistas.filter(x=>!x.vazia)){const p=novaPista(x.nome,COR[x.tipo]??5);e.pistas.push(p);const velho=E;E=e;porClip(p,x);E=velho}
    if(!e.pistas.length)throw Error('Nenhuma pista com som foi encontrada.');dono.estudio=e;if(certo){usar(e);guardar()}
  }finally{separando=null;pintar()}
}
async function semSeparar(){const v=versaoAtiva();const f=await outro('/api/arranjo/fonte',{url:v.url});const e=novoEstudio(v);E=e;const p=novaPista('Música completa',0);e.pistas.push(p);porClip(p,f);usar(e);guardar();pintar()}
function usar(e){E=e;passado=[];futuro=[];clip='';ponto=null;sel=e?.pistas[0]?.id||'';som.usar(e)}
async function adicionar(f,nome,inicio){const p=novaPista(nome||f.nome,E.pistas.length);marco();E.pistas.push(p);porClip(p,f,inicio);sel=p.id;feito()}
function novaPistaMenu(b){menu(b,[{nome:'Som da biblioteca',icone:'pasta',acao:tentar(daBiblioteca)},{nome:'Arquivo do computador',icone:'subir',acao:importar},{nome:'Pista vazia',icone:'mais',acao:()=>mudar(()=>{const p=novaPista('Pista '+(E.pistas.length+1),E.pistas.length);E.pistas.push(p);sel=p.id})}])}
const cabe=()=>{if(E.pistas.length>=16){avisar('O estúdio aceita até 16 pistas.',true);return false}return true};
const importar=()=>{if(!cabe())return;escolherArquivos('audio/*,video/*,.flac,.opus,.m4a,.aiff,.wma,.mkv',false,tentar(async([a])=>{const c=new FormData();c.append('arquivo',a);avisar('Trazendo o arquivo…');const r=await outroArquivo(c);const f=await outro('/api/arranjo/fonte',{url:r.url});await adicionar(f,a.name.replace(/\.[^.]+$/,''),0)}))};
async function outroArquivo(c){const r=await pedir('estudio/importar',c);return r}
async function daBiblioteca(){
  if(!cabe())return;const b=await M().sonsDaBiblioteca(),campo=h('input',{type:'text',placeholder:'Buscar som'}),area=h('div.mu-abrir');
  const ver=()=>area.replaceChildren(...b.trabalhos.filter(x=>x.nome.toLowerCase().includes(campo.value.toLowerCase())).slice(0,200).map(x=>h('button',{onclick:tentar(async()=>{const f=await outro('/api/arranjo/fonte',{url:x.url});d.close();await adicionar(f,x.nome,0)})},capa({nome:x.nome,capa:x.capa}),h('b.of-corta',null,x.nome),h('span',null,tempo(x.duracao)))));
  const d=dialogo('Adicionar som da biblioteca',campo,area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')));campo.oninput=ver;ver();
}
/* o que o motor do programa recebe */
function paraMotor({pistas:quais,fator=()=>1}={}){
  const m=E.master,db=p=>20*Math.log10(Math.max(.001,fator(p))),lim=v=>Math.max(-60,Math.min(12,v)),limpa=f=>f.map(({tipo,ativo,params})=>({tipo,ativo,params,chave:''}));
  const pistas=(quais||E.pistas).filter(p=>fator(p)>0).map(p=>({id:p.id,nome:p.nome,ganho_db:lim(p.ganho_db+db(p)),balanco:p.balanco,mudo:p.mudo,solo:p.solo,bus:'master',fx:limpa(comReverb(p)),automacao:Object.fromEntries(Object.entries(p.automacao).filter(([,c])=>c?.length).map(([k,c])=>[k,c.map(({ms,valor})=>({ms,valor:k==='ganho_db'?lim(valor+db(p)):valor}))]))}));
  return {titulo:Pj().titulo.slice(0,120),pistas,clips:E.clips.filter(c=>pistas.some(p=>p.id===c.pista)).map(({fonte_ms,...c})=>c),buses:[{id:'master',nome:'Master',ganho_db:m.ganho_db,balanco:m.balanco,fx:limpa(m.fx)}],tail_ms:0};
}
/* automação de reverb liga o efeito sozinha */
const comReverb=p=>p.automacao.reverb?.length&&!p.fx.some(f=>f.tipo==='reverb'&&f.ativo)?[...p.fx.filter(f=>f.tipo!=='reverb'),padraoFx('reverb',true,{mix:0})]:p.fx;
async function misturar(op){const projeto=paraMotor(op);if(!projeto.clips.length)throw Error('Não há som nas pistas escolhidas.');return (await pedir('estudio/mixar',{projeto})).url}

/* ---------- peças */
function giro(valor,{min=-1,max=1,padrao=0,tam=62,c='#dfe9ec',rotulo,ao}){
  const ang=v=>-135+270*(v-min)/(max-min),b=h('div.es-giro',{role:'slider',tabIndex:0,'aria-label':rotulo,'aria-valuemin':min,'aria-valuemax':max,style:`--t:${tam}px;--c:${c}`,title:rotulo+'. Arraste para cima ou para baixo; dois cliques voltam ao padrão.'},h('i'));
  const por=v=>{valor=Math.max(min,Math.min(max,v));b.style.setProperty('--a',ang(valor)+'deg');b.style.setProperty('--p',(valor-min)/(max-min));b.setAttribute('aria-valuenow',valor.toFixed(2))};por(valor);b.por=por;
  const vai=(v,fim)=>{por(v);ao(valor,fim)};
  b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);marco();let y=e.clientY,v=valor;b.onpointermove=m=>{v+=(y-m.clientY)*(max-min)/220;y=m.clientY;vai(v)};b.onpointerup=()=>{b.onpointermove=b.onpointerup=null;ao(valor,true)}};
  b.ondblclick=()=>{marco();vai(padrao,true)};b.onkeydown=e=>{const d={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(d){e.preventDefault();marco();vai(valor+d*(max-min)/40,true)}};
  return b;
}
/* régua da mesa: 6 dB por marca até −24, e a última até o silêncio */
const REGUA=[12,6,0,-6,-12,-18,-24,-60];
const altura=v=>{for(let i=1;i<REGUA.length;i++)if(v>=REGUA[i])return (i-1+(REGUA[i-1]-v)/(REGUA[i-1]-REGUA[i]))/(REGUA.length-1);return 1};
const daAltura=y=>{const u=Math.max(0,Math.min(1,y))*(REGUA.length-1),i=Math.min(REGUA.length-2,Math.floor(u));return REGUA[i]+(REGUA[i+1]-REGUA[i])*(u-i)};
function fader(p,ao){
  const c=h('b'),f=h('i'),t=h('div.es-fader',{role:'slider',tabIndex:0,'aria-label':'Volume de '+p.nome,'aria-valuemin':-60,'aria-valuemax':12,style:`--c:${cor(p)}`},f,c);
  const por=v=>{const y=altura(v)*100;c.style.top=y+'%';f.style.top=y+'%';t.setAttribute('aria-valuenow',v.toFixed(1));t.setAttribute('aria-valuetext',db(v))};por(p.ganho_db);t.por=por;
  const vai=(v,fim)=>{p.ganho_db=Math.abs(v)<.35?0:Math.round(v*10)/10;por(p.ganho_db);ao(fim)};
  t.onpointerdown=e=>{marco();t.setPointerCapture(e.pointerId);const m=e=>{const r=t.getBoundingClientRect();vai(daAltura((e.clientY-r.top)/r.height))};m(e);t.onpointermove=m;t.onpointerup=()=>{t.onpointermove=t.onpointerup=null;ao(true)}};
  t.ondblclick=()=>{marco();vai(0,true)};t.onkeydown=e=>{const d={ArrowUp:.5,ArrowDown:-.5}[e.key];if(d){e.preventDefault();marco();vai(Math.max(-60,Math.min(12,p.ganho_db+d)),true)}};
  return t;
}
function medidor(chave,cls=''){const e=h('div.es-nivel',{class:cls,'aria-hidden':'true'},h('i'),h('i'));e.chave=chave;return e}
const botaoMS=(p,k)=>h('button.es-ms',{class:p[k]?'on '+k:'','aria-pressed':p[k],title:k==='mudo'?'Silenciar':'Ouvir só esta',onclick:e=>{e.stopPropagation();mudar(()=>{p[k]=!p[k]})}},k==='mudo'?'M':'S');
/* som, linha do tempo e medidores andam juntos; nada disso roda com a música parada */
function animar(){
  const pos=[...raiz.querySelectorAll('[data-agora]')],niv=[...raiz.querySelectorAll('.es-nivel')],rel=[...raiz.querySelectorAll('.es-relogio')],T=tp.fim()||1;
  const mostrarAgora=()=>{const t=tp.agora();for(const e of pos)e.andar(t);for(const e of rel)e.textContent=tempo(t,true)+' / '+tempo(T,true);for(const b of raiz.querySelectorAll('.es-pp'))if(b.on!==tp.tocando){b.on=tp.tocando;b.replaceChildren(ico(b.on?'pausar':'tocar',b.t));b.setAttribute('aria-label',b.on?'Pausar':'Tocar')}
    const n=tp.niveis();for(const e of niv){const v=n?.[e.chave]||[-100,-100];[...e.children].forEach((x,i)=>x.style.setProperty('--n',Math.max(0,Math.min(1,(v[i]+48)/48)).toFixed(3)))}};
  limpar.push(tp.ouvir(mostrarAgora));mostrarAgora();
}
const irPara=t=>tp.ir(t);

/* ---------- linha do tempo */
function linhaDoTempo({cab,alto,denso}){
  const T=Math.max(10,...E.clips.map(c=>(c.inicio_ms+c.duracao_ms)/1000)),larg=100*2**(E.zoom*4),corpo=h('div.es-faixas',{style:`--larg:${larg}%`}),agora=h('div.es-agora',{'data-agora':''},h('b'));
  agora.andar=t=>{agora.style.left=t/T*100+'%';if(som.tocando&&larg>100){const x=corpo.scrollLeft,w=corpo.clientWidth-cab,p=t/T*(corpo.scrollWidth-cab);if(p<x||p>x+w*.95)corpo.scrollLeft=p-w*.1}};
  const passoRegua=[1,2,5,10,15,30,60].find(s=>T/s*78/2**(E.zoom*4)<=(denso?820:1000))||60;
  const noTempo=e=>{const r=regua.getBoundingClientRect();return Math.max(0,Math.min(T,(e.clientX-r.left)/r.width*T))};
  const puxar=ms=>{if(!ima)return Math.round(ms);const alvos=[0,som.agora()*1000,...E.clips.flatMap(c=>[c.inicio_ms,c.inicio_ms+c.duracao_ms]),...(E.secoes||[]).flatMap(s=>[s.inicio*1000,s.fim*1000])],tol=T*1000*.006/2**(E.zoom*4)*1.6;let m=null;for(const a of alvos)if(Math.abs(a-ms)<tol&&(m===null||Math.abs(a-ms)<Math.abs(m-ms)))m=a;return Math.round(m??ms)};
  const regua=h('div.es-regua',{onpointerdown:e=>{e.currentTarget.setPointerCapture(e.pointerId);irPara(noTempo(e));e.currentTarget.onpointermove=m=>irPara(noTempo(m));e.currentTarget.onpointerup=()=>{regua.onpointermove=null}}},Array.from({length:Math.floor(T/passoRegua+.02)+1},(_,i)=>h('span',{class:i===0?'pri':i*passoRegua>T-passoRegua*.3?'ult':'',style:`left:${i*passoRegua/T*100}%`},tempo(i*passoRegua,!denso))));
  const TON=['#2b6cff','#9a55f0','#d99a1c','#e04c97','#2fae55'],secs=E.secoes?.length&&h('div.es-secoes',null,E.secoes.map((s,i)=>h('button',{title:s.nome+', '+tempo(s.inicio,true)+' a '+tempo(s.fim,true),style:`left:${s.inicio/T*100}%;width:${Math.max(.5,(Math.min(T,s.fim)-s.inicio)/T*100)}%;--c:${denso?TON[i%5]:i%2?'#00c8b8':'#b27be0'}`,onclick:()=>irPara(s.inicio)},h('span.of-corta',null,s.nome))));
  const linhas=E.pistas.map(p=>{
    const area=h('div.es-area',{class:grade?'es-gr':'',onpointerdown:e=>{if(e.target===area){sel=p.id;clip='';irPara(noTempo(e));if(ferramenta!=='mao')pintar()}},oncontextmenu:e=>{e.preventDefault();menuPista(area,p,noTempo(e))}});
    for(const c of E.clips.filter(c=>c.pista===p.id)){
      const n=Math.max(12,Math.min(400,Math.round(c.duracao_ms/1000/T*(denso?190:230)*2**(E.zoom*4)))),b=h('div.es-clip',{class:c.id===clip?'on':'',role:'button',tabIndex:0,'aria-label':`${p.nome}, de ${tempo(c.inicio_ms/1000)} a ${tempo((c.inicio_ms+c.duracao_ms)/1000)}`,style:`left:${c.inicio_ms/10/T}%;width:${c.duracao_ms/10/T}%`},onda(c.url,{n,cor:p.cor,grosso:.62,de:c.recorte_ms/1000,ate:(c.recorte_ms+c.duracao_ms)/1000}),h('u.e'),h('u.d'),denso&&c.id===clip&&h('button.lp',{'aria-label':'Editar este trecho',onclick:e=>{e.stopPropagation();ajustarClip(c)}},ico('lapis',24)));
      const poe=()=>{b.style.left=c.inicio_ms/10/T+'%';b.style.width=c.duracao_ms/10/T+'%'};
      b.onpointerdown=e=>{if(e.target.closest('.lp'))return;e.stopPropagation();if(ferramenta==='mao'){rolar(e);return}if(ferramenta==='lapis'){clip=c.id;sel=p.id;dividirEm(c,noTempo(e)*1000);return}
        b.setPointerCapture(e.pointerId);marco();const modo=e.target.className,t0=noTempo(e)*1000,o={...c};let mexeu=false;
        b.onpointermove=m=>{const d=noTempo(m)*1000-t0;if(!mexeu&&Math.abs(d)<T*3)return;mexeu=true;
          if(modo==='e'){const a=Math.max(0,o.inicio_ms-o.recorte_ms,Math.min(o.inicio_ms+o.duracao_ms-50,puxar(o.inicio_ms+d)));c.inicio_ms=a;c.recorte_ms=o.recorte_ms+a-o.inicio_ms;c.duracao_ms=o.duracao_ms-(a-o.inicio_ms)}
          else if(modo==='d'){const f=Math.max(o.inicio_ms+50,Math.min(300000,o.inicio_ms+o.fonte_ms-o.recorte_ms,puxar(o.inicio_ms+o.duracao_ms+d)));c.duracao_ms=f-o.inicio_ms}
          else{let a=o.inicio_ms+d;const x=puxar(a),y=puxar(a+o.duracao_ms)-o.duracao_ms;a=Math.abs(x-a)<=Math.abs(y-a)&&x!==Math.round(a)?x:y;c.inicio_ms=Math.round(Math.max(0,Math.min(300000-c.duracao_ms,a)))}
          if(c.fade_in_ms+c.fade_out_ms>c.duracao_ms)c.fade_in_ms=c.fade_out_ms=0;poe()};
        b.onpointerup=()=>{b.onpointermove=b.onpointerup=null;clip=c.id;sel=p.id;feito()}};
      b.onkeydown=e=>{if(e.key==='Enter'){clip=c.id;sel=p.id;pintar()}};b.oncontextmenu=e=>{e.preventDefault();e.stopPropagation();clip=c.id;sel=p.id;menuClip(b,c)};b.ondblclick=()=>ajustarClip(c);area.append(b);
    }
    return h('div.es-linha',{class:p.id===sel?'on':'',style:`--c:${p.cor}`},alto(p),area);
  });
  function rolar(e){let x=e.clientX,y=e.clientY;corpo.setPointerCapture(e.pointerId);corpo.onpointermove=m=>{corpo.scrollLeft-=m.clientX-x;corpo.scrollTop-=m.clientY-y;x=m.clientX;y=m.clientY};corpo.onpointerup=()=>{corpo.onpointermove=corpo.onpointerup=null}}
  corpo.append(h('div.es-topo',null,h('div.es-canto'),h('div.es-tempo',null,regua,secs)),...linhas,h('div.es-guia',null,agora));
  corpo.addEventListener('wheel',e=>{if(e.ctrlKey){e.preventDefault();zoom(E.zoom-Math.sign(e.deltaY)*.05)}},{passive:false});
  return corpo;
}
function zoom(z){E.zoom=Math.max(0,Math.min(1,z));guardar();const c=raiz.querySelector('.es-faixas'),r=c?.scrollLeft;pintar();if(r)raiz.querySelector('.es-faixas').scrollLeft=r}
const zoomBarra=()=>{const b=barra(E.zoom,v=>{clearTimeout(b.r);b.r=setTimeout(()=>zoom(v),90)},'Zoom');return b};
const clipAtual=()=>E.clips.find(c=>c.id===clip);
function dividirEm(c,ms){ms=Math.round(ms);if(ms<=c.inicio_ms+20||ms>=c.inicio_ms+c.duracao_ms-20)return false;if(E.clips.length>=48){avisar('O estúdio aceita até 48 trechos.',true);return true}mudar(()=>{const d=ms-c.inicio_ms,n={...c,id:id('c'),inicio_ms:ms,recorte_ms:c.recorte_ms+d,duracao_ms:c.duracao_ms-d,fade_in_ms:0};c.duracao_ms=d;c.fade_out_ms=0;c.fade_in_ms=Math.min(c.fade_in_ms,d);n.fade_out_ms=Math.min(n.fade_out_ms,n.duracao_ms);E.clips.push(n);clip=n.id});return true}
function dividir(){const ms=som.agora()*1000,alvo=clipAtual()?[clipAtual()]:E.clips.filter(c=>c.pista===sel);if(!alvo.some(c=>dividirEm(c,ms)))avisar('Coloque a agulha no meio do trecho que você quer dividir.')}
function cortar(){const c=clipAtual();if(!c){avisar('Clique no trecho que você quer cortar.');return}copia={...c};mudar(()=>{E.clips=E.clips.filter(x=>x!==c);clip=''});avisar('Trecho cortado. Clique com o botão direito numa pista para colar.')}
function colar(p,ms){mudar(()=>{const n={...copia,id:id('c'),pista:p.id,inicio_ms:Math.round(Math.min(ms,300000-copia.duracao_ms))};E.clips.push(n);clip=n.id;sel=p.id})}
function menuClip(b,c){menu(b,[{nome:'Ajustar trecho',icone:'lapis',acao:()=>ajustarClip(c)},{nome:'Dividir na agulha',icone:'dividir',acao:dividir},{nome:'Copiar',icone:'colar',acao:()=>{copia={...c}}},{nome:'Cortar',icone:'cortar',acao:cortar},'-',{nome:'Apagar trecho',icone:'lixo',perigo:true,acao:()=>mudar(()=>{E.clips=E.clips.filter(x=>x!==c);clip=''})}])}
function menuPista(b,p,t){menu(b,[copia&&{nome:'Colar aqui',icone:'colar',acao:()=>colar(p,(t??som.agora())*1000)},{nome:'Mudar o nome',icone:'lapis',acao:()=>nomear(p)},{nome:'Duplicar pista',icone:'camadas',acao:()=>{if(cabe())mudar(()=>{const n={...JSON.parse(JSON.stringify(p)),id:id('p'),nome:p.nome.slice(0,110)+' (cópia)',cor:CORES[E.pistas.length%CORES.length]};E.pistas.splice(E.pistas.indexOf(p)+1,0,n);for(const c of E.clips.filter(c=>c.pista===p.id))E.clips.push({...c,id:id('c'),pista:n.id});sel=n.id})}},E.pistas.indexOf(p)>0&&{nome:'Mover para cima',icone:'subir',acao:()=>mudar(()=>{const i=E.pistas.indexOf(p);E.pistas.splice(i-1,0,...E.pistas.splice(i,1))})},'-',E.pistas.length>1&&{nome:'Tirar esta pista',icone:'lixo',perigo:true,acao:()=>mudar(()=>{E.pistas=E.pistas.filter(x=>x!==p);E.clips=E.clips.filter(c=>c.pista!==p.id);sel=E.pistas[0].id;clip=''})}])}
function nomear(p){const t=h('input',{type:'text',value:p.nome,maxLength:120}),d=dialogo('Nome da pista',h('label.of-linha',null,t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{d.close();mudar(()=>{p.nome=t.value.trim()||p.nome})}},'Salvar')));t.select()}
function ajustarClip(c){
  const s=v=>(v/1000).toFixed(2).replace('.',','),campos=[['Volume do trecho (dB)','ganho_db',num(c.ganho_db)],['Entrada suave (segundos)','fade_in_ms',s(c.fade_in_ms)],['Saída suave (segundos)','fade_out_ms',s(c.fade_out_ms)]].map(([n,k,v])=>[k,h('input',{type:'text',inputMode:'decimal',value:v}),n]);
  const d=dialogo('Ajustar trecho',campos.map(([,i,n])=>h('label.of-linha',null,n,i)),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(()=>{const v=Object.fromEntries(campos.map(([k,i])=>[k,parseFloat(i.value.replace('−','-').replace(',','.'))]));if(Object.values(v).some(x=>!Number.isFinite(x))||v.ganho_db<-60||v.ganho_db>12||v.fade_in_ms<0||v.fade_out_ms<0||(v.fade_in_ms+v.fade_out_ms)*1000>c.duracao_ms)throw Error('Confira os valores: volume de −60 a +12 dB e entradas menores que o trecho.');d.close();mudar(()=>{c.ganho_db=v.ganho_db;c.fade_in_ms=Math.round(v.fade_in_ms*1000);c.fade_out_ms=Math.round(v.fade_out_ms*1000)})})},'Aplicar')));
}

/* ---------- curva de automação */
function curvaAuto(p,k,{de=0,ate,cor:c,rotulo,ativo,alto=1}={}){
  const [nome,lo,hi]=AUTOS[k],T=ate-de,topo=k==='ganho_db'?12:hi,base=k==='ganho_db'?-36:lo,padrao=k==='reverb'?p.fx.find(f=>f.tipo==='reverb'&&f.ativo)?.params.mix||0:p[k];
  const y=v=>8+84*(1-(Math.max(base,v)-base)/(topo-base)),dey=q=>{const v=base+(topo-base)*(1-(q-8)/84);return v<=base+.4&&k==='ganho_db'?lo:Math.max(lo,Math.min(hi,v))};
  const pts=()=>p.automacao[k]||[],svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 1000 100');svg.setAttribute('preserveAspectRatio','none');
  const f=h('div.es-curva',{style:`--c:${c}`}),bolas=h('div.bolas');
  const des=()=>{let d='';for(let i=0;i<=240;i++){const t=de+T*i/240;d+=(i?'L':'M')+(i/240*1000).toFixed(1)+' '+y(valorEm(pts(),t*1000,padrao)).toFixed(2)}for(const q of pts())if(q.ms>=de*1000&&q.ms<=ate*1000){}
    svg.innerHTML=`<path d="${d}L1000 100L0 100Z" fill="${c}" opacity=".16"/><path d="${d}" fill="none" stroke="${c}" stroke-width="3.500" vector-effect="non-scaling-stroke"/>`;
    bolas.replaceChildren(...pts().map((q,i)=>[q,i]).filter(([q])=>q.ms>=de*1000&&q.ms<=ate*1000).map(([q])=>{const b=h('button.bola',{class:ponto===q?'on':'','aria-label':`${nome} em ${tempo(q.ms/1000,true)}`,style:`left:${(q.ms/1000-de)/T*100}%;top:${y(q.valor)}%`});
      b.onpointerdown=e=>{e.stopPropagation();b.setPointerCapture(e.pointerId);marco();ponto=q;ativo?.(k);const r=f.getBoundingClientRect();let foi=false;b.onpointermove=m=>{foi=true;const l=pts(),i=l.indexOf(q),a=i?l[i-1].ms+10:0,z=i<l.length-1?l[i+1].ms-10:300000;q.ms=Math.round(Math.max(a,Math.min(z,(de+(m.clientX-r.left)/r.width*T)*1000)));q.valor=Math.round(dey((m.clientY-r.top)/r.height*100)*100)/100;b.style.left=(q.ms/1000-de)/T*100+'%';b.style.top=y(q.valor)+'%';svg.firstChild&&redes();som.acertar()};b.onpointerup=()=>{b.onpointermove=b.onpointerup=null;feito()}};
      b.onkeydown=e=>{if(e.key==='Delete'){ponto=q;excluirPonto()}};return b}))};
  const redes=()=>{let d='';for(let i=0;i<=240;i++)d+=(i?'L':'M')+(i/240*1000).toFixed(1)+' '+y(valorEm(pts(),(de+T*i/240)*1000,padrao)).toFixed(2);svg.children[0].setAttribute('d',d+'L1000 100L0 100Z');svg.children[1].setAttribute('d',d)};
  f.append(svg,bolas);des();
  f.onpointerdown=e=>{const r=f.getBoundingClientRect(),t=de+(e.clientX-r.left)/r.width*T;ativo?.(k);if(ferramenta==='lapis'||e.detail===2)porPonto(p,k,t,dey((e.clientY-r.top)/r.height*100));else irPara(t)};
  return f;
}
function porPonto(p,k,t,v){
  const l=p.automacao[k]||[];if(l.length>=256){avisar('Cada curva aceita até 256 pontos.',true);return}
  const ms=Math.round(Math.max(0,Math.min(300000,t*1000))),padrao=k==='reverb'?p.fx.find(f=>f.tipo==='reverb'&&f.ativo)?.params.mix||0:p[k];
  mudar(()=>{const c=p.automacao[k]??=[],n={ms,valor:Math.round((v??valorEm(c,ms,padrao))*100)/100},i=c.findIndex(q=>Math.abs(q.ms-ms)<10);if(i>=0){c[i].valor=n.valor;ponto=c[i]}else{c.push(n);c.sort((a,b)=>a.ms-b.ms);ponto=n}});
}
function excluirPonto(){const p=pista();mudar(()=>{for(const k in p.automacao)p.automacao[k]=p.automacao[k].filter(q=>q!==ponto);ponto=null})}
/* curva suave: o motor liga os pontos em reta, então a suavidade são pontos de apoio */
function suavizar(p,k){const c=p.automacao[k],i=c.indexOf(ponto),q=c[i+1];if(!q)return;const a=ponto,n=7;mudar(()=>{const novos=Array.from({length:n},(_,j)=>{const u=(j+1)/(n+1),s=(1-Math.cos(Math.PI*u))/2;return {ms:Math.round(a.ms+(q.ms-a.ms)*u),valor:Math.round((a.valor+(q.valor-a.valor)*s)*100)/100,apoio:1}});if(q.ms-a.ms>n*12)c.splice(i+1,0,...novos)})}
function reta(p,k){const c=p.automacao[k],i=c.indexOf(ponto);let j=i+1;while(c[j]?.apoio)j++;if(j>i+1)mudar(()=>{c.splice(i+1,j-i-1)})}

/* ---------- cabeçalhos e abas */
const ABAS=[['multi','Multipistas','ondas'],['mix','Mixagem','ajustes'],['auto','Automação','automacao'],['master','Masterização','mesa'],['sint','Sintetizador','barras'],['karaoke','Karaokê','mic'],['exportar','Exportar','subir']];
const menuNome=b=>menu(b,[{nome:'Compor',icone:'lapis',acao:()=>M().irPasso('compor')||window.irPara('compositor')},{nome:'Editar versão',icone:'nota',acao:()=>{window.irPara('compositor');M().irPasso('editar')}},'-',{nome:'Escolher outra versão',icone:'lista',acao:outraVersao},{nome:'Mudar nome e estilo',icone:'lapis',acao:M().renomear},E&&{nome:'Separar as pistas de novo',icone:'camadas',acao:tentar(async()=>{if(await perguntar('Separar de novo?','A mesa atual desta música é trocada pela separação original. Os arquivos não são apagados.','Separar'))await separar()})}]);
function outraVersao(){const p=Pj();const d=dialogo('Escolher a versão',h('div.mu-abrir',null,p.versoes.map((v,i)=>h('button',{onclick:()=>{d.close();p.ativa=i;if(E?.url!==v.url)abrirVersao()}},capa({nome:p.titulo,capa:p.capa}),h('b.of-corta',null,v.nome),h('span',null,tempo(v.duracao))))),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))}
function abrirVersao(){const p=Pj(),v=versaoAtiva();usar(null);if(p.estudio?.url&&v&&p.estudio.url===v.url)usar(p.estudio);pintar()}
const nomeMusica=()=>h('button.mu-nome',{'aria-haspopup':'menu','aria-label':Pj().titulo+', opções da música',onclick:e=>menuNome(e.currentTarget)},h('b.of-corta',null,Pj().titulo),ico('baixo',24,2.4));
const PROX={multi:['mix','Ir para mixagem'],mix:['auto','Ir para automação'],auto:['master','Ir para masterização']};
const cabAmplo=()=>h('div.mu-cab.es-cab',null,h('button.cp',{'aria-label':'Trocar a capa',onclick:tentar(M().trocarCapa)},capa({nome:Pj().titulo,capa:Pj().capa})),h('span.of-risco'),h('div.tit',{class:'longo'},nomeMusica(),h('span.sub.of-corta',null,Pj().estilo||'Escolha um estilo')),h('span.vao'),h('span.of-risco'),h('button.of-b1',{onclick:()=>ir(PROX[tela==='ampla'?'multi':tela][0])},PROX[tela==='ampla'?'multi':tela][1],ico('setaD',32,2.6)));
const abasAmplo=()=>h('div.mu-abas.c4.es-abas',{role:'tablist'},ABAS.slice(0,4).map(([i,n])=>h('button',{role:'tab',class:i===tela||i==='multi'&&tela==='ampla'?'on':'','aria-selected':i===tela,onclick:()=>ir(i==='multi'?ultimaMulti:i)},n)));
const botaoPP=t=>{const b=h('button.es-pp',{onclick:()=>tp.alternar()});b.t=t;return b};
function cabDenso(){
  const opc=(v,l,ao,r)=>h('select',{'aria-label':r,onchange:e=>ao(+e.target.value)},l.map(([x,n])=>h('option',{value:x,selected:x===v},n)));
  const bpms=[...new Set([E?.bpm||120,60,70,80,90,100,110,120,130,140,150,160,170,180])].sort((a,b)=>a-b);
  const rep=h('button',{'aria-label':'Repetir a seção onde está a agulha',class:tp.laco?'on':'',onclick:()=>{if(tp.laco)tp.repetir(null);else{const t=tp.agora(),s=E?.secoes?.find(s=>t>=s.inicio&&t<s.fim)||{inicio:0,fim:tp.fim()};tp.repetir([s.inicio,s.fim]);avisar('Repetindo de '+tempo(s.inicio,true)+' a '+tempo(s.fim,true)+'.')}rep.classList.toggle('on',!!tp.laco)}},ico('repetir',32));
  return [h('div.es-cd',null,h('button.cp',{'aria-label':'Trocar a capa',onclick:tentar(M().trocarCapa)},capa({nome:Pj().titulo,capa:Pj().capa})),nomeMusica(),h('span.of-risco'),
     M().seg([['compor','Compor'],['editar','Editar versão'],['estudio','Estúdio']],'estudio',i=>{if(i!=='estudio'){window.irPara('compositor');M().irPasso(i)}},'','Etapas da música'),h('span.of-risco'),
     h('div.es-tr',null,h('button',{'aria-label':'Voltar ao início',onclick:()=>irPara(0)},ico('antes',30)),botaoPP(32),h('button',{'aria-label':'Gravar uma pista pelo microfone',class:gravador?'on':'',onclick:tentar(gravar)},ico('gravar',28)),rep),h('span.of-risco'),h('output.es-relogio'),h('span.of-risco'),
     opc(E?.bpm||120,bpms.map(b=>[b,b+' BPM']),v=>{E.bpm=v;guardar()},'Andamento'),opc(E?.compasso||4,[[3,'3/4'],[4,'4/4'],[6,'6/8']],v=>{E.compasso=v;guardar()},'Compasso'),h('span.of-risco'),h('button.of-b2',{onclick:tentar(async()=>{guardar();await M().salvarJa();avisar('Estúdio guardado.')})},ico('disquete',28),'Salvar')),
   h('div.es-abd',{role:'tablist'},ABAS.map(([i,n,ic])=>h('button',{role:'tab',class:i===(ABA[tela]||tela)?'on':'','aria-selected':i===(ABA[tela]||tela),onclick:()=>ir(i)},ico(ic,30),n)))];
}
/* gravação pelo microfone: vira uma pista nova, no ponto da agulha */
let gravador=null;
async function gravar(){
  if(gravador){gravador.stop();return}
  if(!E||!cabe())return;const fluxo=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}}).catch(()=>{throw Error('Não consegui usar o microfone. Confira se ele está ligado e liberado no Windows.')});
  const p=[],inicio=som.agora();gravador=new MediaRecorder(fluxo);gravador.ondataavailable=e=>p.push(e.data);
  gravador.onstop=tentar(async()=>{fluxo.getTracks().forEach(t=>t.stop());gravador=null;som.parar();pintar();const c=new FormData();c.append('arquivo',new Blob(p),'gravacao.webm');const r=await outroArquivo(c),f=await outro('/api/arranjo/fonte',{url:r.url});await adicionar(f,'Gravação',Math.round(inicio*1000))});
  gravador.start();som.tocar();pintar();avisar('Gravando. Clique no ponto vermelho para parar.');
}
const ferramentas=()=>h('div.es-fer',null,h('button.of-b2',{onclick:e=>novaPistaMenu(e.currentTarget)},ico('mais',28,2.6),'Pista'),h('button.of-b2',{onclick:importar},ico('subir',28),'Importar'),h('button.of-b2',{onclick:cortar},ico('cortar',28),'Cortar'),h('button.of-b2',{onclick:dividir},ico('dividir',28),'Dividir'),h('span.of-risco'),h('button.of-b2.q',{'aria-label':'Desfazer',disabled:!passado.length,onclick:desfazer},ico('desfaz',30)),h('button.of-b2.q',{'aria-label':'Refazer',disabled:!futuro.length,onclick:refazer},ico('refaz',30)),h('span.of-risco'),h('span.vao'),h('button.of-b2.q',{'aria-label':'Afastar',onclick:()=>zoom(E.zoom-.12)},ico('lupaMenos',30)),zoomBarra(),h('button.of-b2.q',{'aria-label':'Aproximar',onclick:()=>zoom(E.zoom+.12)},ico('lupaMais',30)));
const volPequeno=p=>{const b=barra(1-altura(p.ganho_db),v=>{if(!b.m){marco();b.m=true;addEventListener('pointerup',()=>{b.m=false;feito()},{once:true})}p.ganho_db=Math.round(daAltura(1-v)*10)/10;som.acertar()},'Volume de '+p.nome);b.title=db(p.ganho_db);return b};

/* ---------- 19a */
let ultimaMulti='multi';
function telaAmpla(){
  const cab=p=>h('div.es-nome',{onclick:()=>{sel=p.id;pintar()},oncontextmenu:e=>{e.preventDefault();menuPista(e.currentTarget,p)}},h('i'),h('b.of-corta',{ondblclick:()=>nomear(p)},p.nome),botaoMS(p,'mudo'),botaoMS(p,'solo'),volPequeno(p));
  const f=ferramentas();f.append(h('button.of-b2.q',{'aria-label':'Voltar à vista com mesa e automação',title:'Vista com mesa e automação',onclick:()=>ir('multi')},ico('mesa',30)));
  raiz.replaceChildren(h('div.mu.es.am',null,cabAmplo(),abasAmplo(),f,linhaDoTempo({cab:400,alto:cab})));
}
/* ---------- 19 */
function telaMulti(){
  const cab=p=>h('div.es-nome.dn',{onclick:()=>{sel=p.id;pintar()},oncontextmenu:e=>{e.preventDefault();menuPista(e.currentTarget,p)}},h('i'),h('b.of-corta',{ondblclick:()=>nomear(p)},p.nome),h('button',{class:p.mudo?'mud':'','aria-label':(p.mudo?'Ligar ':'Silenciar ')+p.nome,'aria-pressed':p.mudo,onclick:e=>{e.stopPropagation();mudar(()=>{p.mudo=!p.mudo})}},ico(p.mudo?'mudo':'som',26)),botaoMS(p,'solo'),volPequeno(p),medidor(p.id,'dei'));
  const fe=(i,n)=>h('button.qf',{class:ferramenta===i?'on':'','aria-pressed':ferramenta===i,title:n,'aria-label':n,onclick:()=>{ferramenta=i;pintar()}},ico(i==='lapis'?'lapis':i,28));
  const lig=(on,i,n,ao)=>h('button.qf',{class:on?'lg':'','aria-pressed':on,title:n,'aria-label':n,onclick:ao},ico(i,28));
  const p=pista();
  raiz.replaceChildren(h('div.mu.es.dn',null,cabDenso(),h('div.es-g19',null,
    h('section.of-painel.es-lin',null,h('div.es-fd',null,h('button.of-b2',{onclick:e=>novaPistaMenu(e.currentTarget)},ico('mais',26,2.4),'Pista'),h('span.of-risco'),h('button',{onclick:cortar},ico('cortar',26),'Cortar'),h('button',{onclick:dividir},ico('dividir',26),'Dividir'),h('span.of-risco'),fe('cursor','Selecionar e mover'),fe('lapis','Dividir onde clicar e desenhar pontos'),fe('mao','Arrastar a vista'),h('span.of-risco'),h('button',{'aria-label':'Afastar',onclick:()=>zoom(E.zoom-.12)},ico('lupaMenos',28)),zoomBarra(),h('button',{'aria-label':'Aproximar',onclick:()=>zoom(E.zoom+.12)},ico('lupaMais',28)),h('span.vao'),lig(grade,'grade','Linhas de grade',()=>{grade=!grade;pintar()}),h('button.qf',{'aria-label':'Desfazer',title:'Desfazer',disabled:!passado.length,onclick:desfazer},ico('desfaz',28)),lig(ima,'ima','Encaixar nas bordas',()=>{ima=!ima;pintar()}),h('button.qf',{'aria-label':'Vista ampliada',title:'Vista ampliada',onclick:()=>ir('ampla')},ico('ampliar',26))),linhaDoTempo({cab:366,alto:cab,denso:true})),
    painelPista(p),
    h('section.of-painel.mx',null,h('h2',null,ico('mesa',26),'Mixer'),h('div.tiras',null,[...E.pistas,E.master].map(tiraFina))),
    painelCurva(p))));
}
function tiraFina(p){
  const g=giro(p.balanco,{tam:32,c:'#00f5dc',rotulo:'Panorama de '+p.nome,ao:(v,f)=>{p.balanco=Math.round(v*100)/100;som.acertar();if(f)feito(false)}}),m=p===E.master;
  return h('div.tf',{class:(p.id===sel?'on ':'')+(m?'ms':''),style:`--c:${cor(p)}`,onclick:e=>{if(e.target.closest('button,[role=slider]'))return;sel=p.id;pintar()}},h('b.of-corta',null,p.nome),g,h('div.lcr',null,h('span',null,'L'),h('span',null,'C'),h('span',null,'R')),h('div.cn',null,h('div.rg',null,['+12','0','−12','−24','−∞'].map(x=>h('span',null,x))),fader(p,f=>{som.acertar();if(f)feito(false)}),medidor(p.id,'est')),m?h('div.bs'):h('div.bs',null,botaoMS(p,'solo'),botaoMS(p,'mudo')));
}
function painelPista(p){
  const fx=t=>{let f=p.fx.find(f=>f.tipo===t);if(!f){f=padraoFx(t,false);p.fx.push(f)}return f},liga=(f,n)=>marcar(n,f.ativo,v=>mudar(()=>{f.ativo=v}));
  const eq=fx('eq'),co=fx('compressor'),re=fx('reverb'),de=fx('delay'),env=(f,n)=>{const o=h('output',null,Math.round(f.params.mix*100)+'%'),b=barra(f.params.mix,v=>{if(!b.m){marco();b.m=true;addEventListener('pointerup',()=>{b.m=false;feito(false)},{once:true})}f.params.mix=Math.round(v*100)/100;o.textContent=Math.round(v*100)+'%';som.acertar()},n);return h('div.ev',null,liga(f,n),b,o)};
  const gc=(k,n,min,max)=>{const o=h('output',null,mostra(k,co.params[k]));return h('div.gc',null,giro(co.params[k],{min,max,padrao:catalogo.compressor.params[k][0],tam:56,c:'#00f5dc',rotulo:n,ao:(v,f)=>{co.params[k]=Math.round(v*2)/2;o.textContent=mostra(k,co.params[k]);som.acertar();if(f)feito(false)}}),h('div',null,h('span',null,n),o))};
  const PADR=[['Sem ajuste',1000,0,1],['Voz clara',3200,3.5,1],['Mais corpo',180,3,.9],['Menos abafado',350,-4,1.1],['Mais brilho',8500,3,.7]];
  return h('section.of-painel.pp',{style:`--c:${cor(p)}`},h('h2',null,ico('ondas',28),h('span.of-corta',null,p.nome),h('button',{'aria-label':'Escolher pista',onclick:e=>menu(e.currentTarget,[...E.pistas,E.master].map(x=>({nome:x.nome,acao:()=>{sel=x.id;pintar()}})))},ico('baixo',26,2.4))),
    h('div.cx',null,liga(eq,'EQ'),h('select',{'aria-label':'Ajuste pronto do equalizador',onchange:e=>{const [,hz,g,q]=PADR[e.target.value];mudar(()=>{eq.params={hz,db:g,q};eq.ativo=g!==0})}},PADR.map(([n,hz,g],i)=>h('option',{value:i,selected:eq.params.hz===hz&&eq.params.db===g},n)))),curvaEq(eq,p),
    h('hr'),h('div.cx',null,liga(co,'Compressor')),h('div.dg',null,gc('threshold_db','Limiar',-60,0),h('span.of-risco'),gc('ratio','Razão',1,20)),h('hr'),env(re,'Reverb'),env(de,'Delay'));
}
/* resposta do mesmo filtro do motor (pico, 48 kHz) */
function respostaEq({hz,db:g,q},f){const A=10**(g/40),w=2*Math.PI*hz/48000,al=Math.sin(w)/(2*q),c=Math.cos(w),b=[1+al*A,-2*c,1-al*A],a=[1+al/A,-2*c,1-al/A],t=2*Math.PI*f/48000,m=v=>Math.hypot(v[0]+v[1]*Math.cos(t)+v[2]*Math.cos(2*t),v[1]*Math.sin(t)+v[2]*Math.sin(2*t));return 20*Math.log10(m(b)/m(a))}
function curvaEq(f,p){
  const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 300 100');s.setAttribute('preserveAspectRatio','none');const x=hz=>Math.log(hz/20)/Math.log(1000)*300,y=g=>50-g/18*50,b=h('button.bola',{'aria-label':'Ponto do equalizador'}),e=h('div.eqv',{style:`--c:${cor(p)}`},h('div.ey',null,['+12','0','−12'].map(n=>h('span',null,n))),h('div.eg',null,s,b),h('div.ex',null,['20','100','500','2k','10k'].map(n=>h('span',{style:`left:${x(parseFloat(n)*(n.endsWith('k')?1000:1))/3}%`},n))));
  const des=()=>{let d='';for(let i=0;i<=100;i++){const hz=20*1000**(i/100);d+=(i?'L':'M')+i*3+' '+y(f.ativo?respostaEq(f.params,hz):0).toFixed(2)}s.innerHTML=`<path d="M0 ${y(12)}H300M0 50H300M0 ${y(-12)}H300" stroke="#1f3a45" vector-effect="non-scaling-stroke"/><path d="${d}V100H0Z" fill="${cor(p)}" opacity=".13"/><path d="${d}" fill="none" stroke="${cor(p)}" stroke-width="2.600" vector-effect="non-scaling-stroke"/>`;b.style.left=x(f.params.hz)/3+'%';b.style.top=y(f.ativo?f.params.db:0)+'%'};des();
  b.onpointerdown=ev=>{b.setPointerCapture(ev.pointerId);marco();const r=e.querySelector('.eg').getBoundingClientRect();b.onpointermove=m=>{f.ativo=true;f.params.hz=Math.round(Math.max(40,Math.min(18000,20*1000**((m.clientX-r.left)/r.width)))/10)*10;f.params.db=Math.max(-18,Math.min(18,Math.round((.5-(m.clientY-r.top)/r.height)*36*2)/2));des();som.acertar()};b.onpointerup=()=>{b.onpointermove=b.onpointerup=null;feito()}};
  return e;
}
function painelCurva(p){
  const T=som.fim(),c=E.clips.find(c=>c.pista===p.id),a=h('div.es-agora',{'data-agora':''});a.andar=t=>{a.style.left=t/T*100+'%'};const n=[0,1,2,3,4,5].map(i=>T*i/5);
  return h('section.of-painel.cv',null,h('h2',null,ico('automacao',28),h('span.of-corta',null,'Automação: volume de '+p.nome),h('button.of-b1',{onclick:()=>ir('auto')},ico('lapis',24),'Editar curva')),
    h('div.qv',null,p!==E.master&&fundoOnda(p,0,T),p===E.master?h('div.of-nada',null,'Escolha uma pista para desenhar a curva de volume.'):curvaAuto(p,'ganho_db',{ate:T,cor:cor(p)}),a),h('div.rt',null,n.map(t=>h('span',null,tempo(t)))));
}
/* as ondas dos trechos da pista, na posição certa, por trás da curva */
const fundoOnda=(p,de,ate,op=.4)=>h('div.fo',{style:`opacity:${op}`},E.clips.filter(c=>c.pista===p.id&&c.inicio_ms<ate*1000&&c.inicio_ms+c.duracao_ms>de*1000).map(c=>{const a=Math.max(de*1000,c.inicio_ms),b=Math.min(ate*1000,c.inicio_ms+c.duracao_ms),D=(ate-de)*10;return h('div',{style:`left:${(a-de*1000)/D}%;width:${(b-a)/D}%`},onda(c.url,{n:Math.max(12,Math.min(400,Math.round((b-a)/D*2.6))),cor:cor(p),grosso:.6,de:(c.recorte_ms+a-c.inicio_ms)/1000,ate:(c.recorte_ms+b-c.inicio_ms)/1000}))}));

/* ---------- 20 */
function telaMix(){
  const tira=p=>{const v=h('output.vd',null,db(p.ganho_db));return h('div.es-tira',{class:p.id===sel?'on':'',style:`--c:${cor(p)}`,onclick:e=>{if(e.target.closest('button,[role=slider]')||p.id===sel)return;sel=p.id;fxAberto=null;pintar()}},h('div.tn',null,h('i'),h('b.of-corta',{ondblclick:()=>p!==E.master&&nomear(p)},p.nome)),h('span.pn',null,'Panorama'),h('div.es-lr',null,h('span',null,'L'),giro(p.balanco,{tam:58,rotulo:'Panorama de '+p.nome,ao:(x,f)=>{p.balanco=Math.abs(x)<.04?0:Math.round(x*100)/100;som.acertar();if(f)feito(false)}}),h('span',null,'R')),v,
    h('div.cn',null,h('div.rg',null,['+12','+6','0','−6','−12','−18','−24','−∞'].map(x=>h('span',null,x))),fader(p,f=>{v.textContent=db(p.ganho_db);som.acertar();if(f)feito(false)}),medidor(p.id,'est um')),p===E.master?h('div.bs'):h('div.bs',null,botaoMS(p,'mudo'),botaoMS(p,'solo')))};
  const p=pista();if(fxAberto===null)fxAberto=Math.max(0,p.fx.findIndex(f=>f.tipo==='compressor'));
  raiz.replaceChildren(h('div.mu.es.mi',null,cabAmplo(),abasAmplo(),ferramentas(),h('div.es-g20',null,h('div.tiras',{style:`--n:${E.pistas.length+1}`},[...E.pistas,E.master].map(tira)),
    h('aside.of-painel.fx',{style:`--c:${cor(p)}`},h('h2',null,h('i'),h('span.of-corta',null,p.nome)),h('small',null,'Cadeia de efeitos'),h('div.fl',null,p.fx.map((f,i)=>cartaoFx(p,f,i))),h('button.of-b2.ad',{disabled:p.fx.length>=8,onclick:e=>menu(e.currentTarget,Object.keys(NOMEFX).map(t=>({nome:NOMEFX[t],acao:()=>mudar(()=>{p.fx.push(padraoFx(t));fxAberto=p.fx.length-1})})))},ico('mais',28,2.6),'Adicionar efeito')))));
}
let avancado=false;
function cartaoFx(p,f,i){
  const ab=i===fxAberto,ks=Object.keys(f.params),pri=ks.slice(0,2),mais=ks.slice(2),linha=k=>{const [,lo,hi,ps]=catalogo[f.tipo].params[k],log=k==='hz',de=v=>log?Math.log(v/lo)/Math.log(hi/lo):(v-lo)/(hi-lo),o=h('output',null,mostra(k,f.params[k])),b=barra(de(f.params[k]),v=>{if(!b.m){marco();b.m=true;addEventListener('pointerup',()=>{b.m=false;feito(false)},{once:true})}const x=log?lo*(hi/lo)**v:lo+(hi-lo)*v;f.params[k]=Math.max(lo,Math.min(hi,+(Math.round(x/ps)*ps).toFixed(3)));o.textContent=mostra(k,f.params[k]);som.acertar()},PARAMS[k][0]);return h('div.pr',null,h('span',null,PARAMS[k][0]),b,o)};
  const c=h('div.cf',{class:(ab?'on':'')+(f.ativo?'':' des'),draggable:true},h('div.cc',null,h('span.al',{title:'Arraste para mudar a ordem'},ico('alcas',26)),h('button.lg',{role:'switch','aria-checked':f.ativo,'aria-label':(f.ativo?'Desligar ':'Ligar ')+NOMEFX[f.tipo],class:f.ativo?'on':'',onclick:()=>mudar(()=>{f.ativo=!f.ativo})}),h('button.nm',{'aria-expanded':ab,onclick:()=>{fxAberto=ab?-1:i;avancado=false;pintar()}},h('b.of-corta',null,NOMEFX[f.tipo]),ico(ab?'baixo':'direita',26,2.4))),
    ab&&h('div.ps',null,pri.map(linha),mais.length>0&&(avancado?mais.map(linha):null),h('div.av',null,mais.length>0&&h('button',{onclick:()=>{avancado=!avancado;pintar()}},avancado?'Menos':'Avançado',ico('baixo',18,3)),!window.OFSom.EM_ESCUTA.includes(f.tipo)&&h('small',null,'Aparece no arquivo final, não na escuta.'),h('button',{onclick:()=>mudar(()=>{p.fx.splice(i,1);fxAberto=-1})},'Tirar'))));
  c.ondragstart=e=>{if(e.target.closest?.('.of-barra')){e.preventDefault();return}e.dataTransfer.setData('text/plain',i);e.dataTransfer.effectAllowed='move'};c.ondragover=e=>e.preventDefault();c.ondrop=e=>{e.preventDefault();const de=+e.dataTransfer.getData('text/plain');if(de!==i&&p.fx[de])mudar(()=>{p.fx.splice(i,0,...p.fx.splice(de,1));fxAberto=i})};
  c.onpointerdown=e=>{c.draggable=!e.target.closest('.of-barra')};return c;
}

/* ---------- 21 */
let janela=null;
function telaAuto(){
  let p=pista();if(p===E.master){sel=E.pistas[0].id;p=pista()}
  const T=som.fim(),W=Math.max(4,T*(1-E.zoom*.98));if(!janela||janela.T!==T||janela.W!==W){const t=som.agora();janela={T,W,de:Math.max(0,Math.min(T-W,t-W/2))}}const de=janela.de,ate=de+W;
  const ps=[1,2,5,10,15,20,30].find(s=>W/s<=16)||60,marcas=[];for(let t=Math.ceil(de/ps-.001)*ps;t<=ate+.01;t+=ps)marcas.push(t);
  const outroP=Object.keys(AUTOS).find(k=>k!==param&&(k===param2))||Object.keys(AUTOS).find(k=>k!==param),LIL='#dd8cff';
  const faixa=(k,c)=>{const a=h('div.es-agora',{'data-agora':'',class:'fina'});a.andar=t=>{a.hidden=t<de||t>ate;a.style.left=(t-de)/W*100+'%'};return h('div.fx1',{class:k===param?'on':''},fundoOnda({...p,cor:c,id:p.id},de,ate,.3),marcas.map(t=>h('s',{style:`left:${(t-de)/W*100}%`})),curvaAuto(p,k,{de,ate,cor:c,ativo:x=>{if(param!==x){param2=param;param=x}}}),h('span.rt',{style:`--c:${c}`},AUTOS[k][0]),a)};
  const k=ponto&&Object.keys(p.automacao).find(k=>p.automacao[k].includes(ponto));if(!k)ponto=null;
  const lista=k?p.automacao[k]:[],prox=k&&lista[lista.indexOf(ponto)+1],[,lo,hi,u]=AUTOS[k||param];
  const vl=v=>u==='dB'?(v<0?'−':v>0?'+':'')+semSinal(Math.abs(v),v%1?1:0)+' dB':u==='%'?Math.round(v*100)+'%':Math.abs(v)<.005?'Centro':Math.round(Math.abs(v)*100)+(v<0?'% L':'% R');
  const cv=h('input.mu-t',{type:'text',value:k?vl(ponto.valor):'','aria-label':'Valor',onfocus:()=>cv.select(),onkeydown:e=>e.key==='Enter'&&cv.blur(),onchange:()=>{let v=parseFloat(cv.value.replace('−','-').replace(',','.'));if(u==='%'||u==='')v/=100;if(u===''&&/l/i.test(cv.value))v=-Math.abs(v);if(!Number.isFinite(v)||v<lo||v>hi){avisar('Valor fora do limite.',true);pintar();return}mudar(()=>{ponto.valor=Math.round(v*100)/100})}});
  raiz.replaceChildren(h('div.mu.es.au',null,cabAmplo(),abasAmplo(),
    h('div.es-fer',null,h('select',{'aria-label':'Pista',onchange:e=>{sel=e.target.value;ponto=null;pintar()}},E.pistas.map(x=>h('option',{value:x.id,selected:x===p},x.nome))),h('select',{'aria-label':'O que muda no tempo',onchange:e=>{param2=param;param=e.target.value;ponto=null;pintar()}},Object.entries(AUTOS).map(([i,[n]])=>h('option',{value:i,selected:i===param},n))),h('button.of-b2',{onclick:()=>porPonto(p,param,som.agora())},ico('mais',28,2.6),'Ponto'),h('span.of-risco'),h('button.of-b2.q',{class:ferramenta==='lapis'?'on':'','aria-pressed':ferramenta==='lapis','aria-label':'Desenhar pontos com o clique',title:'Desenhar pontos com o clique',onclick:()=>{ferramenta=ferramenta==='lapis'?'cursor':'lapis';pintar()}},ico('lapis',30)),h('button.of-b2.q',{'aria-label':'Desfazer',disabled:!passado.length,onclick:desfazer},ico('desfaz',30)),h('button.of-b2.q',{'aria-label':'Refazer',disabled:!futuro.length,onclick:refazer},ico('refaz',30)),h('span.of-risco'),h('button.of-b2.q',{'aria-label':'Afastar',onclick:()=>zoom(E.zoom-.1)},ico('lupaMenos',30)),h('button.of-b2.q',{'aria-label':'Aproximar',onclick:()=>zoom(E.zoom+.1)},ico('lupaMais',30)),h('span.vao'),h('button.of-b2',{onclick:()=>{if(som.tocando){som.parar();return}irPara(Math.max(de,Math.min(ate-1,som.agora())));som.tocar()}},ico('tocar',30),'Ouvir trecho')),
    h('div.es-g21',null,h('section.of-painel.cu',{onwheel:e=>{if(W<T){janela.de=Math.max(0,Math.min(T-W,de+Math.sign(e.deltaY||e.deltaX)*W*.1));clearTimeout(janela.r);janela.r=setTimeout(pintar,60)}}},h('div.rg',null,marcas.map(t=>h('span',{style:`left:${(t-de)/W*100}%`},t-de<W*.028||ate-t<W*.028?'\u00a0':tempo(t,true)))),faixa(param,'#00f5dc'),faixa(outroP,LIL)),
      h('aside.of-painel.po',null,h('h2',null,'Ponto selecionado'),k?[h('label',null,'Tempo',M().campoTempo(ponto.ms/1000,'Tempo',v=>{const i=lista.indexOf(ponto),a=i?lista[i-1].ms+10:0,z=lista[i+1]?.ms-10||300000;mudar(()=>{ponto.ms=Math.round(Math.max(a,Math.min(z,v*1000)))})})),h('label',null,AUTOS[k][0],cv),h('label',null,'Curva',h('select',{disabled:!prox&&true,onchange:e=>e.target.value==='s'?suavizar(p,k):reta(p,k)},h('option',{value:'r',selected:!prox?.apoio},'Reta'),h('option',{value:'s',selected:!!prox?.apoio},'Suave'))),h('hr'),h('button.of-b2',{onclick:excluirPonto},ico('lixo',30),'Excluir ponto')]:h('p',null,'Clique num ponto da curva para ajustar. Para criar um, use "Ponto" ou dê dois cliques na curva.')))));
}

/* ---------- vazio e separação */
function telaVazia(){
  const v=versaoAtiva(),p=Pj();let miolo;
  if(separando){const b=barra(separando.p/100,()=>{},'Andamento'),t=h('p',null,separando.m);b.style.pointerEvents='none';separando.ao=()=>{b.valor(separando.p/100);t.textContent=separando.m};miolo=[h('h2.of-h1',null,'Separando as pistas'),t,b,h('p.dica',null,'Você pode usar outras telas enquanto isso. A separação fica guardada: na próxima vez abre na hora.')]}
  else if(!v)miolo=[h('h2.of-h1',null,'Escolha uma música para abrir no estúdio'),h('p',null,'Abra uma música criada na Biblioteca, em "Editar", ou crie uma prévia em Compor.'),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>window.irPara('bibliotecaR5')},'Abrir a Biblioteca'),h('button.of-b1',{onclick:()=>window.irPara('compositor')},'Ir para Compor'))];
  else miolo=[h('h2.of-h1.of-corta',null,p.titulo+' • '+v.nome),h('p',null,'Para mexer em cada instrumento, o Orfeu separa a música em voz, guitarra, baixo, bateria, piano e efeitos. O original não muda.'),h('div.of-acoes',null,h('button.of-b2',{onclick:tentar(semSeparar)},'Abrir sem separar'),h('button.of-b1',{onclick:tentar(separar)},ico('camadas',30),'Separar as pistas'))];
  raiz.replaceChildren(h('div.mu.es',null,h('div.mu-cab',null,h('span.cp',null,capa({nome:p.titulo,capa:p.capa})),h('span.of-risco'),h('div.tit.longo',null,nomeMusica(),h('span.sub.of-corta',null,p.estilo||'')),h('span.vao'),M().seg([['compor','Compor'],['editar','Editar versão'],['estudio','Estúdio']],'estudio',i=>{if(i!=='estudio'){window.irPara('compositor');M().irPasso(i)}})),h('section.of-painel.vazio',null,miolo)));
}
function trocarTransporte(x){const t=tp.agora();tp.parar();tp=x;if(x===som)x.ir(t)}
const saidas=[];
const TELAS={multi:telaMulti,ampla:telaAmpla,mix:telaMix,auto:telaAuto};
const DENSAS=['multi','master','sint','exportar','video'];
function ir(t){if(t==='multi'||t==='ampla')ultimaMulti=t;if(!TELAS[t]&&TROCA[t]){tp.parar();window.OFTelas.tecnica(TROCA[t]);return}tela=t;try{localStorage.setItem('of_estudio',t)}catch(_){}pintar()}
const TROCA={},ABA={video:'exportar'};
function pintar(){
  for(const f of limpar)f();limpar=[];if(!raiz?.isConnected||document.body.dataset.of!=='telaEstudio')return;
  const r=raiz.querySelector('.es-faixas'),pos=r&&[r.scrollLeft,r.scrollTop];
  document.body.classList.toggle('of-sem-player',!!E&&DENSAS.includes(tela));
  if(!E||!E.pistas.length||separando){telaVazia();return}
  assumir();for(const f of saidas)f(tela);
  if(tela!=='master'&&tp!==som)trocarTransporte(som);
  try{TELAS[tela]();const n=raiz.querySelector('.es-faixas');if(pos&&n)[n.scrollLeft,n.scrollTop]=pos;animar()}catch(e){console.error(e);raiz.replaceChildren(h('div.mu',null,h('div.of-nada',{role:'alert'},'Não consegui abrir esta tela. '+e.message)))}
}
const externo={estado:()=>({url:E?.url||'estudio',paused:!tp.tocando,currentTime:tp.agora(),duration:tp.fim()}),alternar:()=>tp.alternar(),ir:t=>tp.ir(t),passo:n=>{const s=(E.secoes||[]).map(s=>s.inicio),t=tp.agora();tp.ir(n>0?s.find(x=>x>t+.2)??tp.fim()-.1:s.filter(x=>x<t-1.5).pop()??0)},parar:()=>tp.parar(),get item(){return this.i?.nome===Pj().titulo&&this.i.capa===Pj().capa?this.i:this.i={nome:Pj().titulo,capa:Pj().capa}}};
let assumido=null;
function assumir(){if(E?.pistas.length&&(assumido!==E||!window.OF.externo)){assumido=E;window.OF.usarExterno(externo)}}
addEventListener('keydown',e=>{if(document.body.dataset.of!=='telaEstudio'||!E||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||document.querySelector('dialog[open]'))return;
  if(e.key===' '&&e.target.tagName!=='BUTTON'){e.preventDefault();e.stopImmediatePropagation();tp.alternar()}else if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();e.shiftKey?refazer():desfazer()}else if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='y'){e.preventDefault();refazer()}else if(e.ctrlKey&&e.key.toLowerCase()==='x'&&clip)cortar();else if(e.ctrlKey&&e.key.toLowerCase()==='c'&&clipAtual())copia={...clipAtual()};else if(e.ctrlKey&&e.key.toLowerCase()==='v'&&copia)colar(pista(),som.agora()*1000);
  else if(e.key==='Delete'){if(tela==='auto'&&ponto)excluirPonto();else if(clipAtual())mudar(()=>{E.clips=E.clips.filter(c=>c.id!==clip);clip=''})}},true);
new MutationObserver(()=>{if(document.body.dataset.of!=='telaEstudio'){document.body.classList.remove('of-sem-player');for(const f of limpar)f();limpar=[]}}).observe(document.body,{attributes:true,attributeFilter:['data-of']});
const ajuda=()=>window.OF.guia([{alvo:'.es-abas,.es-abd',titulo:'As partes do estúdio',texto:'Pistas, mesa de som, automação e o acabamento final, nesta ordem.'},{alvo:'.es-faixas',titulo:'As pistas',texto:'Arraste um trecho para mudar de lugar e puxe as bordas para encurtar. Clique na régua para ir a outro ponto.'},{alvo:'.es-g20 .tiras',titulo:'A mesa',texto:'Arraste o controle de cada pista. M silencia, S deixa só aquela tocando. Dois cliques voltam ao normal.'},{alvo:'.es-g21 .cu',titulo:'Automação',texto:'Dê dois cliques na curva para criar um ponto e arraste para cima ou para baixo.'},{alvo:'.es-g19 .pp,.es-g20 .fx',titulo:'Efeitos',texto:'Valem só para a pista escolhida.'}]);
window.OFTelas.nova('telaEstudio',{nome:'Estúdio',abrir:tentar(async r=>{
  raiz=r;catalogo??=(await outro('/api/arranjo/fx_catalogo')).efeitos;
  if(!Pj()){let i='';try{i=localStorage.getItem('of_musica')||''}catch(_){}if(i)await M().abrir(i).catch(()=>{});if(!Pj())window.OFMusica.usar(M().nova())}
  const p=Pj(),v=versaoAtiva();if(!E||p.estudio!==E){usar(null);if(p.estudio&&(!v||p.estudio.url===v.url||p.estudio.pistas.length&&!p.estudio.url))usar(p.estudio)}
  try{const t=localStorage.getItem('of_estudio');if(TELAS[t]&&!raiz.dono)tela=t}catch(_){}raiz.dono=1;document.body.dataset.of='telaEstudio';pintar();
})},{troca:[],area:'compositor',ajuda});
window.OFEstudio={ir,adicionar,aoSair:f=>saidas.push(f),trocarTransporte,get tp(){return tp},get raiz(){return raiz},mudar,marco,feito,desfazer,refazer,irPara,get tela(){return tela},get passado(){return passado.length},get futuro(){return futuro.length},linhaDoTempo,medidor,tempo,usar:e=>{usar(e);pintar()},som,misturar,paraMotor,TELAS,TROCA,pintar,esperar,get E(){return E},novoEstudio,novaPista,cabDenso,cabAmplo,animar,versaoAtiva,botaoPP,guardar,giro,barraDb:altura,num,db};
})();
