/* Ferramentas: volume em lote (42), restauração de vinil (24) e os dois juntos (42b). Uma fila só, fora da biblioteca e do aprendizado. */
(()=>{'use strict';
const {h,ico,capa,tempo,pedir,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra}=window.OF;
const ALTO={volume:50,vinil:85,lote:64},ESTADO={fila:['relogio','Aguardando'],andando:['engrenagem','Em andamento'],pronto:['certo','Concluído'],erro:['info','Não deu certo']};
let raiz=null,aba='volume',D=null,relogio=0,busca='',filtro='todos',sel=null,det=null,esc=null,tocando='',vez=0,partes={};
const viva=()=>raiz?.isConnected&&document.body.dataset.of==='telaLote';
const num=(v,c=1)=>v==null?'–':(v<0?'−':'')+Math.abs(v).toFixed(c).replace('.',','),mins=s=>s==null?'–':s<60?Math.round(s)+' s':s<3600?Math.round(s/60)+' min':Math.floor(s/3600)+' h '+Math.round(s%3600/60)+' min';
const hms=s=>[s/3600,s/60%60,s%60].map(v=>String(Math.floor(v)).padStart(2,'0')).join(':');
const rodando=()=>D&&['andando','pausando','cancelando'].includes(D.estado);
const item=()=>D.itens.find(x=>x.id===sel);
function juntar(n){const antes=D;D={...n,itens:n.itens||D?.itens||[]};for(const a of D.atuais||[]){const x=D.itens.find(x=>x.id===a.id);if(x){x.p=a.p;x.etapa=a.etapa}}return !antes||antes.rev!==D.rev}
async function puxar(){
  if(!viva())return;clearTimeout(relogio);const n=++vez;
  try{const r=await pedir('lote?rev='+(D?.rev??-1));if(n!==vez||!viva())return;const mudou=juntar(r);if(mudou&&!document.activeElement?.matches?.('.lo input[type=text]'))pintar();else andar()}catch(_){}
  relogio=setTimeout(puxar,rodando()?700:4000);
}
const comando=tentar(async(acao,mais={})=>{const r=await pedir('lote/comando',{acao,...mais});vez++;juntar(r);pintar();clearTimeout(relogio);relogio=setTimeout(puxar,300)});
let fila=Promise.resolve();
const ajustar=(d,redesenha=true)=>{Object.assign(D.cfg,d);if(redesenha)pintar();fila=fila.then(()=>pedir('lote/ajustes',d)).then(r=>{D.rev=r.rev;D.pasta=r.pasta}).catch(e=>avisar(e,true));return fila};

/* ---------- pôr na fila */
const chegou=r=>{if(r.novos||r.fora)avisar((r.novos?r.novos+(r.novos===1?' música entrou na fila.':' músicas entraram na fila.'):'Nada novo entrou na fila.')+(r.fora?' '+r.fora+' ficaram de fora.':''));puxar()};
const SOM='audio/*,video/*,.flac,.opus,.m4a,.aiff,.wma,.mkv';
const enviar=async(arqs,lista)=>{let t={novos:0,fora:0};for(const [i,a] of arqs.entries()){if(arqs.length>1)avisar(`Trazendo ${i+1} de ${arqs.length}…`);const c=new FormData();c.append('arquivo',a);if(lista)c.append('lista','1');const r=await pedir('lote/enviar',c);t.novos+=r.novos;t.fora+=r.fora}chegou(t)};
const por={
  arquivos:tentar(async()=>{const r=await pedir('lote/escolher',{tipo:'arquivos'});if(!r.semJanela)chegou(r);else escolherArquivos(SOM,true,tentar(l=>enviar(l)))}),
  pasta:tentar(async()=>{const r=await pedir('lote/escolher',{tipo:'pasta'});if(!r.semJanela){chegou(r);return}const c=h('input',{type:'text',placeholder:'C:\\Músicas'}),d=dialogo('Pasta com as músicas',h('label.of-linha',null,'Caminho completo',c),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{const r=await pedir('lote/pasta',{pasta:c.value});d.close();chegou(r)})},'Pôr na fila')))}),
  lista:tentar(async()=>{const r=await pedir('lote/escolher',{tipo:'lista'});if(!r.semJanela)chegou(r);else escolherArquivos('.txt,.m3u,.m3u8,.csv',false,tentar(l=>enviar(l,true)))}),
  biblioteca:tentar(async()=>{
    const t=(await pedir('biblioteca')).trabalhos.filter(x=>x.url),m=new Set();if(!t.length)throw Error('A biblioteca ainda não tem músicas criadas no Orfeu.');
    const area=h('div.lo-esc'),c=h('input',{type:'text',placeholder:'Buscar','aria-label':'Buscar na biblioteca',oninput:()=>ver()}),ver=()=>area.replaceChildren(...t.filter(x=>x.nome.toLowerCase().includes(c.value.toLowerCase())).slice(0,300).map(x=>marcar(x.nome,m.has(x),on=>on?m.add(x):m.delete(x))));ver();
    const d=dialogo('Da biblioteca',c,area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{if(!m.size)return;const r=await pedir('lote/biblioteca',{itens:[...m].map(x=>({url:x.url,nome:x.nome}))});d.close();chegou(r)})},'Pôr na fila')))})};
