/* Estúdio, tela 25: sintetizador de tabela de ondas. O mesmo circuito toca ao vivo e grava a pista, então o que se ouve é o que entra na música. */
(()=>{'use strict';
const {h,ico,menu,avisar,tentar,dialogo,perguntar,barra,escolherArquivos,pedir,outro}=window.OF,S=window.OFEstudio,{passo,escolha}=window.OFMaster,som=S.som;
const n1=(v,c=2)=>(v<0?'−':'')+Math.abs(v).toFixed(c).replace('.',','),sg=(v,c=2)=>(v<0?'−':'+')+Math.abs(v).toFixed(c).replace('.',',');
const hz=v=>v>=1000?n1(v/1000,1)+' kHz':n1(v,v<10?2:0)+' Hz',ms=v=>Math.round(v)+' ms';
/* ---------- tabelas: 5 quadros de 24 harmônicos; a posição passa de um quadro ao outro */
const F=5,H=24,forma=v=>[[0.55,40],[1.1,70],[2.4,110]][v]||[1,80];
const TABELAS={
  'Névoa':(f,k)=>Math.pow(k,-1.3-f*.12)*(1+.8*Math.sin(k*(1.1+f*.55)+f)),
  'Serra':(f,k)=>Math.pow(k,-2.6+f*.42),
  'Quadrada':(f,k)=>k%2?1/k*(k<=1+f*6?1:.25):f*.04/k,
  'Voz':(f,k)=>[3,5,8,4,2.4].map((c,i)=>Math.exp(-(((k-c*(1+i*.6))/1.7)**2))*(i===f?1:.12)).reduce((a,b)=>a+b)+(k===1?.5:0),
  'Vidro':(f,k)=>[1,3,7,11,15,19].includes(k)?1/Math.pow(k,.9-f*.12):.01,
  'Órgão':(f,k)=>[1,2,3,4,6,8,12,16].slice(0,2+f*2).includes(k)?1/Math.sqrt(k):0};
const parciais=(t,f)=>{const a=Array.from({length:H},(_,i)=>TABELAS[t](f,i+1)),m=Math.sqrt(a.reduce((s,v)=>s+v*v,0))||1;return a.map(v=>v/m)};
const osc=(x={})=>({on:true,mist:.75,afin:0,pos:.42,filtro:6800,detune:0,resso:.32,...x});
const env=(a,d,s,r)=>({a,d,s,r}),lfo=(forma,f,p)=>({forma,f,p}),rota=(de,para,v)=>({de,para,v});
const P0=(x={})=>({tabela:'Névoa',A:osc(),B:osc({mist:.25,afin:-.05,pos:.68,detune:12,resso:.41}),amp:env(12,180,.78,420),fil:env(8,260,.52,690),l1:lfo('sine',.36,.62),l2:lfo('square',2.5,.48),rotas:[rota('l1','pos',.62),rota('l2','corte',.12),rota('amp','vol',1),rota('fil','corte',.35),rota('vel','mix',.34)],...x});
const PRONTOS={
  'Névoa':()=>P0(),
  'Baixo firme':()=>P0({tabela:'Serra',A:osc({pos:.6,filtro:900,resso:.25,mist:.85}),B:osc({mist:.4,afin:-12,pos:.3,resso:.2}),amp:env(4,160,.7,90),fil:env(2,220,.2,120),rotas:[rota('amp','vol',1),rota('fil','corte',.5)]}),
  'Pad macio':()=>P0({tabela:'Voz',A:osc({pos:.3,filtro:3200,resso:.1}),B:osc({mist:.6,detune:14,pos:.7,resso:.1}),amp:env(600,500,.85,1400),fil:env(900,800,.6,1200),l1:lfo('sine',.18,.5),rotas:[rota('l1','pos',.4),rota('amp','vol',1),rota('fil','corte',.25)]}),
  'Solo brilhante':()=>P0({tabela:'Quadrada',A:osc({pos:.7,filtro:9000,resso:.3}),B:osc({mist:.5,detune:9,pos:.5,resso:.3}),amp:env(6,120,.8,180),l1:lfo('sine',5.2,.4),rotas:[rota('l1','afin',.12),rota('amp','vol',1),rota('roda','corte',.5)]}),
  'Sino de vidro':()=>P0({tabela:'Vidro',A:osc({pos:.4,filtro:12000,resso:.1}),B:osc({mist:.4,afin:12,pos:.8,resso:.1}),amp:env(2,900,.05,1200),rotas:[rota('amp','vol',1),rota('vel','corte',.3)]}),
  'Órgão':()=>P0({tabela:'Órgão',A:osc({pos:.6,filtro:9000,resso:0}),B:osc({mist:.3,afin:12,pos:.2,resso:0}),amp:env(5,30,1,60),l1:lfo('sine',6,.3),rotas:[rota('amp','vol',1),rota('l1','vol',.12)]})};
const FONTES=[['l1','LFO 1'],['l2','LFO 2'],['amp','Env 1'],['fil','Env 2'],['vel','Tecla'],['roda','Roda']],DEST=[['pos','Posição'],['corte','Filtro'],['vol','Volume'],['afin','Afinação'],['mix','Mix A/B']],ICF={l1:'suave',l2:'barras',amp:'automacao',fil:'automacao',vel:'mesa',roda:'ajustes'};
const meus=()=>{try{return JSON.parse(localStorage.getItem('of_timbres')||'{}')}catch(_){return {}}};
const E=()=>S.E;function P(){return (E().sint??={nome:'Névoa',p:P0(),oitava:0,canal:0}).p}
/* desfazer próprio, só dos botões do sintetizador */
let volta=[],vai=[],antes='';const marco=()=>{antes=JSON.stringify(E().sint)},feito=()=>{if(antes&&antes!==JSON.stringify(E().sint)){volta.push(antes);if(volta.length>50)volta.shift();vai=[]}antes='';S.guardar();motor?.acertar();S.pintar()},muda=fn=>{marco();fn();feito()};
const troca=(a,b)=>{if(!a.length)return;b.push(JSON.stringify(E().sint));E().sint=JSON.parse(a.pop());S.guardar();motor?.acertar();S.pintar()};

/* ---------- circuito */
function circuito(ctx,pegar,saida){
  const ondas=new Map(),pw=(t,f)=>{const k=t+f;if(!ondas.has(k)){const p=parciais(t,f),im=new Float32Array(H+1);p.forEach((v,i)=>im[i+1]=v*.7);ondas.set(k,ctx.createPeriodicWave(new Float32Array(H+1),im,{disableNormalization:true}))}return ondas.get(k)};
  /* cada quadro abre em volta da sua posição na tabela */
  const janela=Array.from({length:F},(_,f)=>{const c=new Float32Array(1025);for(let i=0;i<1025;i++)c[i]=Math.max(0,1-Math.abs((i-512)/512*2-f/(F-1))*(F-1));return c});
  const geral=ctx.createGain(),lim=ctx.createDynamicsCompressor();geral.gain.value=.5;lim.threshold.value=-6;lim.ratio.value=12;lim.attack.value=.002;geral.connect(lim).connect(saida);
  const fixo=v=>{const c=ctx.createConstantSource();c.offset.value=v;c.start();return c};
  const roda=fixo(0),pitch=fixo(0),L={};for(const k of ['l1','l2']){const o=ctx.createOscillator(),g=ctx.createGain();o.connect(g);o.start();L[k]={o,g}}
  const acertar=()=>{const p=pegar();for(const k of ['l1','l2']){L[k].o.type=p[k].forma;L[k].o.frequency.value=p[k].f;L[k].g.gain.value=p[k].p}};acertar();
  const vozes=new Map();
  function tocar(nota,forca,t=ctx.currentTime){
    const p=pegar(),f0=440*2**((nota-69)/12),fontes=[],nos=[];
    const vol=ctx.createGain(),pos={},mixA=ctx.createGain(),mixB=ctx.createGain(),afin=ctx.createGain(),corte=ctx.createGain();afin.gain.value=corte.gain.value=1;
    const temEnv=p.rotas.some(r=>r.de==='amp'&&r.para==='vol');vol.gain.value=temEnv?0:1;const porta=ctx.createGain();porta.gain.setValueAtTime(0,t);porta.gain.linearRampToValueAtTime(1,t+.002);vol.connect(porta).connect(geral);
    const envs={};for(const k of ['amp','fil']){const e=p[k],c=ctx.createConstantSource();c.offset.setValueAtTime(0,t);c.offset.linearRampToValueAtTime(1,t+Math.max(.001,e.a/1000));c.offset.linearRampToValueAtTime(e.s,t+e.a/1000+Math.max(.001,e.d/1000));c.start(t);envs[k]=c;fontes.push(c)}
    const vel=ctx.createConstantSource();vel.offset.value=forca;vel.start(t);fontes.push(vel);
    for(const [k,o,mix] of [['A',p.A,mixA],['B',p.B,mixB]]){
      if(!o.on)continue;mix.gain.value=o.mist;const q=ctx.createBiquadFilter();q.type='lowpass';q.frequency.value=p.A.filtro;q.Q.value=o.resso*18;corte.connect(q.detune);q.connect(mix).connect(vol);
      const c=ctx.createConstantSource();c.offset.value=o.pos;c.start(t);fontes.push(c);pos[k]=c;
      for(let f=0;f<F;f++){const w=ctx.createOscillator(),g=ctx.createGain(),j=ctx.createWaveShaper(),meio=ctx.createGain();w.setPeriodicWave(pw(p.tabela,f));w.frequency.value=f0;w.detune.value=o.afin*100+(k==='B'?o.detune:0);afin.connect(w.detune);pitch.connect(w.detune);j.curve=janela[f];meio.gain.value=.5;c.connect(meio).connect(j).connect(g.gain);g.gain.value=0;w.connect(g).connect(q);w.start(t);fontes.push(w)}
    }
    for(const r of p.rotas){const s={l1:L.l1.g,l2:L.l2.g,amp:envs.amp,fil:envs.fil,vel,roda}[r.de],g=ctx.createGain(),liga=(x,v)=>{const y=ctx.createGain();y.gain.value=v;s.connect(y).connect(x);nos.push([s,y])};
      if(r.para==='pos'){for(const c of Object.values(pos))liga(c.offset,r.v)}else if(r.para==='corte')liga(corte,r.v*4800);else if(r.para==='afin')liga(afin,r.v*1200);else if(r.para==='vol')liga(vol.gain,r.v);else{liga(mixB.gain,r.v*.6);liga(mixA.gain,-r.v*.6)}}
    /* afin e corte só somam: uma fonte zerada mantém os dois ligados */
    const zero=ctx.createConstantSource();zero.offset.value=0;zero.connect(afin);zero.connect(corte);zero.start(t);fontes.push(zero);
    return {soltar(t2=ctx.currentTime){t2=Math.max(t2,t+.004);let dura=.03;for(const k of ['amp','fil']){const e=p[k],o=envs[k].offset,r=Math.max(.005,e.r/1000);const dt=(t2-t)*1000,v=dt<e.a?dt/e.a:dt<e.a+e.d?1+(e.s-1)*(dt-e.a)/e.d:e.s;o.cancelScheduledValues(t2);o.setValueAtTime(v,t2);o.linearRampToValueAtTime(0,t2+r);if(k==='amp'&&temEnv)dura=r}
      porta.gain.cancelScheduledValues(t2);porta.gain.setValueAtTime(1,t2+dura-.02>t2?t2+dura-.02:t2);porta.gain.linearRampToValueAtTime(0,t2+dura+.01);for(const x of fontes)x.stop(t2+dura+.05);const u=fontes[0];u.onended=()=>{porta.disconnect();for(const [s,y] of nos){try{s.disconnect(y)}catch(_){}}for(const x of fontes)x.disconnect()};return dura}};
  }
  return {acertar,tocar:(n,v,t)=>tocar(n,v,t),liga(n,v){this.desliga(n);if(vozes.size>=10){const [k]=vozes.keys();this.desliga(k)}vozes.set(n,tocar(n,v))},desliga(n){vozes.get(n)?.soltar();vozes.delete(n)},parar(){for(const n of [...vozes.keys()])this.desliga(n)},roda:v=>{roda.offset.value=v},pitch:v=>{pitch.offset.value=v*200},vozes};
}
let ctx=null,motor=null;function ligar(){if(!motor){ctx=new (window.AudioContext||window.webkitAudioContext)({latencyHint:'interactive'});motor=circuito(ctx,P,ctx.destination)}ctx.resume();return motor}

/* ---------- o que foi tocado */
let notas=[],abertas=new Map(),t0=0,gravando=false,inicioMs=0;
const agora=()=>performance.now()/1000;
function tecla(n,forca=.8){if(n<0||n>127||abertas.has(n))return;ligar().liga(n,forca);const t=agora();
  /* sem gravar, guarda a última frase: um silêncio de 4 s começa outra */
  if(!gravando&&!abertas.size&&notas.length&&t-t0-Math.max(...notas.map(x=>x.t+x.d))>4)notas=[];if(!notas.length&&!abertas.size&&!gravando){t0=t;inicioMs=Math.round(som.agora()*1000)}
  abertas.set(n,{n,v:forca,t:t-t0});pintaTecla(n,true)}
function solta(n){const x=abertas.get(n);if(!x)return;abertas.delete(n);motor?.desliga(n);x.d=Math.max(.03,agora()-t0-x.t);notas.push(x);pintaTecla(n,false);const e=S.raiz?.querySelector('.sy-n');if(e)e.textContent=resumo()}
const resumo=()=>gravando?'Gravando o que você toca…':notas.length?notas.length+(notas.length===1?' nota tocada':' notas tocadas')+', prontas para virar pista':'Toque no teclado da tela, no do computador ou em um teclado MIDI';
const pintaTecla=(n,on)=>S.raiz?.querySelector(`[data-n="${n}"]`)?.classList.toggle('on',on);
function gravarNotas(){if(gravando){gravando=false;som.parar();for(const n of [...abertas.keys()])solta(n);S.pintar();return}notas=[];gravando=true;t0=agora();inicioMs=Math.round(som.agora()*1000);ligar();som.tocar();S.pintar()}
function wav(b){const n=b.length,x=new DataView(new ArrayBuffer(44+n*4)),t=(o,s)=>{for(let i=0;i<s.length;i++)x.setUint8(o+i,s.charCodeAt(i))};t(0,'RIFF');x.setUint32(4,36+n*4,true);t(8,'WAVEfmt ');x.setUint32(16,16,true);x.setUint16(20,1,true);x.setUint16(22,2,true);x.setUint32(24,b.sampleRate,true);x.setUint32(28,b.sampleRate*4,true);x.setUint16(32,4,true);x.setUint16(34,16,true);t(36,'data');x.setUint32(40,n*4,true);const a=[b.getChannelData(0),b.getChannelData(1)];for(let i=0;i<n;i++)for(let c=0;c<2;c++)x.setInt16(44+i*4+c*2,Math.max(-1,Math.min(1,a[c][i]))*32767,true);return new Blob([x.buffer],{type:'audio/wav'})}
async function renderizar(ns){
  const p=JSON.parse(JSON.stringify(P())),fim=Math.max(...ns.map(x=>x.t+x.d))+p.amp.r/1000+.2;if(fim>300)throw Error('O sintetizador grava até 5 minutos por vez.');
  const o=new OfflineAudioContext(2,Math.ceil(fim*48000),48000),c=circuito(o,()=>p,o.destination);for(const x of ns)c.tocar(x.n,x.v,x.t).soltar(x.t+x.d);return o.startRendering();
}
async function paraPista(){
  if(gravando)gravarNotas();if(!notas.length){avisar('Toque algumas notas primeiro. O que você tocar vira uma pista.');return}if(E().pistas.length>=16)throw Error('O estúdio aceita até 16 pistas.');
  avisar('Criando a pista…');const ini=Math.min(...notas.map(x=>x.t)),ns=notas.map(x=>({...x,t:x.t-ini})),b=await renderizar(ns),c=new FormData();c.append('arquivo',wav(b),'sintetizador.wav');const r=await pedir('estudio/importar',c),f=await outro('/api/arranjo/fonte',{url:r.url});
  await S.adicionar(f,'Sintetizador '+E().sint.nome,Math.min(290000,Math.round(inicioMs+ini*1000)));notas=[];avisar('Pista criada.');S.ir('multi');
}
async function abrirMidi(){escolherArquivos('.mid,.midi',false,tentar(async([a])=>{const c=new FormData();c.append('arquivo',a);const {projeto:p}=await outro('/api/midi_studio/importar',c),k=p.tempo/480/1e6;notas=p.notas.filter(x=>x.canal!==9).map(x=>({n:x.nota,v:x.velocidade/127,t:x.inicio*k,d:Math.max(.03,x.duracao*k)}));if(!notas.length)throw Error('Este arquivo MIDI não tem notas de instrumento.');inicioMs=Math.round(som.agora()*1000);S.pintar();avisar(notas.length+' notas abertas. Clique em Adicionar às pistas.')}))}
async function ouvirNotas(){if(!notas.length)return;const b=await renderizar(notas),s=ligar()&&ctx.createBufferSource();s.buffer=b;s.connect(ctx.destination);s.start()}
/* teclado MIDI ligado no computador */
let midi=null;async function pedirMidi(){if(midi||!navigator.requestMIDIAccess)return;try{midi=await navigator.requestMIDIAccess();const liga=()=>{for(const i of midi.inputs.values())i.onmidimessage=m=>{if(document.body.dataset.of!=='telaEstudio'||S.tela!=='sint')return;const [st,a,b=0]=m.data,c=(st&15)+1,s=E().sint;if(s.canal&&s.canal!==c)return;const op=st>>4;if(op===9&&b)tecla(a+s.oitava*12,b/127);else if(op===8||op===9)solta(a+s.oitava*12);else if(op===14)motor?.pitch((a+b*128-8192)/8192);else if(op===11&&a===1)motor?.roda(b/127)}};liga();midi.onstatechange=liga}catch(_){midi=null}}

/* ---------- desenhos */
function onda3d(){
  const c=h('canvas.w3',{'aria-label':'Desenho da tabela de ondas'}),p=P();
  const pinta=()=>{const r=c.getBoundingClientRect();if(!r.width)return;const d=devicePixelRatio||1,W=c.width=Math.round(r.width*d),A=c.height=Math.round(r.height*d),g=c.getContext('2d'),q=W/724;g.clearRect(0,0,W,A);
    const ps=Array.from({length:F},(_,f)=>parciais(p.tabela,f)),NX=72,NZ=64,val=(u,v)=>{const f=u*(F-1),i=Math.min(F-2,Math.floor(f)),k=f-i;let s=0;for(let h0=0;h0<H;h0++)s+=(ps[i][h0]*(1-k)+ps[i+1][h0]*k)*Math.sin(2*Math.PI*(h0+1)*v);return s};
    const M=Array.from({length:NX+1},(_,x)=>Array.from({length:NZ+1},(_,z)=>val(x/NX,z/NZ))),mx=1;for(const l of M){const m=Math.max(...l.map(Math.abs))||1;for(let z=0;z<=NZ;z++)l[z]/=m}
    const valn=x=>{const l=Array.from({length:NZ+1},(_,z)=>val(x,z/NZ)),m=Math.max(...l.map(Math.abs))||1;return l.map(v=>v/m)};const xy=(u,v,y)=>[W*(.105+u*.6+v*.22),A*(.49+u*.16-v*.22-y*.23)];
    g.lineWidth=q;g.font=`500 ${22*q}px Figtree`;g.strokeStyle='#23414f';g.fillStyle='#e8f1f4';
    const li=(a,b)=>{g.beginPath();g.moveTo(...a);g.lineTo(...b);g.stroke()};for(let i=0;i<=5;i++){li(xy(i/5,0,-1),xy(i/5,1,-1));li(xy(0,i/5,-1),xy(1,i/5,-1));li(xy(0,i/5,-1),xy(0,i/5,1));li(xy(i/5,1,-1),xy(i/5,1,1))}for(const y of [-1,-.5,0,.5,1]){li(xy(0,0,y),xy(0,1,y));li(xy(0,1,y),xy(1,1,y));g.textAlign='right';const [a,b]=xy(0,0,y);g.fillText(n1(y,1),a-8*q,b+7*q)}
    for(let z=NZ;z>=0;z--){const t=z/NZ,cor=`hsl(${174+t*105} 95% ${58+t*6}%)`;g.strokeStyle=cor;g.fillStyle='rgba(2,16,26,.55)';g.lineWidth=1.25*q;g.beginPath();for(let x=0;x<=NX;x++){const [a,b]=xy(x/NX,t,M[x][z]/mx);x?g.lineTo(a,b):g.moveTo(a,b)}g.stroke();if(z)for(let x=0;x<=NX;x+=1){g.globalAlpha=.55;g.beginPath();g.moveTo(...xy(x/NX,t,M[x][z]/mx));g.lineTo(...xy(x/NX,(z-1)/NZ,M[x][z-1]/mx));g.stroke();g.globalAlpha=1}}
    /* onde cada oscilador está lendo a tabela */
    for(const [o,cor] of [[p.A,'#fff'],[p.B,'#ffd84d']]){if(!o.on)continue;const x=Math.max(0,Math.min(1,o.pos));g.strokeStyle=cor;g.lineWidth=2.6*q;g.beginPath();for(let z=0;z<=NZ;z++){const [a,b]=xy(x,z/NZ,valn(x)[z]);z?g.lineTo(a,b):g.moveTo(a,b)}g.stroke()}
    g.fillStyle='#e8f1f4';g.textAlign='center';for(let i=0;i<=5;i++){const [a,b]=xy(i/5,0,-1);g.fillText(n1(i/5,1),a,b+25*q)}g.textAlign='left';for(const v of [0,64,128,192,256]){const [a,b]=xy(1,v/256,-1);if(v)g.fillText(v,a+10*q,b+9*q)}
    g.textAlign='center';g.fillText('Posição na tabela',W*.27,A*.975);g.fillText('Onda',W*.88,A*.975)};
  requestAnimationFrame(pinta);const o=new ResizeObserver(pinta);o.observe(c);return c;
}
const svg=html=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 200 100');s.setAttribute('preserveAspectRatio','none');s.innerHTML='<path d="M0 25H200M0 50H200M0 75H200M40 0V100M80 0V100M120 0V100M160 0V100" stroke="#183440" vector-effect="non-scaling-stroke"/>'+html;return s};
const linha=(d,cheio)=>`${cheio?`<path d="${d}V100H0Z" fill="#00c9bb" opacity=".25"/>`:''}<path d="${d}" fill="none" stroke="#00f5dc" stroke-width="2.600" vector-effect="non-scaling-stroke"/>`;
function desEnv(e){const l=v=>Math.sqrt(v/2000)*52,x1=4+l(e.a),x2=x1+l(e.d),x3=Math.max(x2+22,128),x4=Math.min(196,x3+l(e.r)+6),y=95-e.s*85,pt=[[4,95],[x1,10],[x2,y],[x3,y],[x4,95]];const g=h('div.dz0',null,svg(`<path d="M${pt.map(p=>p.join(' ')).join('L')}Z" fill="#00c9bb" opacity=".28"/><path d="M${pt.map(p=>p.join(' ')).join('L')}" fill="none" stroke="#00f5dc" stroke-width="2.600" vector-effect="non-scaling-stroke"/>`),pt.map(p=>h('i',{style:`left:${p[0]/2}%;top:${p[1]}%`})));return g}
function desLfo(l){const f={sine:x=>Math.sin(x*2*Math.PI),square:x=>x%1<.5?1:-1,triangle:x=>1-4*Math.abs((x+.75)%1-.5),sawtooth:x=>2*((x+.5)%1)-1}[l.forma];let d='';for(let i=0;i<=200;i++)d+=(i?'L':'M')+i+' '+(50-f(i/80)*40*(.25+.75*l.p)).toFixed(1);return h('div.dz0',null,svg(linha(d)))}

/* ---------- tela */
const DE={z:0,s:1,x:2,d:3,c:4,v:5,g:6,b:7,h:8,n:9,j:10,m:11,',':12,q:12,2:13,w:14,3:15,e:16,r:17,5:18,t:19,6:20,y:21,7:22,u:23,i:24};
const naTela=()=>document.body.dataset.of==='telaEstudio'&&S.tela==='sint'&&E();
addEventListener('keydown',e=>{if(!naTela()||e.ctrlKey||e.metaKey||e.altKey||e.repeat||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||document.querySelector('dialog[open]'))return;const n=DE[e.key.toLowerCase()];if(n!=null){e.preventDefault();tecla(48+n+E().sint.oitava*12)}});
addEventListener('keyup',e=>{const n=DE[e.key.toLowerCase()];if(n!=null&&E())solta(48+n+(E().sint?.oitava||0)*12)});addEventListener('blur',()=>{for(const n of [...abertas.keys()])solta(n)});
function teclado(){
  const ini=36,fim=95,k=h('div.kb0',{role:'group','aria-label':'Teclado'}),preta=n=>[1,3,6,8,10].includes(n%12),br=[];for(let n=ini;n<=fim;n++)if(!preta(n))br.push(n);const L=100/br.length,o=()=>E().sint.oitava*12;
  br.forEach((n,i)=>k.append(h('i.b1',{'data-n':n+o(),style:`left:${i*L}%;width:${L}%`},n%12===0&&h('small',null,'Dó '+(n/12-1+E().sint.oitava)))));br.forEach((n,i)=>{if(preta(n+1)&&n+1<=fim)k.append(h('i.p1',{'data-n':n+1+o(),style:`left:${(i+1)*L-L*.31}%;width:${L*.62}%`}))});
  let at=null;const acha=e=>{const x=document.elementFromPoint(e.clientX,e.clientY)?.closest?.('[data-n]');return x&&k.contains(x)?+x.dataset.n:null},vai2=e=>{const n=acha(e);if(n===at)return;if(at!=null)solta(at);at=n;if(n!=null){const r=k.getBoundingClientRect();tecla(n,Math.max(.35,Math.min(1,.45+(e.clientY-r.top)/r.height*.6)))}};
  k.onpointerdown=e=>{e.preventDefault();k.setPointerCapture(e.pointerId);vai2(e);k.onpointermove=vai2};k.onpointerup=k.onpointercancel=()=>{k.onpointermove=null;if(at!=null)solta(at);at=null};return k;
}
function rodinha(n,volta0,ao){const b=h('b'),r=h('div.rd2',{role:'slider',tabIndex:0,'aria-label':n,'aria-valuemin':volta0?-1:0,'aria-valuemax':1},b);let v=0;const por=x=>{v=x;b.style.top=(volta0?(1-x)/2:1-x)*88+6+'%';r.setAttribute('aria-valuenow',x.toFixed(2))};por(0);
  r.onpointerdown=e=>{r.setPointerCapture(e.pointerId);const m=e=>{const q=r.getBoundingClientRect(),y=Math.max(0,Math.min(1,(e.clientY-q.top)/q.height)),x=volta0?1-2*y:1-y;por(x);ligar();ao(x)};m(e);r.onpointermove=m;r.onpointerup=()=>{r.onpointermove=null;if(volta0){por(0);ao(0)}}};r.onkeydown=e=>{const d={ArrowUp:.1,ArrowDown:-.1}[e.key];if(d){e.preventDefault();por(Math.max(volta0?-1:0,Math.min(1,v+d)));ligar();ao(v)}};return h('div.rw0',null,h('span',null,n),r)}
let sel=0;
function matriz(){
  const p=P();return h('section.of-painel.mz0',null,h('h2',null,ico('automacao',26),'Matriz de modulação'),h('div.mz1',null,h('div.mz2.cab',null,h('span'),h('span',null,'Fonte'),h('span',null,'Destino'),h('span',null,'Intensidade')),h('div.mz3',null,p.rotas.map((r,i)=>{const o=h('output',null,sg(r.v*100,0)+'%'),b=barra((r.v+1)/2,v=>{if(!b.m){marco();b.m=1;addEventListener('pointerup',()=>{b.m=0;feito()},{once:true})}r.v=Math.abs(v-.5)<.015?0:Math.round((v*2-1)*100)/100;o.textContent=sg(r.v*100,0)+'%'},'Intensidade');
    return h('div.mz2',{class:i===sel?'on':'',onclick:e=>{if(e.target.closest('select,.of-barra')||sel===i)return;sel=i;S.pintar()}},ico(ICF[r.de],24),escolha(FONTES,r.de,v=>muda(()=>{r.de=v;sel=i}),'Fonte'),escolha(DEST,r.para,v=>muda(()=>{r.para=v;sel=i}),'Destino'),b,o)}))),
    h('div.mz4',null,h('button.of-b2',{disabled:p.rotas.length>=12,onclick:()=>muda(()=>{p.rotas.push(rota('l1','corte',.2));sel=p.rotas.length-1})},ico('mais',24,2.4),'Rota'),h('button.of-b2',{disabled:!p.rotas.length,onclick:()=>muda(()=>{p.rotas.splice(Math.min(sel,p.rotas.length-1),1);sel=0})},ico('lixo',24),'Remover'),h('button.of-b2',{disabled:!p.rotas.length,onclick:()=>muda(()=>{p.rotas=[rota('amp','vol',1)];sel=0})},ico('troca',24),'Limpar'),h('span',null,p.rotas.length+(p.rotas.length===1?' rota':' rotas'))));
}
function oscilador(k){
  const o=P()[k],g=(c,n,lo,hi,pd,mo,log)=>{const para=v=>log?Math.log(v/lo)/Math.log(hi/lo):v,de=v=>log?lo*(hi/lo)**v:v,s=h('output',null,mo(o[c]));return h('div.syk',null,h('span',null,n),S.giro(para(o[c]),{min:log?0:lo,max:log?1:hi,padrao:para(pd),tam:46,c:'#00f5dc',rotulo:n+' do oscilador '+k,ao:(v,f)=>{if(!antes)marco();o[c]=c==='detune'?Math.round(de(v)):c==='filtro'?Math.round(de(v)/10)*10:Math.round(de(v)*100)/100;s.textContent=mo(o[c]);if(f)feito()}}),s)};
  return h('section.of-painel.os0',{class:o.on?'':'des'},h('h2',null,h('button.pw0',{role:'switch','aria-checked':o.on,'aria-label':'Ligar oscilador '+k,class:o.on?'on':'',onclick:()=>muda(()=>{o.on=!o.on})},ico('ligar',18,3)),'Oscilador '+k),h('div.os1',null,g('mist','Mistura',0,1,.7,n1),g('afin','Afinação',-24,24,0,v=>sg(v)),g('pos','Posição',0,1,.5,n1),k==='A'?g('filtro','Filtro',60,18000,6800,hz,true):g('detune','Detune',-50,50,0,v=>v+' ct'),g('resso','Resson.',0,1,.2,n1)));
}
const envelope=(k,n)=>{const e=P()[k],l=(c,t,hi,mo,ps)=>h('label',null,t,passo(e[c],{lo:c==='s'?0:0,hi,ps,mostra:mo,rotulo:t,ao:v=>muda(()=>{e[c]=v})})),pm=v=>v<20?1:v<200?10:50;return h('section.of-painel.en0',null,h('h2',null,ico('automacao',26),n),h('div.en1',null,desEnv(e),h('div.cl0',null,l('a','Ataque',5000,ms,pm),l('d','Queda',5000,ms,pm),l('s','Sustenta',1,n1,.05),l('r','Soltura',8000,ms,pm))))};
const oscLento=(k,n)=>{const l=P()[k];return h('section.of-painel.en0',null,h('h2',null,ico('suave',26),n),h('div.en1',null,desLfo(l),h('div.cl0',null,h('label',null,'Forma',escolha([['sine','Seno'],['triangle','Triângulo'],['square','Quadrada'],['sawtooth','Serra']],l.forma,v=>muda(()=>{l.forma=v}),'Forma')),h('label',null,'Ritmo',passo(l.f,{lo:.02,hi:20,ps:v=>v<1?.05:.25,mostra:hz,rotulo:'Ritmo',ao:v=>muda(()=>{l.f=v})})),h('label',null,'Força',passo(l.p,{lo:0,hi:1,ps:.05,mostra:n1,rotulo:'Força',ao:v=>muda(()=>{l.p=v})})))))};
function salvar(){const t=h('input',{type:'text',maxLength:60,placeholder:'Nome do timbre'}),d=dialogo('Salvar timbre',h('label.of-linha',null,'Nome',t),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{const n=t.value.trim();if(!n)return;const m=meus();m[n]=P();localStorage.setItem('of_timbres',JSON.stringify(m));d.close();muda(()=>{E().sint.nome=n});avisar('Timbre salvo.')}},'Salvar')))}
function tela(){
  P();const s=E().sint,m=meus();pedirMidi();
  S.raiz.replaceChildren(h('div.mu.es.dn.sy',null,S.cabDenso(),h('div.of-painel.fb0',null,h('h2',null,ico('ondas',28),'Tabela'),escolha(Object.keys(TABELAS).map(t=>[t,t]),s.p.tabela,v=>muda(()=>{s.p.tabela=v}),'Tabela de ondas'),h('label',null,'Timbre',h('select.pr0',{'aria-label':'Timbre pronto',onchange:e=>{const n=e.target.value;muda(()=>{s.p=PRONTOS[n]?.()||JSON.parse(JSON.stringify(m[n]));s.nome=n})}},[...new Set([...Object.keys(PRONTOS),...Object.keys(m),s.nome])].map(n=>h('option',{selected:n===s.nome},n)))),h('button.of-b2',{onclick:salvar},ico('disquete',24),'Salvar timbre'),h('button.of-b2',{class:notas.length?'ci':'',onclick:tentar(paraPista)},ico('mais',24,2.4),'Adicionar às pistas'),h('span.vao'),h('button.qf',{'aria-label':'Desfazer',disabled:!volta.length,onclick:()=>troca(volta,vai)},ico('desfaz',28)),h('button.qf',{'aria-label':'Refazer',disabled:!vai.length,onclick:()=>troca(vai,volta)},ico('refaz',28)),h('button.qf',{'aria-label':'Mais opções',onclick:e=>menu(e.currentTarget,[{nome:'Abrir arquivo MIDI',icone:'pasta',acao:abrirMidi},notas.length&&{nome:'Ouvir as notas',icone:'tocar',acao:tentar(ouvirNotas)},notas.length&&{nome:'Esquecer as notas',icone:'lixo',acao:()=>{notas=[];S.pintar()}},m[s.nome]&&{nome:'Apagar o timbre "'+s.nome+'"',icone:'lixo',perigo:true,acao:()=>{const x=meus();delete x[s.nome];localStorage.setItem('of_timbres',JSON.stringify(x));muda(()=>{s.nome='Névoa';s.p=P0()})}},'-',{nome:'Mesa técnica antiga (MIDI)',icone:'ajustes',acao:()=>{som.parar();window.OFTelas.tecnica('mixer')}}])},ico('engrenagem',28))),
    h('div.g25',null,matriz(),h('section.of-painel.wt0',null,h('h2',null,ico('ondas',26),'Tabela de ondas em 3D'),onda3d()),h('div.oss',null,oscilador('A'),oscilador('B'))),
    h('div.g25b',null,envelope('amp','Env 1 · Volume'),envelope('fil','Env 2 · Filtro'),oscLento('l1','LFO 1'),oscLento('l2','LFO 2')),
    h('section.of-painel.kb1',null,rodinha('Tom',true,v=>motor.pitch(v)),rodinha('Mod',false,v=>motor.roda(v)),h('div.mi0',null,h('label',null,'Canal',escolha([[0,'Todos'],...Array.from({length:16},(_,i)=>[i+1,String(i+1)])],s.canal,v=>muda(()=>{s.canal=+v}),'Canal MIDI')),h('label',null,'Oitava',passo(s.oitava,{lo:-3,hi:3,ps:1,mostra:v=>v>0?'+'+v:n1(v,0),rotulo:'Oitava',ao:v=>muda(()=>{motor?.parar();abertas.clear();s.oitava=v})})),h('button.of-b2',{class:gravando?'gv':'',onclick:gravarNotas},ico(gravando?'pararQ':'gravar',22),gravando?'Parar':'Gravar')),h('div.kb2',null,h('small.sy-n',{role:'status'},resumo()),teclado()))));
}
S.TELAS.sint=tela;S.aoSair(t=>{if(t!=='sint'){motor?.parar();gravando=false;abertas.clear()}});
window.OFSint={circuito,renderizar,tecla,solta,PRONTOS,get notas(){return notas},paraPista};
})();
