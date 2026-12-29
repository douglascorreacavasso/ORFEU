/* Estúdio, tela 22: masterização. Compara a mixagem (A) com o acabamento (B) e mostra medidas do próprio áudio. */
(()=>{'use strict';
const {h,ico,tempo,pedir,onda,menu,avisar,tentar,dialogo,perguntar,marcar}=window.OF,S=window.OFEstudio;
const NOMES={eq:'EQ paramétrico',compressor:'Compressor',dinamico:'EQ dinâmico',saturacao:'Saturação',excitador:'Excitador',largura:'Largura estéreo',limitador:'Limitador'};
const CORB=['#ff3fd0','#ffe21c','#22e06a','#00f5dc','#2f86ff','#a855f7'];
const v1=(v,c=1)=>(v<0?'−':v>0?'+':'')+Math.abs(v).toFixed(c).replace('.',','),v0=(v,c=1)=>(v<0?'−':'')+Math.abs(v).toFixed(c).replace('.',',');
const hzTxt=v=>v>=1000?(v/1000).toFixed(v>=10000?1:2).replace('.',',')+' kHz':Math.round(v)+' Hz';
const lerNum=t=>{const k=/k/i.test(t)?1000:1;return parseFloat(String(t).replace('−','-').replace(/\s/g,'').replace(',','.'))*k};
const B=(tipo,hz,db,q)=>({tipo,hz,db,q});
const etapa=(tipo,params,ligado=true)=>({tipo,ligado,params});
const base=(bandas,x={})=>[etapa('eq',{bandas}),etapa('compressor',{limiar:-18,razao:x.razao||2,ataque:10,soltura:120,joelho:2.8,ganho:x.comp??1,modo:'rms'}),etapa('dinamico',{hz:3000,limiar:12,razao:2,faixa:3},!!x.din),etapa('saturacao',{quanto:x.sat||8},!!x.sat),etapa('excitador',{quanto:x.exc||12,hz:7500},!!x.exc),etapa('largura',{largura:x.larg??10,centro:0,mono:x.mono??100}),etapa('limitador',{ganho:x.ganho??4,teto:-1,antecipa:1,soltura:100,modo:'real'})];
const PRESETS={
  'Master profissional (Streaming)':()=>base([B('grave',60,1,.7),B('sino',240,-.5,1),B('sino',420,-1.5,1.4),B('sino',2500,.8,.9),B('sino',8000,1,.7),B('agudo',16000,1,.6)]),
  'Voz em destaque':()=>base([B('grave',70,0,.7),B('sino',220,-1.5,1),B('sino',500,-1,1.2),B('sino',3000,2,.9),B('sino',7000,1,.8),B('agudo',14000,1.5,.7)],{larg:0,din:1}),
  'Graves firmes':()=>base([B('grave',65,2.5,.7),B('sino',250,-1.5,1),B('sino',450,-1,1.4),B('sino',2500,.5,.9),B('sino',8000,.5,.7),B('agudo',15000,1,.6)],{mono:140,sat:12}),
  'Suave, para acústico':()=>base([B('grave',80,.5,.7),B('sino',240,0,1),B('sino',400,-.5,1.2),B('sino',2500,.5,.9),B('sino',8000,.8,.7),B('agudo',16000,.8,.6)],{razao:1.5,comp:0,ganho:2,larg:5}),
  'Alto, para festa':()=>base([B('grave',55,2,.7),B('sino',240,-1,1),B('sino',420,-2,1.4),B('sino',2500,1.2,.9),B('sino',8000,1.8,.7),B('agudo',16000,1.5,.6)],{razao:3,comp:2.5,ganho:8,sat:18,exc:18,larg:18})};
const meus=()=>{try{return JSON.parse(localStorage.getItem('of_masters')||'{}')}catch(_){return {}}},gravarMeus=m=>localStorage.setItem('of_masters',JSON.stringify(m));
const copia=x=>JSON.parse(JSON.stringify(x));
let sel='eq',ver={eq:true,l:true,r:true},an={quem:'b',n:8192,janela:'hann',leitura:'media'};
/* resultado da vez: mix (A), masterizada (B) e as medidas de cada uma */
const R={A:null,B:null,mA:null,mB:null,chave:'',estado:'',erro:''};let relogio=0,rodando=false,denovo=false,lado='b',igualar=false;
const E=()=>S.E;
function mestre(){const e=E();e.mestre??={preset:'Master profissional (Streaming)',ligada:true,exportar:true,etapas:PRESETS['Master profissional (Streaming)']()};return e.mestre}
const et=t=>mestre().etapas.find(e=>e.tipo===t);
const cadeia=()=>mestre().ligada?mestre().etapas:[];

/* ---------- comparação A/B: os dois tocam juntos e só um é ouvido, então a troca é na hora */
const AB=(()=>{
  const a=new Audio(),b=new Audio(),ouv=new Set();let pos=0,vigia=0,laco=null;a.preload=b.preload='auto';
  const avisa=()=>{for(const f of ouv)f();dispatchEvent(new Event('orfeu:player-position'))};
  const vol=()=>{const d=igualar&&R.mA?.lufs!=null&&R.mB?.lufs!=null?R.mB.lufs-R.mA.lufs:0;a.volume=lado==='a'||!R.B?Math.min(1,10**(Math.min(0,d)/20)):0;b.volume=lado==='b'?Math.min(1,10**(-Math.max(0,d)/20)):0};
  const t=()=>a.paused?pos:a.currentTime;
  a.onended=()=>{pos=0;b.pause();clearInterval(vigia);avisa()};
  return {vol,get tocando(){return !a.paused},agora:t,fim:()=>a.duration||S.som.fim(),
    trocar(k,url){const x=k==='a'?a:b,u=url||'';if(x.dataset.u===u)return;const on=!a.paused;x.dataset.u=u;if(!u){x.removeAttribute('src');x.load();return}x.src=u;x.currentTime=t();if(on&&k==='b')x.play().catch(()=>{});vol()},
    async tocar(){if(!R.A){avisar('A mixagem ainda está sendo preparada.');return}vol();a.currentTime=b.currentTime=pos;await Promise.all([a.play(),R.B&&b.play()].filter(Boolean)).catch(()=>{});clearInterval(vigia);vigia=setInterval(()=>{if(R.B&&Math.abs(a.currentTime-b.currentTime)>.03){b.currentTime=a.currentTime}if(laco&&a.currentTime>=laco[1])AB.ir(laco[0]);avisa()},60);avisa()},
    parar(){pos=t();a.pause();b.pause();clearInterval(vigia);avisa()},alternar(){a.paused?AB.tocar():AB.parar()},ir(x){pos=Math.max(0,Math.min(AB.fim(),x));if(a.src)a.currentTime=pos;if(b.src)b.currentTime=pos;avisa()},
    niveis:()=>null,ouvir:f=>{ouv.add(f);return ()=>ouv.delete(f)},repetir:x=>{laco=x},get laco(){return laco}};
})();

/* ---------- preparar o som: mixagem, masterização e medidas, sem travar a tela */
const opMed=()=>({n:an.n,janela:an.janela,leitura:an.leitura});
async function preparar(){
  if(rodando){denovo=true;return}rodando=true;const dono=E();
  try{
    do{denovo=false;const vale=()=>E()===dono;
      R.erro='';R.estado='Juntando as pistas…';estado();
      const A=await S.misturar();if(!vale())return;
      if(A!==R.A){R.A=A;R.B=R.mA=R.mB=null;R.chave='';AB.trocar('a',A);AB.trocar('b','')}
      if(!R.mA){R.estado='Medindo…';estado();R.mA=await pedir('estudio/medidas',{url:A,...opMed()})}
      const k=JSON.stringify([A,cadeia()]);if(k!==R.chave){R.estado='Aplicando o acabamento…';estado();const r=await pedir('estudio/master',{url:A,etapas:cadeia(),previa:true,inteira:true});if(!vale())return;R.B=r.url;R.mB=JSON.stringify(opMed())===JSON.stringify({n:8192,janela:'hann',leitura:'media'})?r.medidas:await pedir('estudio/medidas',{url:r.url,...opMed()});R.chave=k;AB.trocar('b',r.url)}
    }while(denovo);
    R.estado='';
  }catch(e){R.estado='';R.erro=e.message}finally{rodando=false;AB.vol();if(S.tela==='master')S.pintar()}
}
const pedirPreparo=()=>{clearTimeout(relogio);relogio=setTimeout(preparar,700)};
function estado(){for(const e of S.raiz?.querySelectorAll('.ms-est')||[])e.textContent=R.erro||R.estado}
const muda=(fn,refaz=true)=>{S.mudar(()=>{fn();mestre().preset=''},refaz);pedirPreparo()};
const solta=()=>{S.feito();pedirPreparo()};
async function remedir(){R.mA=R.mB=null;S.pintar();try{const [a,b]=await Promise.all([pedir('estudio/medidas',{url:R.A,...opMed()}),R.B&&pedir('estudio/medidas',{url:R.B,...opMed()})]);R.mA=a;R.mB=b}catch(e){avisar(e,true)}S.pintar()}

/* ---------- peças */
/* campo com número e setas; aceita digitar, roda do mouse e teclado */
function passo(valor,{lo,hi,ps,mostra,ao,rotulo,cls=''}){
  const i=h('input',{type:'text','aria-label':rotulo,value:mostra(valor),onfocus:()=>i.select(),onkeydown:e=>{const d={ArrowUp:1,ArrowDown:-1}[e.key];if(d){e.preventDefault();anda(d)}else if(e.key==='Enter')i.blur()},onchange:()=>{const v=lerNum(i.value);if(!Number.isFinite(v)||v<lo||v>hi){avisar(`${rotulo}: use de ${mostra(lo)} a ${mostra(hi)}.`,true);i.value=mostra(valor);return}ao(v)}});
  const anda=d=>{const p=typeof ps==='function'?ps(valor):ps;ao(Math.max(lo,Math.min(hi,+((Math.round(valor/p)+d)*p).toFixed(3))))};
  return h('span.ps0',{class:cls,onwheel:e=>{if(document.activeElement===i){e.preventDefault();anda(-Math.sign(e.deltaY))}}},i,h('span.st',null,h('button',{'aria-label':'Aumentar '+rotulo,tabIndex:-1,onclick:()=>anda(1)}),h('button',{'aria-label':'Diminuir '+rotulo,tabIndex:-1,onclick:()=>anda(-1)})));
}
const escolha=(l,v,ao,r)=>h('select',{'aria-label':r,onchange:e=>ao(e.target.value)},l.map(([x,n])=>h('option',{value:x,selected:String(x)===String(v)},n)));
const passoHz=v=>v<100?1:v<1000?10:v<10000?50:100;
const SVG=(w,al,html)=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox',`0 0 ${w} ${al}`);s.setAttribute('preserveAspectRatio','none');s.innerHTML=html;return s};
/* resposta das bandas, com as mesmas fórmulas do filtro do motor (48 kHz) */
function resposta(b,f){
  if(!b.db)return 0;const A=10**(b.db/40),w=2*Math.PI*b.hz/48000,al=Math.sin(w)/(2*b.q),c=Math.cos(w),r=2*Math.sqrt(A)*al;
  const k=b.tipo==='sino'?[1+al*A,-2*c,1-al*A,1+al/A,-2*c,1-al/A]:b.tipo==='grave'?[A*(A+1-(A-1)*c+r),2*A*(A-1-(A+1)*c),A*(A+1-(A-1)*c-r),A+1+(A-1)*c+r,-2*(A-1+(A+1)*c),A+1+(A-1)*c-r]:[A*(A+1+(A-1)*c+r),-2*A*(A-1+(A+1)*c),A*(A+1+(A-1)*c-r),A+1-(A-1)*c+r,2*(A-1-(A+1)*c),A+1-(A-1)*c-r];
  const t=2*Math.PI*f/48000,m=(x,y,z)=>Math.hypot(x+y*Math.cos(t)+z*Math.cos(2*t),y*Math.sin(t)+z*Math.sin(2*t));return 20*Math.log10(m(k[0],k[1],k[2])/m(k[3],k[4],k[5]));
}
const xHz=f=>Math.log(f/20)/Math.log(1000)*100,yDb=v=>50-v/12*50;
function grafico(){
  const e=et('eq'),bs=e.params.bandas,m=an.quem==='a'?R.mA:R.mB,caixa=h('div.gq'),g=h('div.gr0');
  const topo=Math.max(-90,...(m?m.espectro.flat():[]));
  const esp=(d,c,o)=>{if(!d)return '';let t='M0 100';d.forEach((v,i)=>{t+=`L${(i+.5)/128*1000} ${Math.max(0,Math.min(100,22+(topo-v)/60*78)).toFixed(1)}`});return `<path d="${t}L1000 100Z" fill="${c}" opacity="${o}"/><path d="${t}" fill="none" stroke="${c}" stroke-width="1.600" vector-effect="non-scaling-stroke"/>`};
  const fundo=[30,40,50,60,70,80,90,100,200,300,400,500,600,700,800,900,1000,2000,3000,4000,5000,6000,7000,8000,9000,10000].map(f=>`M${xHz(f)*10} 0V100`).join('')+[-9,-6,-3,0,3,6,9].map(v=>`M0 ${yDb(v)}H1000`).join('');
  const curva=()=>{let d='';for(let i=0;i<=200;i++){const f=20*1000**(i/200),v=e.ligado&&mestre().ligada?bs.reduce((s,b)=>s+resposta(b,f),0):0;d+=(i?'L':'M')+i*5+' '+yDb(v).toFixed(2)}return d};
  const s=SVG(1000,100,`<defs><linearGradient id="msg">${CORB.map((c,i)=>`<stop offset="${[10,25,45,66,84,97][i]}%" stop-color="${c}"/>`).join('')}</linearGradient></defs><path d="${fundo}" stroke="#17303d" vector-effect="non-scaling-stroke" fill="none"/>${ver.r?esp(m?.espectro[1],'#5b5bff',.35):''}${ver.l?esp(m?.espectro[0],'#00cfd8',.42):''}<path class="cv0" fill="none" stroke="url(#msg)" stroke-width="3.200" vector-effect="non-scaling-stroke" ${ver.eq?'':'visibility="hidden"'}/>`),linha=s.querySelector('.cv0');linha.setAttribute('d',curva());
  g.append(s,...bs.map((b,i)=>{const p=h('button.bl0',{'aria-label':`Banda ${i+1}: ${hzTxt(b.hz)}, ${v1(b.db)} dB`,style:`--c:${CORB[i]};left:${xHz(b.hz)}%;top:${yDb(b.db)}%`});
    p.onpointerdown=v=>{v.preventDefault();p.setPointerCapture(v.pointerId);S.marco();const r=g.getBoundingClientRect();p.onpointermove=m=>{b.hz=Math.round(Math.max(20,Math.min(20000,20*1000**((m.clientX-r.left)/r.width))));b.db=Math.max(-12,Math.min(12,Math.round((.5-(m.clientY-r.top)/r.height)*240)/10));p.style.left=xHz(b.hz)+'%';p.style.top=yDb(b.db)+'%';linha.setAttribute('d',curva())};p.onpointerup=()=>{p.onpointermove=p.onpointerup=null;mestre().preset='';solta()}};
    p.ondblclick=()=>muda(()=>{b.db=0});p.onkeydown=v=>{const d={ArrowUp:[0,.5],ArrowDown:[0,-.5],ArrowLeft:[-1,0],ArrowRight:[1,0]}[v.key];if(d){v.preventDefault();muda(()=>{b.db=Math.max(-12,Math.min(12,b.db+d[1]));b.hz=Math.max(20,Math.min(20000,b.hz+d[0]*passoHz(b.hz)))})}};return p}));
  caixa.append(h('div.ey0',null,['+12','+9','+6','+3','0','−3','−6','−9','−12'].map((t,i)=>h('span',{style:`top:${i*12.5}%`},t))),g,h('div.ex0',null,[[20,'20 Hz'],[50,'50'],[100,'100'],[200,'200'],[500,'500'],[1000,'1 k'],[2000,'2 k'],[5000,'5 k'],[10000,'10 k'],[20000,'20 k']].map(([f,t])=>h('span',{style:`left:${xHz(f)}%`},t))));
  return caixa;
}
function bandas(){
  const bs=et('eq').params.bandas,TIPOS=[['sino','Sino'],['grave','Graves'],['agudo','Agudos']];
  return h('div.tb0',null,h('div.rt0',null,['Banda','Tipo','Frequência','dB e Q'].map(t=>h('span',null,t))),bs.map((b,i)=>h('div.bd0',null,h('b',{style:`--c:${CORB[i]}`},h('i'),String(i+1)),escolha(TIPOS,b.tipo,v=>muda(()=>{b.tipo=v}),'Tipo da banda '+(i+1)),
    passo(b.hz,{lo:20,hi:20000,ps:passoHz,mostra:hzTxt,rotulo:'Frequência',ao:v=>muda(()=>{b.hz=v})}),h('div.gq0',null,passo(b.db,{lo:-18,hi:18,ps:.5,mostra:v=>v1(v),rotulo:'Ganho',cls:'sem',ao:v=>muda(()=>{b.db=v})}),passo(b.q,{lo:.1,hi:10,ps:.1,mostra:v=>v0(v,2),rotulo:'Largura Q',cls:'sem q0',ao:v=>muda(()=>{b.q=v})})))));
}
function cadeiaLista(){
  const l=mestre().etapas,extra=(e,itens)=>h('div.xt0',null,itens.map(([n,k,lo,hi,ps,mo])=>h('label',null,n,passo(e.params[k],{lo,hi,ps,mostra:mo,rotulo:n,ao:v=>muda(()=>{e.params[k]=v})}))));
  const X={dinamico:e=>extra(e,[['Frequência','hz',20,18000,passoHz,hzTxt],['Limiar','limiar',0,100,1,v=>v0(v,0)],['Redução máx.','faixa',1,24,1,v=>v0(v,0)+' dB']]),saturacao:e=>extra(e,[['Quanto','quanto',0,100,2,v=>v0(v,0)+'%']]),excitador:e=>extra(e,[['Quanto','quanto',0,100,2,v=>v0(v,0)+'%'],['A partir de','hz',2000,12000,500,hzTxt]])};
  return h('div.cd0',null,l.map((e,i)=>{const ab=sel===e.tipo,r=h('div.ct0',{class:ab?'on':'',draggable:true},h('div.li0',null,h('span.al0',{title:'Arraste para mudar a ordem'},ico('alcas',22)),marcar('',e.ligado,v=>muda(()=>{e.ligado=v})),h('button',{'aria-expanded':ab,onclick:()=>{sel=ab?'':e.tipo;S.pintar()}},h('span',null,NOMES[e.tipo]),ico('baixo',20,2.6))),ab&&X[e.tipo]?.(e));
    r.querySelector('.of-check')?.setAttribute('aria-label',NOMES[e.tipo]);
    r.ondragstart=v=>v.dataTransfer.setData('text/plain',i);r.ondragover=v=>v.preventDefault();r.ondrop=v=>{v.preventDefault();const de=+v.dataTransfer.getData('text/plain');if(l[de]&&de!==i)muda(()=>{l.splice(i,0,...l.splice(de,1))})};return r}));
}
/* nuvem de pontos do próprio áudio: cada ponto é um instante, esquerda contra direita */
function nuvem(meia){
  const p=(R.mB||R.mA)?.fase||[];let d='';for(const [l,r] of p){const x=(r-l)*.7071,y=(l+r)*.7071;if(meia){const a=Math.abs(y),b=y<0?-x:x;d+=`M${(100+b*92).toFixed(1)} ${(98-a*92).toFixed(1)}h.01`}else d+=`M${(50+x*46).toFixed(1)} ${(50-y*46).toFixed(1)}h.01`}
  const s=meia?SVG(200,102,`<path d="M4 98A96 96 0 0 1 196 98ZM100 98V2M100 98 32 30M100 98 168 30" fill="none" stroke="#8fa9b5" stroke-width=".9"/><path d="${d}" stroke="#14e8b8" stroke-width="1.500" stroke-linecap="round" opacity=".75"/>`):SVG(100,100,`<circle cx="50" cy="50" r="48" fill="none" stroke="#8fa9b5" stroke-width=".8"/><path d="M2 50H98M50 2V98" stroke="#5a7683" stroke-width=".7"/><path d="${d}" stroke="#14e8b8" stroke-width="1.200" stroke-linecap="round" opacity=".75"/>`);s.setAttribute('preserveAspectRatio','xMidYMid meet');return s;
}
const nivel=v=>Math.max(0,Math.min(1,v==null?0:v>=-12?1-(-v/12)*.36:v>=-24?.64-(-12-v)/12*.19:.45*(1-(-24-v)/36)));
function medicao(){
  const m=R.mB||R.mA,T=[0,-6,-12,-18,-24,-36,-48,-60],n=(t,v,u)=>h('div',null,h('span',null,t),h('b',null,v==null?'…':v0(v)),h('span',null,u));
  return h('section.of-painel.md0',null,h('h2',null,ico('barras',26),'Volume e fase',R.mB?'':h('small',null,'da mixagem')),h('div.tr0',null,n('Integrado',m?.lufs,'LUFS'),n('Curto prazo',m?.curto,'LUFS'),n('Pico real',m?.pico,'dBTP')),
    h('div.md1',null,h('div.vu0',null,h('div.vl0',null,h('span'),h('span',null,'L'),h('span',null,'R')),h('div.vb0',null,h('div.vt0',null,T.map(t=>h('span',{style:`top:${(1-nivel(t))*100}%`},t?'−'+-t:'0'))),[0,1].map(i=>h('i',{style:`--n:${nivel(m?.niveis[i])}`})))),
      h('div.dr0',null,h('div.fs0',null,h('span',null,'Fase estéreo'),nuvem(false),h('em.l',null,'L'),h('em.r',null,'R')),h('div.cr0',null,h('div',null,'Correlação',h('b',null,m?v1(m.correlacao,2):'…')),h('div.cb0',null,h('i',{style:`left:${((m?.correlacao??0)+1)*50}%`})),h('div.ce0',null,['−1','0','+1'].map(x=>h('span',null,x)))))));
}
/* quanto o som é abaixado, estimado pelo volume medido e pela curva escolhida */
const reducao=(v,max,ps)=>h('div.rd0',null,h('span',null,'Redução estimada'),h('div.rb0',{style:`--n:${Math.min(1,v/max)}`},h('i')),h('div.re0',null,ps.map(x=>h('span',null,x))));
function painelComp(){
  const e=et('compressor'),p=e.params,muda2=(k,v)=>muda(()=>{p[k]=v}),dBs=v=>v0(v)+' dB',saida=x=>{const k=p.joelho>1.5?6:0,d=x-p.limiar;return (d<=-k?x:d>=k?p.limiar+d/p.razao:x-(1-1/p.razao)*(d+k)**2/(4*k))+p.ganho};
  let d='';for(let x=-36;x<=0;x++)d+=(x>-36?'L':'M')+(x+36)/36*100+' '+Math.max(0,Math.min(100,-saida(x)/36*100)).toFixed(1);const topo=(R.mA?.curto??-20)+4,red=e.ligado?Math.max(0,topo-saida(topo)+p.ganho):0;
  return h('section.of-painel.cm0',{class:e.ligado?'':'des'},h('h2',null,marcar('Compressor',e.ligado,v=>muda(()=>{e.ligado=v}))),h('div.co0',null,h('div.cl0',null,h('label',null,'Modo',escolha([['rms','Médio'],['pico','Pico']],p.modo,v=>muda2('modo',v),'Modo do compressor')),h('label',null,'Ataque',passo(p.ataque,{lo:.1,hi:500,ps:v=>v<10?1:5,mostra:v=>v0(v,v<1?1:0)+' ms',rotulo:'Ataque',ao:v=>muda2('ataque',v)})),h('label',null,'Soltura',passo(p.soltura,{lo:10,hi:2000,ps:10,mostra:v=>v0(v,0)+' ms',rotulo:'Soltura',ao:v=>muda2('soltura',v)})),h('label',null,'Joelho',escolha([[2.8,'Suave'],[1,'Duro']],p.joelho>1.5?2.8:1,v=>muda2('joelho',+v),'Joelho')),h('label',null,'Relação',passo(p.razao,{lo:1,hi:20,ps:.5,mostra:v=>v0(v)+' : 1',rotulo:'Relação',ao:v=>muda2('razao',v)}))),
    h('div.cg0',null,h('div.cy0',null,['0','−12','−24','−36'].map(x=>h('span',null,x))),h('div.cq0',null,SVG(100,100,`<path d="M0 33.300H100M0 66.700H100M33.300 0V100M66.700 0V100" stroke="#1d3946" vector-effect="non-scaling-stroke"/><path d="${d}L100 100H0Z" fill="#00d5c4" opacity=".22"/><path d="${d}" fill="none" stroke="#00f5dc" stroke-width="2.600" vector-effect="non-scaling-stroke"/>`),h('i',{style:`left:${(p.limiar+36)/36*100}%;top:${Math.max(0,-saida(p.limiar)/36*100)}%`,hidden:p.limiar<-36})),h('div.cx0',null,['−36','−18','0'].map(x=>h('span',null,x)))),
    h('div.cl0.cr1',null,h('label',null,'Limiar',passo(p.limiar,{lo:-60,hi:0,ps:1,mostra:dBs,rotulo:'Limiar',ao:v=>muda2('limiar',v)})),h('label',null,'Ganho',passo(p.ganho,{lo:0,hi:24,ps:.5,mostra:v=>v1(v)+' dB',rotulo:'Ganho de saída',ao:v=>muda2('ganho',v)})),reducao(red,12,[0,3,6,9,12]))));
}
function painelLarg(){
  const e=et('largura'),p=e.params,g=(k,n,lo,hi,pd,mo)=>{const o=h('output',null,mo(p[k]));return h('div.kn0',null,h('span',null,n),S.giro(p[k],{min:lo,max:hi,padrao:pd,tam:58,c:'#00f5dc',rotulo:n,ao:(v,f)=>{p[k]=Math.round(v);o.textContent=mo(p[k]);if(f){mestre().preset='';solta()}}}),o)};
  return h('section.of-painel.lg0',{class:e.ligado?'':'des'},h('h2',null,marcar('Largura estéreo',e.ligado,v=>muda(()=>{e.ligado=v}))),h('div.lo0',null,g('largura','Largura',-100,100,0,v=>v1(v,0)+' %'),g('centro','Centro',-12,12,0,v=>v1(v,0)+' dB'),g('mono','Grave mono',0,300,100,v=>v?v+' Hz':'Livre'),h('div.lq0',null,nuvem(true),h('em.m',null,'M'),h('em.l',null,'L'),h('em.r',null,'R'))));
}
function painelLim(){
  const e=et('limitador'),p=e.params,m2=(k,v)=>muda(()=>{p[k]=v}),x=e.ligado&&R.mA?.pico!=null?Math.max(0,R.mA.pico+(et('compressor').ligado?et('compressor').params.ganho:0)+p.ganho-p.teto):0;
  return h('section.of-painel.lm0',{class:e.ligado?'':'des'},h('h2',null,marcar('Limitador',e.ligado,v=>muda(()=>{e.ligado=v}))),h('div.lo1',null,h('div.cl0',null,h('label',null,'Modo',escolha([['real','Pico real'],['comum','Comum']],p.modo,v=>m2('modo',v),'Modo do limitador')),h('label',null,'Teto',passo(p.teto,{lo:-12,hi:0,ps:.1,mostra:v=>v0(v)+' dBTP',rotulo:'Teto',ao:v=>m2('teto',v)})),h('label',null,'Volume',passo(p.ganho,{lo:0,hi:24,ps:.5,mostra:v=>v1(v)+' dB',rotulo:'Volume',ao:v=>m2('ganho',v)})),h('label',null,'Antecipa',passo(p.antecipa,{lo:.1,hi:80,ps:v=>v<2?.1:1,mostra:v=>v0(v)+' ms',rotulo:'Antecipação',ao:v=>m2('antecipa',v)})),h('label',null,'Soltura',passo(p.soltura,{lo:1,hi:8000,ps:10,mostra:v=>v0(v,0)+' ms',rotulo:'Soltura do limitador',ao:v=>m2('soltura',v)}))),reducao(x,12,[0,3,6,9,12])));
}
function comparar(){
  const T=S.som.fim(),lad=(k,nome,url,cor)=>{const on=k===lado,ag=h('i.ag0',{'data-agora':''});ag.andar=t=>{ag.style.left=t/T*100+'%'};const pp=h('button.pp0',{'aria-label':'Ouvir '+nome,onclick:()=>{if(AB.tocando&&lado===k){AB.parar();return}lado=k;AB.vol();if(!AB.tocando)AB.tocar();S.pintar()}},ico(AB.tocando&&on?'pausar':'tocar',28));
    return h('div.la0',{class:k+(on?' on':'')},h('div.lt0',null,h('b',null,k.toUpperCase()+' • '+nome),k==='b'&&h('button.sx0',{role:'checkbox','aria-checked':mestre().exportar,class:mestre().exportar?'on':'',title:'Usar a masterizada ao exportar',onclick:()=>S.mudar(()=>{mestre().exportar=!mestre().exportar})},h('span',null,mestre().exportar&&ico('certo',20,3)),mestre().exportar?'Para exportar':'Não exportar')),h('div.lw0',null,pp,h('span',null,'00:00'),h('div.on0',{onclick:e=>{const r=e.currentTarget.getBoundingClientRect();AB.ir((e.clientX-r.left)/r.width*T)}},url?onda(url,{n:170,cor,grosso:.6}):h('em.ms-est',null,R.erro||R.estado||'Preparando…'),ag),h('span',null,tempo(T,true))))};
  return h('div.of-painel.ab0',null,lad('a','Original',R.A,'#5f9dbb'),lad('b','Masterizada',R.B,'#c77dff'),h('button.of-b2',{onclick:()=>{lado=lado==='a'?'b':'a';AB.vol();S.pintar()}},ico('troca',24),'Alternar A/B'),marcar('Igualar volume',igualar,v=>{igualar=v;AB.vol()}),h('button.of-b1.lx0',{disabled:!R.B,onclick:()=>{S.mudar(()=>{mestre().exportar=true},false);S.ir('exportar')}},'Exportar masterizada',ico('setaD',28,2.6)));
}
function salvarPreset(){const t=h('input',{type:'text',maxLength:60,placeholder:'Nome do ajuste'}),d=dialogo('Salvar este ajuste',h('label.of-linha',null,'Nome',t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{const n=t.value.trim();if(!n)return;const m=meus();m[n]=copia(mestre().etapas);gravarMeus(m);d.close();S.mudar(()=>{mestre().preset=n});avisar('Ajuste salvo.')}},'Salvar')))}
function gerenciar(){const m=meus(),ns=Object.keys(m),d=dialogo('Meus ajustes de masterização',ns.length?h('div.mu-abrir',null,ns.map(n=>h('button',{onclick:async()=>{d.close();if(await perguntar('Apagar "'+n+'"?','Só o ajuste salvo é apagado. Suas músicas ficam como estão.','Apagar',true)){const x=meus();delete x[n];gravarMeus(x);S.pintar()}}},ico('lixo',28),h('b.of-corta',null,n)))):h('p',null,'Você ainda não salvou nenhum ajuste.'),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Fechar')))}
function usarPreset(n){const e=PRESETS[n]?.()||copia(meus()[n]||[]);if(!e.length)return;S.mudar(()=>{mestre().etapas=e;mestre().preset=n});pedirPreparo()}
function tela(){
  if(S.tp!==AB){const t=S.som.agora();S.trocarTransporte(AB);AB.ir(t)}
  const m=mestre();if(!rodando&&(!R.A||R.dono!==E()||R.chave!==JSON.stringify([R.A,cadeia()])||R.mesa!==JSON.stringify(S.paraMotor()))&&!R.erro){if(R.dono!==E()){R.A=R.B=R.mA=R.mB=null;R.chave=''}R.dono=E();R.mesa=JSON.stringify(S.paraMotor());setTimeout(preparar,30)}
  const an2=(k,l,r)=>escolha(l,an[k],v=>{an[k]=k==='n'?+v:v;k==='quem'?S.pintar():tentar(remedir)()},r),leg=(k,n,c)=>h('div.lg1',{style:`--c:${c}`},marcar(n,ver[k],v=>{ver[k]=v;S.pintar()}));
  S.raiz.replaceChildren(h('div.mu.es.dn.ma',null,S.cabDenso(),
    h('div.of-painel.fb0',null,h('h2',null,ico('ondas',30),'Masterização'),h('span.of-risco'),h('label',null,'Ajuste',h('select.pr0',{'aria-label':'Ajuste pronto',onchange:e=>usarPreset(e.target.value)},!m.preset&&h('option',{selected:true},'Personalizado'),[...Object.keys(PRESETS),...Object.keys(meus())].map(n=>h('option',{selected:n===m.preset},n)))),h('button.of-b2',{onclick:salvarPreset},ico('disquete',24),'Salvar ajuste'),h('button.of-b2',{onclick:gerenciar},ico('lista',24),'Meus ajustes'),h('span.vao'),h('span.ms-est',{role:'status'},R.erro||R.estado),h('button.qf',{'aria-label':'Desfazer',disabled:!S.passado,onclick:()=>{S.desfazer();pedirPreparo()}},ico('desfaz',28)),h('button.qf',{'aria-label':'Refazer',disabled:!S.futuro,onclick:()=>{S.refazer();pedirPreparo()}},ico('refaz',28)),h('button.qf',{'aria-label':'Ferramentas técnicas de qualidade',title:'Ferramentas técnicas de qualidade',onclick:()=>{AB.parar();window.OFTelas.tecnica('qualidade')}},ico('ajustes',28))),
    comparar(),
    h('div.g22',null,h('section.of-painel.ca0',null,h('h2',null,ico('automacao',26),h('span.of-corta',null,'Cadeia'),h('button',{'aria-label':'Voltar à ordem padrão',title:'Voltar à ordem padrão',onclick:()=>muda(()=>{const o=Object.keys(NOMES);m.etapas.sort((a,b)=>o.indexOf(a.tipo)-o.indexOf(b.tipo))})},ico('atualizar',24))),cadeiaLista(),h('div.pe0',null,h('button.of-b2',{class:m.ligada?'on':'','aria-pressed':m.ligada,title:'Ligar ou desligar todo o acabamento','aria-label':'Ligar ou desligar todo o acabamento',onclick:()=>{S.mudar(()=>{m.ligada=!m.ligada});pedirPreparo()}},ico('ligar',28)),h('button.of-b2.ov0',{onclick:()=>{if(AB.tocando&&lado==='b'){AB.parar();return}lado='b';AB.vol();AB.tocar();S.pintar()}},ico('tocar',24),'Ouvir prévia'))),
      h('section.of-painel.ge0',null,h('h2',null,ico('ajustes',26),h('span.of-corta',null,'Equalizador'),h('label',null,'Som',an2('quem',[['b','Depois'],['a','Antes']],'Som analisado')),h('label',null,'Resolução',an2('n',[[2048,'Baixa'],[4096,'Média'],[8192,'Alta'],[16384,'Máxima']],'Resolução do espectro')),h('label',null,'Janela',an2('janela',[['hann','Hann'],['hamming','Hamming'],['blackman','Blackman']],'Janela do espectro')),h('label',null,'Leitura',an2('leitura',[['media','Média'],['pico','Pico']],'Leitura do espectro'))),h('div.gl0',null,grafico(),h('div.lgs',null,leg('eq','EQ','#00f5dc'),leg('l','Lado L','#00cfd8'),leg('r','Lado R','#7a7aff'))),bandas()),medicao()),
    h('div.g22b',null,painelComp(),painelLarg(),painelLim())));
}
S.TELAS.master=tela;
window.OFMaster={mestre,cadeia,AB,passo,escolha,nivel,get R(){return R}};
})();