const botoes=()=>[['arqSom','+ Arquivos','arquivos'],['pasta','+ Pasta','pasta'],['lista','Importar lista','lista'],['camadas','Da biblioteca','biblioteca']].map(([i,n,k])=>h('button.of-b2.pr1',{onclick:por[k]},ico(i,28),n));

/* ---------- lista: só as linhas à vista existem, para aguentar milhares */
function visiveis(){const q=busca.toLocaleLowerCase('pt');return D.itens.map((x,i)=>[x,i]).filter(([x])=>(filtro==='todos'||x.estado===filtro)&&x.nome.toLocaleLowerCase('pt').includes(q))}
function lista(linha,cls){
  const al=ALTO[aba],caixa=h('div.li2',{class:cls,tabIndex:0,'aria-label':'Fila de arquivos'}),miolo=h('div.li3');caixa.append(miolo);let v=visiveis(),de=-1,feitas=new Map();
  const ver=()=>{const n=Math.ceil((caixa.clientHeight||900)/al)+6,i0=Math.max(0,Math.floor(caixa.scrollTop/al)-3);if(i0===de&&feitas.size)return;de=i0;const novo=new Map();for(const [x,i] of v.slice(i0,i0+n)){const e=feitas.get(x.id)||linha(x,i);novo.set(x.id,e)}miolo.replaceChildren(...[...novo.values()].map((e,k)=>{e.style.top=(i0+k)*al+'px';return e}));feitas=novo};
  miolo.style.height=v.length*al+'px';caixa.onscroll=ver;const o=new ResizeObserver(()=>{de=-1;ver()});o.observe(caixa);
  caixa.andar=()=>{for(const a of D.atuais||[])feitas.get(a.id)?.andar?.()};
  caixa.mostrar=()=>{const k=v.findIndex(([x])=>x.id===D.atual?.id);if(k>=0){const y=k*al;if(y<caixa.scrollTop||y+al>caixa.scrollTop+caixa.clientHeight){caixa.scrollTop=y-al*2;ver()}}};
  if(!v.length)miolo.append(h('p.of-nada',null,D.itens.length?'Nenhum arquivo com este filtro.':'A fila está vazia. Traga arquivos, uma pasta ou uma lista.'));
  requestAnimationFrame(()=>{caixa.scrollTop=partes.rol||0;ver();if(partes.ult!==D.atual?.id){partes.ult=D.atual?.id;caixa.mostrar()}});caixa.addEventListener('scroll',()=>partes.rol=caixa.scrollTop);return partes.lista=caixa;
}
const estado=x=>x.estado==='andando'?(x.etapa||'Em andamento'):!x.marcado&&x.estado==='fila'?'Desmarcado':x.estado==='pronto'&&x.medida?.antes!=null&&x.medida.depois!=null&&aba==='volume'?`Concluído · ${num(x.medida.antes)} → ${num(x.medida.depois)} LUFS`:ESTADO[x.estado][1];
const icoEstado=x=>h('i.ie',{class:x.estado},ico(ESTADO[x.estado][0],x.estado==='pronto'?20:30,x.estado==='pronto'?3.4:1.9));
const trilho=x=>{const i=h('i'),b=h('div.tr1',{class:x.estado},i),t=h('span',null,x.p+'%');const a=()=>{i.style.width=x.p+'%';t.textContent=x.p+'%'};a();return [b,t,a]};
const opcoes=(x,e)=>menu(e.currentTarget||e.target,[x.estado==='erro'&&{nome:'Tentar de novo',icone:'repetir',acao:()=>comando('marcar',{ids:[x.id],on:true})},{nome:'Ver detalhe do sinal',icone:'ondas',acao:()=>{sel=x.id;det=esc=null;aba='vinil';pintar()}},x.estado!=='andando'&&{nome:'Tirar da fila',icone:'lixo',acao:()=>comando('tirar',{ids:[x.id]})}]);
function linhaVolume(x,i){const [b,t,a]=trilho(x),et=h('span.et1',null,estado(x)),e=h('div.lv1',{class:x.estado+(x.marcado?'':' fora'),title:x.erro||''},h('span',null,i+1),h('span.nm1',null,ico('arqSom',32),h('b.of-corta',null,x.nome)),h('span.nm1',null,icoEstado(x),x.erro?h('span.of-corta',null,x.erro):et),x.estado==='pronto'?h('span.tt1',null,'100%'):h('span.tt1',null,b,t),h('button.of-ic',{'aria-label':'Opções de '+x.nome,onclick:e=>opcoes(x,e)},ico('pontos',28)));e.andar=()=>{a();et.textContent=estado(x)};return e}
function linhaVinil(x){const t=h('span',null,x.p+'%'),e=h('button.lv2',{class:(x.id===sel?'on ':'')+x.estado+(x.marcado?'':' fora'),title:x.erro||'',onclick:()=>{if(sel===x.id)return;parar();sel=x.id;det=esc=null;pintar()},oncontextmenu:ev=>{ev.preventDefault();opcoes(x,ev)}},capa({nome:x.nome}),h('b.of-corta',null,x.nome),x.estado==='erro'?ico('info',28):t);e.andar=()=>t.textContent=x.p+'%';return e}
function linhaLote(x){const [b,t,a]=trilho(x),c=D.cfg,et=h('span.of-corta',null,[c.restaurar&&'Restauração',c.nivelar&&'Volume'].filter(Boolean).join(', ')),e=h('div.lv3',{class:(x.id===sel?'on ':'')+x.estado,title:x.erro||'',onclick:ev=>{if(ev.target.closest('button')||sel===x.id)return;parar();sel=x.id;det=esc=null;pintar()},oncontextmenu:ev=>{ev.preventDefault();opcoes(x,ev)}},marcar('',x.marcado,on=>{x.marcado=on;comando('marcar',{ids:[x.id],on})}),h('span.nm2',null,capa({nome:x.nome}),h('b.of-corta',null,x.nome)),h('span.nm1',null,ico('ondas',26),et),h('span.tp1',null,t,b),h('span.nm1.es1',{class:x.estado},icoEstado(x),h('span.of-corta',null,x.estado==='fila'?(x.marcado?'Na fila':'Desmarcada'):x.estado==='andando'?x.etapa||'Em andamento':ESTADO[x.estado][1])));e.andar=a;return e}

/* ---------- gráfico: o som como está e como fica */
const buscarDetalhe=tentar(async(mais={})=>{const x=item();if(!x)return;const n=sel;det={espera:true};const r=await pedir('lote/detalhe',{id:x.id,dura:partes.dura||.03,...mais}).catch(e=>({erro:e.message}));if(n!==sel||!viva())return;det=r;partes.grafico?.()});
function grafico(){
  const c=h('canvas.gf1',{'aria-label':'Forma do som antes e depois da restauração'}),n=h('p.gf2'),cx=h('div.gf0',null,c,n);
  const pinta=()=>{const r=c.getBoundingClientRect();if(!r.width)return;const d=devicePixelRatio||1,W=c.width=Math.round(r.width*d),A=c.height=Math.round(r.height*d),g=c.getContext('2d'),z=window.OF.escala()*d,E=aba==='lote'?56*z:0,B=34*z,L=W-E,H=A-B;g.clearRect(0,0,W,A);
    g.strokeStyle='#12344c';g.lineWidth=1;g.beginPath();for(let i=0;i<=20;i++){const x=E+L*i/20;g.moveTo(x,0);g.lineTo(x,H)}for(let i=0;i<=12;i++){g.moveTo(E,H*i/12);g.lineTo(W,H*i/12)}g.stroke();
    n.textContent=!item()?'Escolha uma música da fila.':det?.erro||(!det||det.espera?'Lendo o som…':'');n.hidden=!n.textContent;if(!det?.original)return;
    const top=Math.max(.05,...det.original.map(Math.abs),...det.refeito.map(Math.abs))*1.08,X=(i,t)=>E+L*i/(t-1),Y=v=>H/2-v/top*H/2;
    g.font=`500 ${22*z}px Figtree`;g.fillStyle='#d6e4ea';if(E){g.textAlign='right';for(const v of [1,.5,0,-.5,-1]){const y=Y(v*top/1.08);g.fillText(num(v*top/1.08,2),E-8*z,Math.max(18*z,Math.min(H,y+8*z)))}}
    for(let i=0;i<=5;i++){g.textAlign=i===0?'left':i===5?'right':'center';const s=det.inicio+det.dura*i/5;g.fillText(det.dura<2?`${tempo(Math.floor(s),true)},${String(Math.floor(s%1*1000)).padStart(3,'0')}`:tempo(s,true),E+L*i/5,A-6*z)}
    const cheio=det.original.length>1400&&det.dura>.03,risca=(v,cor,e)=>{g.strokeStyle=cor;g.lineWidth=e*z;g.lineJoin='round';g.beginPath();v.forEach((y,i)=>i?g.lineTo(X(i,v.length),Y(y)):g.moveTo(X(i,v.length),Y(y)));g.stroke()};risca(det.original,'#d58cff',cheio?1.4:3);risca(det.refeito,'#19e6d2',cheio?1:2.4)};
  partes.grafico=pinta;new ResizeObserver(pinta).observe(c);
  let x0=null;c.onpointerdown=e=>{if(!det?.original)return;x0=[e.clientX,det.inicio];c.setPointerCapture(e.pointerId)};c.onpointerup=e=>{if(!x0)return;const dx=(e.clientX-x0[0])/c.getBoundingClientRect().width*det.dura,i=x0[1];x0=null;if(Math.abs(dx)>det.dura*.01)buscarDetalhe({inicio:Math.max(0,i-dx)})};
  c.onwheel=e=>{e.preventDefault();zoom(e.deltaY<0?-1:1)};if(item()&&!det)buscarDetalhe();requestAnimationFrame(pinta);return cx;
}
const PASSOS=[.004,.01,.03,.1,.3,1,3,10,30,60];
function zoom(d){if(!det?.original)return;const i=PASSOS.indexOf(partes.dura||.03),n=PASSOS[Math.max(0,Math.min(PASSOS.length-1,i+d))];if(n===(partes.dura||.03))return;partes.dura=n;buscarDetalhe({inicio:Math.max(0,det.inicio+det.dura/2-n/2)})}
/* ouvir: três sons com o mesmo volume, no mesmo ponto */
let sons=null;const parar=()=>{if(sons)for(const a of Object.values(sons))a.pause();sons=null;tocando=''};
const ouvir=tentar(async qual=>{
  if(!item())throw Error('Escolha uma música da fila.');if(qual==='ab')qual=tocando==='original'?'refeito':tocando==='refeito'?'original':'original';else if(tocando===qual){parar();botoesSom();return}
  document.querySelector('#audio').pause();const n=sel;if(!esc){avisar('Preparando 30 segundos para comparar…');const r=await pedir('lote/escuta',{id:sel,inicio:det?.inicio||0});if(n!==sel||!viva())return;esc=r}
  if(!sons){sons={};for(const k of ['original','refeito','diferenca']){const a=new Audio(esc[k]);a.preload='auto';a.loop=true;sons[k]=a}}
  const t=tocando?sons[tocando].currentTime:0;for(const a of Object.values(sons))a.pause();const a=sons[qual];if(t)a.currentTime=t;await a.play();tocando=qual;botoesSom();
  if(qual==='diferenca'&&(esc.diferenca_db==null||esc.diferenca_db<-60))avisar('Quase nada mudou neste trecho: a diferença é praticamente silêncio.');
});
function botoesSom(){partes.ab?.replaceChildren(ico(tocando&&tocando!=='diferenca'?'troca':'fone',30),tocando==='original'?'Ouvindo A, original':tocando==='refeito'?'Ouvindo B, restaurada':'Ouvir A/B');partes.df?.replaceChildren(ico(tocando==='diferenca'?'pararQ':'ondas',30),tocando==='diferenca'?'Parar':'Ouvir diferença');partes.pa&&(partes.pa.hidden=!tocando)}
const som2=()=>{const r=[partes.pa=h('button.of-b2',{'aria-label':'Parar de ouvir',onclick:()=>{parar();botoesSom()}},ico('pararQ',26)),partes.ab=h('button.of-b2.ci',{onclick:()=>ouvir('ab')}),partes.df=h('button.of-b2',{onclick:()=>ouvir('diferenca')})];botoesSom();return r};
const legenda=()=>h('span.lg0',null,h('i',{style:'background:#d58cff'}),h('span',null,'Original'),h('i',{style:'background:#19e6d2'}),h('span',null,'Restaurada'));

/* ---------- ajustes */
const escolha=(l,k,r,conv=v=>v)=>h('select',{'aria-label':r,onchange:e=>ajustar({[k]:conv(e.target.value)})},l.map(([v,n])=>h('option',{value:v,selected:String(v)===String(D.cfg[k])},n)));
const chave=(k,n)=>h('button.ch1',{role:'switch','aria-checked':D.cfg[k],'aria-label':n,class:D.cfg[k]?'on':'',onclick:()=>{const o=k==='restaurar'?'nivelar':'restaurar';if(D.cfg[k]&&!D.cfg[o]){avisar('Deixe pelo menos uma das duas ligada.');return}ajustar({[k]:!D.cfg[k]})}});
const refazSinal=()=>{parar();det=esc=null;partes.dura=partes.dura||.03;clearTimeout(partes.espera);partes.espera=setTimeout(()=>{if(viva()&&aba!=='volume')buscarDetalhe()},350)};
const intensidade=()=>{const o=h('output',null,Math.round(D.cfg.intensidade*100)+'%');return h('div.in0',null,h('div',null,h('span',null,'Intensidade'),o),barra(D.cfg.intensidade,v=>{v=Math.round(v*100)/100;o.textContent=Math.round(v*100)+'%';D.cfg.intensidade=v;clearTimeout(partes.t);partes.t=setTimeout(()=>{ajustar({intensidade:v},false);refazSinal()},300)},'Intensidade'))};
const opc=(k,n)=>marcar(n,D.cfg[k],on=>{ajustar({[k]:on},false);if(k==='picos')refazSinal()});
const estilos=()=>escolha([['auto','Automático'],['vinil','Vinil'],['goma','Disco de 78 rotações'],['fita','Fita cassete']],'estilo','Estilo');
const nivelar=()=>{const t=escolha([[0,'0 dBTP'],[-1,'−1 dBTP'],[-1.5,'−1,5 dBTP'],[-2,'−2 dBTP'],[-3,'−3 dBTP']],'teto','Teto',Number);return h('div.nv0',{class:D.cfg.nivelar?'':'des'},h('label',null,'Modo',escolha([['ambos','Entre e dentro'],['entre','Só entre músicas'],['dentro','Só dentro de cada']],'modo','Modo')),h('label',null,'Volume médio',escolha([[-9,'−9 LUFS, bem alto'],[-11,'−11 LUFS, alto'],[-14,'−14 LUFS, streaming'],[-16,'−16 LUFS, padrão'],[-18,'−18 LUFS'],[-23,'−23 LUFS, TV']],'alvo','Volume médio',Number)),h('label',{class:D.cfg.modo==='entre'?'des':''},'Variação',escolha([['larga','Leve, mantém mais'],['media','Média'],['curta','Forte, mais constante']],'faixa','Variação dentro da música')),h('label',null,'Teto (pico)',t),opc('silencios','Não levantar trechos silenciosos'))};
const pasta=tentar(async()=>{let v;try{v=(await pedir('estudio/escolher-pasta',{})).pasta}catch(_){const c=h('input',{type:'text',value:D.pasta}),d=dialogo('Pasta de destino',h('label.of-linha',null,'Caminho completo',c),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{d.close();ajustar({destino:c.value.trim()}).then(pintar)}},'Usar esta pasta')));return}if(v)ajustar({destino:v}).then(pintar)});
const destino=()=>h('button.of-b2.ds0',{title:D.pasta,'aria-label':'Mudar a pasta de destino',onclick:pasta},ico('pasta',28),h('span',null,D.pasta.split(/[\\/]/).filter(Boolean).slice(-2).join(' › ')));
const abrirPasta=()=>h('button.of-b2',{onclick:tentar(()=>pedir('lote/abrir',{}))},ico('pasta',28),'Abrir pasta');
const falta=()=>D.itens.filter(x=>x.estado==='fila'&&x.marcado).length;
function acao(cls='of-b2'){const e=D.estado;return e==='andando'?h('button.of-b2.pz1',{onclick:()=>comando('pausar')},ico('pausar',28),'Pausar'):e==='pausando'?h('button.of-b2.pz1',{disabled:true},'Pausando ao fim desta…'):e==='cancelando'?h('button.of-b2.pz1',{disabled:true},'Cancelando…'):h('button.of-b1.pz1',{disabled:!falta(),onclick:()=>comando('comecar')},ico('tocar',26),e==='pausado'?'Continuar':'Começar')}
const cancelar=()=>h('button.of-b2',{disabled:!rodando()&&!D.itens.length,onclick:async()=>{if(rodando()){if(await perguntar('Cancelar o lote?','A música que está no meio volta para a fila. As que já ficaram prontas continuam na pasta.','Cancelar o lote',{perigo:true}))comando('cancelar')}else if(await perguntar('Esvaziar a fila?','Os arquivos originais e as cópias prontas não são apagados.','Esvaziar'))comando('tirar',{ids:D.itens.map(x=>x.id)})}},ico(rodando()?'x':'lixo',28,2.2),rodando()?'Cancelar':'Esvaziar');
/* progresso que anda sozinho */
function andar(){for(const f of partes.vivos||[])f();partes.lista?.andar();if(partes.ult!==D.atual?.id){partes.ult=D.atual?.id;partes.lista?.mostrar()}}
const vivo=f=>{(partes.vivos??=[]).push(f);f()};
const texto=(f,cls='')=>{const e=h('span',{class:cls});vivo(()=>e.textContent=f());return e};
const geral=()=>{const i=h('i'),b=h('div.pg0',{role:'progressbar','aria-label':'Progresso geral'},i);vivo(()=>{i.style.width=D.geral+'%';b.setAttribute('aria-valuenow',Math.round(D.geral))});return b};
const contagem=()=>`${D.prontos} de ${D.total} ${D.total===1?'concluída':'concluídas'}${D.erros?', '+D.erros+' com erro':''}`;
const resta=()=>D.estado==='pausado'?'Em pausa':!rodando()?(D.total&&D.prontos===D.total?'Tudo pronto':'Pronto para começar'):'Restam cerca de '+mins(D.resta);
const troca=v=>{parar();aba=v;try{localStorage.setItem('of_lote',v)}catch(_){}partes={dura:partes.dura};if(!rodando()&&v!=='lote'){const c={restaurar:v==='vinil',nivelar:v==='volume'};if(D.cfg.restaurar!==c.restaurar||D.cfg.nivelar!==c.nivelar)ajustar(c,false)}if(det&&!det.original)det=null;pintar()};
const risco=()=>h('span.of-risco');

/* ---------- 42 */
function volume(){
  return h('div.lo.vo',null,h('nav.lo-ab',null,h('button.on',null,'Ajuste de volume'),h('button',{onclick:()=>troca('vinil')},'Restauração de vinil'),h('span.vao'),h('button.fp0',{onclick:()=>troca('lote')},'Fila de processamento ',texto(()=>Math.round(D.geral)+'%'))),
    h('header.vo0',null,ico('ajustes',62,1.7),risco(),h('div',null,h('h1',null,'Ajuste de volume em lote'),h('p',null,'Arquivos externos',h('i',null,'•'),'Sem mineração',h('i',null,'•'),'Fora da biblioteca')),h('span.vao'),h('div.bt0',null,botoes())),
    h('section.of-painel.pg1',null,h('div',null,h('h2',null,'Progresso geral',texto(()=>Math.round(D.geral)+'%','ci')),geral(),h('p',null,texto(contagem),risco(),h('span',null,'Tempo decorrido ',texto(()=>hms(D.gasto))),risco(),texto(resta))),risco(),h('div.pa0',null,acao(),h('button.of-b2',{onclick:()=>{const d=dialogo('Ajustes do volume',h('div.lo.lo-dl',null,nivelar(),opc('dinamica','Preservar dinâmica')),h('div.of-acoes',null,h('button.of-b1',{onclick:()=>d.close()},'Pronto')))}},ico('ajustes',26),'Ajustes'))),
    h('section.of-painel.fi0',null,h('div.fi1',null,ico('lista',40,2),h('h2',null,'Fila de arquivos'),h('span.vao'),h('select',{'aria-label':'Mostrar',onchange:e=>{filtro=e.target.value;partes.rol=0;pintar()}},[['todos','Todos'],['fila','Aguardando'],['pronto','Concluídos'],['erro','Com erro']].map(([v,n])=>h('option',{value:v,selected:v===filtro},n))),risco(),h('label.bu0',null,ico('busca',32),h('input',{type:'text',placeholder:'Buscar arquivo…','aria-label':'Buscar arquivo',value:busca,oninput:e=>{busca=e.target.value;partes.rol=0;const n=lista(linhaVolume);document.querySelector('.fi0 .li2').replaceWith(n)}}))),
      h('div.lv1.cab',null,h('span',null,'Nº'),h('span',null,'Arquivo'),h('span',null,'Etapa'),h('span',null,'Progresso')),lista(linhaVolume),
      h('footer',null,h('b',null,'Destino'),destino(),abrirPasta(),risco(),h('span.or0',null,ico('certo',28,2.4),'Originais preservados'),h('span.vao'),rodando()?h('button.of-b1',{onclick:()=>{window.irPara('telaBiblioteca');avisar('O lote continua sozinho. Volte em Ferramentas quando quiser.')}},'Continuar em segundo plano'):cancelar())));
}
/* ---------- 24 */
function vinil(){
  const x=item();
  return h('div.lo.vi',null,h('nav.lo-ab.gr',null,h('button',{onclick:()=>troca('volume')},ico('ondas',34),'Volume em lote'),h('button.on',null,ico('disco',34),'Vinil • Restauração'),h('span.vao'),h('button.fp0',{onclick:()=>troca('lote')},'Os dois juntos')),
    h('div.vi0',null,botoes(),h('span.vao'),risco(),h('span',null,'Fila temporária • Sem mineração ou aprendizado')),
    h('div.g24',null,h('section.of-painel.fl2',null,h('h2',null,`Fila (${D.itens.length})`),lista(linhaVinil)),
      h('section.of-painel.sg0',null,h('h2',null,h('span.qi',null,ico('ondas',30)),h('b.of-corta',null,(x?x.nome.replace(/\.[^.]+$/,'')+' • ':'')+'Detalhe do sinal'),h('span.vao'),legenda()),grafico(),h('footer',null,'Zoom:',h('button.of-b2.zz',{'aria-label':'Afastar',onclick:()=>zoom(1)},ico('menos',24,2.6)),h('button.of-b2.zz',{'aria-label':'Aproximar',onclick:()=>zoom(-1)},ico('mais',24,2.6)),h('span.vao'),som2())),
      h('section.of-painel.re0',null,h('h2',null,h('span.qi',null,ico('ajustes',30)),'Restauração'),opc('picos','Detectar picos cortados'),intensidade(),opc('dinamica','Preservar dinâmica'),h('label.es2',null,'Estilo',estilos()))),
    h('section.of-painel.pf0',null,h('div',null,h('div.pf1',null,h('h2',null,'Progresso geral ',texto(()=>Math.round(D.geral)+'%')),geral()),risco(),texto(contagem),risco(),h('span',null,'Decorrido ',texto(()=>mins(D.gasto))),risco(),texto(resta),risco(),acao(),cancelar()),
      h('div',null,ico('pasta',34),'Destino:',destino(),abrirPasta(),risco(),opc('biblioteca','Guardar na biblioteca (só as que vieram dela)'))));
}
/* ---------- 42b */
function lote(){
  const x=item(),todos=D.itens.length&&D.itens.every(x=>x.marcado);
  return h('div.lo.lt2',null,h('div.vi0',null,h('h1',null,ico('camadas',34),'Processamento em lote'),risco(),botoes(),h('span.vao'),h('button.of-b2.pr1',{onclick:()=>troca(D.cfg.restaurar&&!D.cfg.nivelar?'vinil':'volume')},ico('seta',26),'Voltar')),
    h('div.g42',null,h('section.of-painel.fl3',null,h('h2',null,ico('nota',30),D.itens.length+(D.itens.length===1?' música':' músicas'),h('small',null,'Fila temporária • Sem mineração ou aprendizado')),h('div.lv3.cab',null,marcar('',todos,on=>comando('marcar',{ids:null,on})),h('span',null,'Arquivo'),h('span',null,'Etapa'),h('span',null,'Progresso'),h('span',null,'Estado')),lista(linhaLote)),
      h('section.of-painel.sg0',null,h('h2',null,ico('ondas',30),h('b.of-corta',null,x?x.nome.replace(/\.[^.]+$/,''):'Detalhe do sinal'),h('span.vao'),legenda(),risco(),h('button.of-ic',{'aria-label':'Aproximar',onclick:()=>zoom(-1)},ico('lupaMais',30)),h('button.of-ic',{'aria-label':'Afastar',onclick:()=>zoom(1)},ico('lupaMenos',30)),som2()),grafico()),
      h('section.of-painel.re0',null,h('h2',null,ico('ondas',30),'Vinil • Restauração',h('span.vao'),chave('restaurar','Restauração')),h('p',null,'Reduz ruído e estalos e refaz picos cortados.'),h('div',{class:D.cfg.restaurar?'':'des'},intensidade(),h('label.es2',null,'Estilo',estilos()),opc('picos','Reconstruir picos cortados'),opc('dinamica','Preservar dinâmica'))),
      h('section.of-painel.re0',null,h('h2',null,ico('som',30),'Nivelar volume',h('span.vao'),chave('nivelar','Nivelar volume')),h('p',null,'Deixa todas no mesmo volume.'),nivelar())),
    h('section.of-painel.pf0',null,h('div',null,'Progresso geral:',geral(),texto(()=>Math.round(D.geral)+'%'),risco(),texto(contagem),risco(),h('span',null,'Decorrido: ',texto(()=>mins(D.gasto))),risco(),texto(resta),h('span.vao'),acao(),cancelar()),
      h('div',null,'Destino:',destino(),abrirPasta(),risco(),opc('biblioteca','Guardar na biblioteca (só as que vieram dela)'),h('span.vao'),h('span.or0',null,ico('info',28),'Originais preservados'))));
}
function pintar(){if(!viva()||!D)return;if(!item()){sel=(D.atual&&D.atual.id)||D.itens[0]?.id||null;det=esc=null}partes={dura:partes.dura,rol:partes.rol,ult:partes.ult,espera:partes.espera,t:partes.t};raiz.replaceChildren({volume,vinil,lote}[aba]())}
const sair=()=>{if(document.body.dataset.of!=='telaLote'){clearTimeout(relogio);parar()}};
new MutationObserver(sair).observe(document.body,{attributes:true,attributeFilter:['data-of']});
window.OFLote={ir:v=>{aba=v;window.irPara('telaLote')},puxar,get D(){return D}};
window.OFTelas.nova('telaLote',{nome:'Volume em lote e vinil',abrir:tentar(async r=>{raiz=r;document.body.dataset.of='telaLote';D=null;partes={};det=esc=null;juntar(await pedir('lote'));troca(aba);puxar()})},{area:'ferramentas',ajuda:()=>window.OF.guia([{alvo:'.lo .pr1',titulo:'Traga as músicas',texto:'Escolha arquivos, uma pasta inteira ou uma lista de caminhos. Elas ficam só nesta fila.'},{alvo:'.lo .re0, .lo .pa0',titulo:'Escolha o que fazer',texto:'Os ajustes valem para todas as músicas da fila.'},{alvo:'.lo .ds0',titulo:'Pasta das cópias',texto:'Cada música pronta é uma cópia nova aqui. O original não muda.'},{alvo:'.lo .pz1',titulo:'Comece',texto:'Uma música por vez. Você pode pausar, sair da tela e continuar depois.'}])});
})();
