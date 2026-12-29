/* DJ: som do remix. A escuta e o arquivo final passam pelo mesmo caminho: o que se ouve é o que se grava.
   As músicas ficam no disco; daqui sai só o pedaço que vai tocar. Tempo sempre em batidas. */
(()=>{'use strict';
const SR=48000,BLOCO=SR,GRAUS={eco:{'1/8':.5,'1/4':1,'3/8':1.5,'1/2':2,'3/4':3,'1/1':4}};
const dB=v=>v<=-60?0:10**(v/20);
/* ---------- leitura por pedaços de um WAV de 16 bits */
const blocos=new Map(),inicios=new Map();
const faixa=async(url,a,b)=>{const r=await fetch(url,{headers:{Range:`bytes=${a}-${b}`}});if(!r.ok)throw Error('Não encontrei uma das músicas do set.');return r.arrayBuffer()};
function inicioDe(url){if(!inicios.has(url)){const p=faixa(url,0,1023).then(b=>{const d=new DataView(b);for(let i=12;i+8<=d.byteLength;){const n=d.getUint32(i+4,true);if(d.getUint32(i)===0x64617461)return {pos:i+8,n:Math.floor(n/4)};i+=8+n+(n&1)}throw Error('Arquivo de som inválido.')});p.catch(()=>inicios.delete(url));inicios.set(url,p)}return inicios.get(url)}
function bloco(url,k){
  const c=url+'|'+k;let x=blocos.get(c);if(x){blocos.delete(c);blocos.set(c,x);return x}
  x={d:null};x.p=inicioDe(url).then(async({pos,n})=>{const a=k*BLOCO,q=Math.min(BLOCO,n-a);x.d=q>0?new Int16Array((await faixa(url,pos+a*4,pos+(a+q)*4-1)).slice(0,q*4)):new Int16Array(0);return x.d}).catch(e=>{blocos.delete(c);throw e});
  blocos.set(c,x);if(blocos.size>260){for(const [j,y] of blocos){if(blocos.size<=220)break;if(y.d)blocos.delete(j)}}return x;
}
/* ---------- o que toca em cada pista, bloco a bloco.
   fonte(clip) devolve {url, bs: segundos por batida no arquivo, zero: segundo da primeira batida} */
const durTotal=c=>c.dur*(c.rep||1);
const fimDe=v=>Math.max(0,...v.clips.map(c=>c.ini+durTotal(c)));
function vozes(v,pista,fonte,spb,q0,n){
  /* lista de leituras: {url, de (quadro no arquivo), passo (+1 ou -1), em (quadro no bloco), q (quantos), envelope} */
  const r=[];for(const c of v.clips){if(c.pista!==pista||c.mudo)continue;const f=fonte(c);if(!f)continue;const L=Math.round(c.dur*spb*SR);if(L<1)continue;
    const vezes=c.rep||1,ini=Math.round(c.ini*spb*SR);if(ini>=q0+n||ini+L*vezes<=q0)continue;
    for(let i=Math.max(0,Math.floor((q0-ini)/L));i<vezes;i++){const a=ini+i*L;if(a>=q0+n)break;const s=Math.max(a,q0),e=Math.min(a+L,q0+n);if(e<=s)continue;
      const inv=!!c.inv!==(!!c.vai&&i%2===1),o=Math.round((f.zero+c.rec*f.bs)*SR);
      r.push({c,url:f.url,de:inv?o+L-1-(s-a):o+(s-a),passo:inv?-1:1,em:s-q0,q:e-s,pos:s-ini,total:L*vezes,noLaco:s-a,L,emenda:inv||c.vai||vezes>1})}}
  return r;
}
const precisa=l=>{const s=new Set();for(const x of l){const a=Math.min(x.de,x.de+x.passo*(x.q-1)),b=a+x.q-1;for(let k=Math.max(0,Math.floor(a/BLOCO));k<=Math.floor(b/BLOCO);k++)if(k>=0)s.add(x.url+'\n'+k)}return [...s].map(t=>{const [u,k]=t.split('\n');return bloco(u,+k)})};
const RAMPA=192;                                   /* 4 ms: tira o estalo de corte seco */
function misturar(l,n){
  const E=new Float32Array(n),D=new Float32Array(n);
  for(const x of l){const c=x.c,g=dB(c.db||0)/32768,fi=Math.max(c.ligado1?0:RAMPA,(c.fi||0)*x.total),fo=Math.max(c.ligado2?0:RAMPA,(c.fo||0)*x.total);let k=-1,d=null;
    for(let i=0;i<x.q;i++){const q=x.de+x.passo*i;if(q<0)continue;const b=q/BLOCO|0;if(b!==k){k=b;d=blocos.get(x.url+'|'+b)?.d}if(!d)continue;const j=(q-b*BLOCO)*2;if(j>=d.length)continue;
      const p=x.pos+i;let w=g;if(p<fi)w*=p/fi;if(x.total-p<fo)w*=(x.total-p)/fo;
      if(x.emenda){const m=x.noLaco+i;if(m<RAMPA&&p>=RAMPA)w*=m/RAMPA;if(x.L-m<RAMPA&&x.total-p>RAMPA)w*=(x.L-m)/RAMPA}
      E[x.em+i]+=d[j]*w;D[x.em+i]+=d[j+1]*w}}
  return [E,D];
}
/* recortes vizinhos que continuam a mesma música não ganham rampa no meio */
function costurar(v){for(const c of v.clips)c.ligado1=c.ligado2=false;for(const p of v.pistas){const l=v.clips.filter(c=>c.pista===p.id&&!c.inv&&!c.vai).sort((a,b)=>a.ini-b.ini);for(let i=1;i<l.length;i++){const a=l[i-1],b=l[i];if((a.rep||1)===1&&a.fonte===b.fonte&&a.parte===b.parte&&a.som===b.som&&Math.abs(a.ini+a.dur-b.ini)<1e-6&&Math.abs(a.rec+a.dur-b.rec)<1e-6&&(a.db||0)===(b.db||0)&&!a.fo&&!b.fi){a.ligado2=true;b.ligado1=true}}}}

/* ---------- curvas: valor de 0 a 1 em cada batida */
const PARAMS=['volume','graves','medios','agudos','filtro','eco'],NEUTRO={volume:1,graves:1,medios:1,agudos:1,filtro:1,eco:0};
function emCurva(pts,b,modo){
  if(!pts?.length)return null;if(b<=pts[0][0])return pts[0][1];const u=pts.at(-1);if(b>=u[0])return u[1];
  let i=1;while(pts[i][0]<b)i++;const [x0,y0]=pts[i-1],[x1,y1]=pts[i];if(x1<=x0)return y1;let t=(b-x0)/(x1-x0);if(modo==='degrau')return y0;if(modo==='reta')return y0+(y1-y0)*t;
  /* curva suave que passa pelos pontos sem passar do valor deles */
  const inc=(a,c)=>a&&c?(c[1]-a[1])/(c[0]-a[0]):0,m=(j)=>{const e=inc(pts[j-1],pts[j]),d=inc(pts[j],pts[j+1]);return !pts[j-1]||!pts[j+1]?(pts[j-1]?e:d)*.6:e*d<=0?0:2*e*d/(e+d)},h=x1-x0,t2=t*t,t3=t2*t;
  return Math.max(0,Math.min(1,(2*t3-3*t2+1)*y0+(t3-2*t2+t)*h*m(i-1)+(-2*t3+3*t2)*y1+(t3-t2)*h*m(i)));
}
/* valor final de um parâmetro: curva da pista vezes a passagem de uma música para a outra */
function valor(v,p,par,b){
  const a=p.auto?.[par];let x=a?.pts?.length?emCurva(a.pts,b,a.modo):par==='eco'?(p.fx?.find(f=>f.tipo==='eco'&&f.on)?.p.envio??0):NEUTRO[par];
  if(par!=='eco')for(const t of v.passagens||[]){if(b<t.ini||b>=t.fim||!p.fonte)continue;const l=p.fonte===t.de?'a':p.fonte===t.para?'b':'';const c=l&&t.curvas[par];if(c?.on)x*=emCurva(c[l],(b-t.ini)/(t.fim-t.ini),'suave')}
  return x;
}
const marcos=(v,p,par)=>{const s=new Set((p.auto?.[par]?.pts||[]).map(x=>x[0]));for(const t of v.passagens||[])if((p.fonte===t.de||p.fonte===t.para)&&t.curvas[par]?.on){s.add(t.ini);s.add(t.fim)}return [...s].sort((a,b)=>a-b)};
const VIRA={volume:x=>x,graves:x=>20*Math.log10(Math.max(.008,x)),medios:x=>20*Math.log10(Math.max(.02,x)),agudos:x=>20*Math.log10(Math.max(.01,x)),filtro:x=>180*(23900/180)**x,eco:x=>x};
function agendar(par,v,p,nome,T,b0,b1,spb){
  /* escreve a curva no relógio do som, da batida b0 (instante T) até b1 */
  const f=VIRA[nome],m=marcos(v,p,nome);par.cancelScheduledValues(T);par.setValueAtTime(f(valor(v,p,nome,b0)),T);if(!m.length)return;
  let antes=valor(v,p,nome,b0),ub=b0;for(let i=0;i<=m.length;i++){const a=Math.max(b0,m[i-1]??b0),z=Math.min(b1,m[i]??b1);if(z<=a)continue;const passo=Math.max(.25,(z-a)/400);
    for(let b=a;b<z;b=Math.min(z,b+passo)){const alvo=Math.min(z,b+passo),x=valor(v,p,nome,alvo-1e-7);const ini=valor(v,p,nome,b+1e-7);if(Math.abs(ini-antes)>1e-4){const t=T+(b-b0)*spb;par.setValueAtTime(f(antes),t);par.linearRampToValueAtTime(f(ini),t+.004)}if(Math.abs(x-ini)>1e-5){if(alvo-ub>passo+1e-6)par.setValueAtTime(f(ini),T+(b-b0)*spb+.004);par.linearRampToValueAtTime(f(x),T+(alvo-b0)*spb)}antes=x;ub=alvo}}
}

/* ---------- caminho do som de cada pista */
const sala=new Map();
function resposta(ctx,tam){const k=ctx.sampleRate+'|'+tam;if(!sala.has(k)){const n=Math.round(ctx.sampleRate*(.4+3.2*tam)),b=new AudioBuffer({length:n,numberOfChannels:2,sampleRate:ctx.sampleRate});let s=12345;for(const c of [0,1]){const d=b.getChannelData(c);let g=0;for(let i=0;i<n;i++){s=(s*1103515245+12345)&0x7fffffff;const u=i/n,w=(s/0x3fffffff-1)*Math.exp(-6.5*u);g+=(w-g)*(1-.75*u);d[i]=g}let e=0;for(const x of d)e+=x*x;e=.55/Math.sqrt(e);for(let i=0;i<n;i++)d[i]*=e}sala.set(k,b)}return sala.get(k)}
function medidor(ctx,no){const s=ctx.createChannelSplitter(2),a=[0,1].map(i=>{const x=ctx.createAnalyser();x.fftSize=1024;s.connect(x,i);return x});no.connect(s);const b=new Float32Array(1024);return ()=>a.map(x=>{x.getFloatTimeDomainData(b);let m=0;for(const v of b){const w=Math.abs(v);if(w>m)m=w}return m>0?20*Math.log10(m):-100})}
const estereo=(ctx,v=1)=>{const g=ctx.createGain();g.channelCount=2;g.channelCountMode='explicit';g.gain.value=v;return g};
function tresBandas(ctx,ent){const b=[['lowshelf',180],['peaking',1000],['highshelf',4200]].map(([t,f])=>{const x=ctx.createBiquadFilter();x.type=t;x.frequency.value=f;if(t==='peaking')x.Q.value=.55;return x});ent.connect(b[0]).connect(b[1]).connect(b[2]);return b}
const curvaSuja=q=>{const n=1024,c=new Float32Array(n),k=1+q*14,m=Math.tanh(k);for(let i=0;i<n;i++)c[i]=Math.tanh((i/(n-1)*2-1)*k)/m*(1-.35*q);return c};
function canal(ctx,saida,spb){
  const ent=estereo(ctx),[g,m,a]=tresBandas(ctx,ent),lp=ctx.createBiquadFilter(),hp=ctx.createBiquadFilter(),meio=estereo(ctx),auto=estereo(ctx),vol=estereo(ctx),pan=ctx.createStereoPanner();
  lp.type='lowpass';lp.frequency.value=23900;lp.Q.value=.9;hp.type='highpass';hp.frequency.value=10;hp.Q.value=.9;a.connect(lp).connect(hp).connect(meio);auto.connect(vol).connect(pan).connect(saida);
  const envio=estereo(ctx,0),som=estereo(ctx);envio.connect(som);let fx=[],ass='?';const c={ent,vol,pan,osc:[]};
  function ligar(l){
    meio.disconnect();envio.disconnect();for(const n of fx)n.disconnect?.();for(const o of c.osc){try{o.stop()}catch(_){}}fx=[];c.osc=[];let u=meio;
    for(const f of l){const q=f.p;
      if(f.tipo==='filtro'){const b=ctx.createBiquadFilter();b.type=q.modo==='grave'?'highpass':'lowpass';u.connect(b);u=b;f.no=b;fx.push(b)}
      else if(f.tipo==='distorcao'){const w=ctx.createWaveShaper();u.connect(w);u=w;f.no=w;fx.push(w)}
      else if(f.tipo==='pulso'){const g=estereo(ctx),o=ctx.createOscillator(),d=ctx.createGain();o.type='square';o.connect(d).connect(g.gain);u.connect(g);u=g;f.no={g,o,d};fx.push(g,o,d);c.osc.push(o)}
      else if(f.tipo==='reverb'){const s=estereo(ctx),w=estereo(ctx),v=ctx.createConvolver(),z=estereo(ctx);v.normalize=false;u.connect(s).connect(z);u.connect(v).connect(w).connect(z);u=z;f.no={s,w,v};fx.push(s,w,v,z)}}
    u.connect(auto);
    /* eco: sai depois dos efeitos e continua soando quando o volume da pista fecha */
    const e=l.find(f=>f.tipo==='eco');c.eco=null;if(e||c.quer){const d=ctx.createDelay(4.2),r=ctx.createGain(),t=ctx.createBiquadFilter();t.type='lowpass';auto.connect(envio).connect(d).connect(t);t.connect(r).connect(d);t.connect(vol);c.eco={d,r,t};fx.push(d,r,t)}
  }
  c.por=(p,fora,spb)=>{const l=(p.fx||[]).filter(f=>f.on).map(f=>({...f}));c.quer=!!p.auto?.eco?.pts?.some(x=>x[1]>0);const n=l.map(f=>f.tipo).join()+c.quer;if(n!==ass){ass=n;ligar(l);c.fx=l;for(const f of l)if(f.tipo==='pulso')f.no.o.start()}
    const t=ctx.currentTime,s=(x,v)=>{if(ctx instanceof OfflineAudioContext||!c.pronto)x.value=v;else x.setTargetAtTime(v,t,.015)};
    s(vol.gain,fora?0:dB(p.db??0));s(pan.pan,p.pan||0);
    c.fx.forEach((f,i)=>{const q=l[i].p;if(f.tipo==='filtro'){s(f.no.frequency,q.hz);f.no.Q.value=q.q??1}else if(f.tipo==='distorcao'){if(f.quanto!==q.quanto){f.no.curve=curvaSuja(q.quanto);f.quanto=q.quanto}}else if(f.tipo==='pulso'){f.no.o.frequency.value=1/(GRAUS.eco[q.tempo]*spb);f.no.d.gain.value=q.quanto/2;f.no.g.gain.value=1-q.quanto/2}
      else if(f.tipo==='reverb'){if(f.tam!==q.tam){f.no.v.buffer=resposta(ctx,q.tam);f.tam=q.tam}s(f.no.s.gain,1-q.mistura*.6);s(f.no.w.gain,q.mistura)}});
    if(c.eco){const q=(p.fx||[]).find(f=>f.tipo==='eco')?.p||{tempo:'1/4',retorno:.35,corte:6000};c.eco.d.delayTime.value=Math.min(4.2,GRAUS.eco[q.tempo]*spb);s(c.eco.r.gain,Math.min(.92,q.retorno));c.eco.t.frequency.value=q.corte}c.pronto=true};
  c.curvas=(v,p,T,b0,b1,spb)=>{for(const [n,par] of [['volume',auto.gain],['graves',g.gain],['medios',m.gain],['agudos',a.gain],['filtro',lp.frequency],['eco',envio.gain]])agendar(par,v,p,n,T,b0,b1,spb)};
  c.nivel=ctx instanceof OfflineAudioContext?null:medidor(ctx,pan);c.soltar=()=>{for(const o of c.osc){try{o.stop()}catch(_){}}pan.disconnect()};return c;
}
/* limitador da escuta; no arquivo final quem segura o pico é o motor do programa, mais preciso */
function limite(ctx,ent,sai){const c=ctx.createDynamicsCompressor(),z=ctx.createGain();c.knee.value=0;c.ratio.value=20;c.attack.value=.001;c.release.value=.06;return m=>{ent.disconnect();c.disconnect();z.disconnect();if(m.limitar){c.threshold.value=m.teto;z.gain.value=Math.pow(10**(-(m.teto-m.teto/20)/20),-.6);ent.connect(c).connect(z).connect(sai)}else ent.connect(sai)}}

function criar(){
  let ctx=null,V=null,fonte=null,mestre=null,geral=null,lim=null,nivelM=null,limAss='',tocando=false,base=0,t0=0,b0=0,laco=null,segs=[],prox=0,relogio=0,ouvir='mix',preso=0,saida=null,vol=1;const nos=new Map(),ativas=new Set(),ouvintes=new Set();
  const spb=()=>60/V.bpm,avisa=()=>{for(const f of ouvintes)f()};
  const fim=()=>V?fimDe(V):0;
  const pos=()=>{if(!tocando)return base;const t=ctx.currentTime;let s=segs[0];for(const x of segs)if(x.T<=t+.001)s=x;return Math.min(s.b1,Math.max(s.b0,s.b0+(t-s.T)/spb()))};
  const surda=p=>p.mudo||(V.pistas.some(x=>x.solo)&&!p.solo)||(ouvir!=='mix'&&p.fonte!==ouvir);
  function montar(){
    if(!ctx){ctx=new AudioContext({sampleRate:SR,latencyHint:'playback'});geral=estereo(ctx);const s=estereo(ctx);mestre=estereo(ctx);geral.connect(mestre);lim=limite(ctx,mestre,s);saida=ctx.createGain();saida.gain.value=vol;s.connect(saida).connect(ctx.destination);nivelM=medidor(ctx,s)}
    for(const [i,n] of nos)if(!V.pistas.some(p=>p.id===i)){n.soltar();nos.delete(i)}
    for(const p of V.pistas){if(!nos.has(p.id))nos.set(p.id,canal(ctx,geral));nos.get(p.id).por(p,surda(p),spb())}
    mestre.gain.setTargetAtTime(dB(V.master.db),ctx.currentTime,.015);const a=V.master.limitar+'|'+V.master.teto;if(a!==limAss){limAss=a;lim(V.master)}
  }
  function segmento(T,b,z){const s={T,b0:b,b1:z,feito:0,n:Math.round((z-b)*spb()*SR)};segs.push(s);for(const p of V.pistas)nos.get(p.id).curvas(V,p,T,b,z,spb());return s}
  function curvasJa(){if(!tocando)return;const t=ctx.currentTime+.01;for(const p of V.pistas)for(const s of segs.filter(x=>x.T+(x.b1-x.b0)*spb()>t)){const T=Math.max(t,s.T);nos.get(p.id).curvas(V,p,T,s.b0+(T-s.T)/spb(),s.b1,spb())}}
  function carga(s,k){const q0=Math.round(s.b0*spb()*SR)+k*BLOCO,n=Math.min(BLOCO,s.n-k*BLOCO);return V.pistas.map(p=>({p,q0,n,l:vozes(V,p.id,fonte,spb(),q0,n)})).filter(x=>x.l.length)}
  function soltarBloco(s,k){const T=s.T+k*BLOCO/SR;for(const {p,n,l} of carga(s,k)){const [E,D]=misturar(l,n),b=new AudioBuffer({length:n,numberOfChannels:2,sampleRate:SR});b.copyToChannel(E,0);b.copyToChannel(D,1);const x=ctx.createBufferSource();x.buffer=b;x.connect(nos.get(p.id).ent);const q=ctx.currentTime;if(T>=q)x.start(T);else if(q-T<n/SR)x.start(q,q-T);else continue;ativas.add(x);x.onended=()=>{ativas.delete(x);x.disconnect()}}}
  function passo(){
    if(!tocando)return;const t=ctx.currentTime,u=segs.at(-1);
    if(laco&&u.T+u.n/SR<t+2.5)segmento(u.T+u.n/SR,laco[0],laco[1]);
    while(segs.length>1&&segs[1].T<=t)segs.shift();
    for(const s of segs)for(;s.feito*BLOCO<s.n;s.feito++){const T=s.T+s.feito*BLOCO/SR;if(T>t+3.2)break;const f=carga(s,s.feito).flatMap(x=>precisa(x.l));if(f.some(x=>!x.d)&&T>t+.12)break;if(T>t+1.3)break;soltarBloco(s,s.feito)}
    /* já pede ao disco o que vem depois */
    const s=segs.at(-1);for(let k=s.feito;k<s.feito+5&&k*BLOCO<s.n;k++)carga(s,k).forEach(x=>precisa(x.l));
    if(!laco&&pos()>=fim()-1e-6){parar();base=0}avisa();
  }
  function calar(){for(const x of ativas){x.onended=null;try{x.stop()}catch(_){}x.disconnect()}ativas.clear();segs=[]}
  async function tocar(){
    if(!V?.clips.length||tocando)return;const vez=++preso;montar();await ctx.resume();if(laco&&(base<laco[0]||base>=laco[1]))base=laco[0];if(!laco&&base>=fim()-.01)base=0;costurar(V);
    const z=laco?laco[1]:fim(),s={b0:base,n:Math.round((z-base)*spb()*SR)};await Promise.all([0,1].filter(k=>k*BLOCO<s.n).flatMap(k=>carga(s,k)).flatMap(x=>precisa(x.l)).map(x=>x.p));if(vez!==preso)return;
    tocando=true;segmento(ctx.currentTime+.06,base,z);clearInterval(relogio);relogio=setInterval(passo,40);passo();
  }
  function parar(){preso++;if(tocando)base=pos();tocando=false;clearInterval(relogio);calar();if(ctx)for(const n of nos.values())n.vol.gain.cancelScheduledValues(ctx.currentTime);avisa()}
  const refazer=()=>{if(!tocando)return;parar();tocar().catch(()=>{})};
  return {usar(v,f){if(v!==V){parar();for(const n of nos.values())n.soltar();nos.clear();base=0;laco=null;ouvir='mix'}V=v;fonte=f;if(tocando)refazer()},
    tocar,parar,alternar:()=>tocando?parar():tocar(),refazer,acertar(){if(ctx&&V){montar();curvasJa()}},
    ir(b){const on=tocando;if(on)parar();base=Math.max(0,Math.min(fim(),b));if(on)tocar();avisa()},pos,fim,get tocando(){return tocando},
    repetir(x){laco=x;if(tocando)refazer()},get laco(){return laco},escutar(x){ouvir=x;if(ctx&&V)montar()},get escuta(){return ouvir},
    volume(v){vol=v*v*1.7;if(saida)saida.gain.setTargetAtTime(vol,ctx.currentTime,.02)},niveis(){if(!tocando)return null;const r={master:nivelM()};for(const [i,n] of nos)r[i]=n.nivel();return r},ouvir:f=>{ouvintes.add(f);return ()=>ouvintes.delete(f)}};
}
/* ---------- arquivo final: o mesmo caminho, sem relógio de verdade */
async function gerar(v,fonte,avanco,cancelado,{cauda=2.5,de=0,ate}={}){
  v=JSON.parse(JSON.stringify(v));costurar(v);const spb=60/v.bpm,z=ate??fimDe(v),dura=(z-de)*spb+cauda,n=Math.ceil(dura*SR);if(!(z>de))throw Error('A montagem está vazia.');
  const ctx=new OfflineAudioContext(2,n,SR),m=estereo(ctx,.25*dB(v.master.db));m.connect(ctx.destination);const nos=new Map(),solo=v.pistas.some(p=>p.solo);
  for(const p of v.pistas){const c=canal(ctx,m);c.por(p,p.mudo||(solo&&!p.solo),spb);c.curvas(v,p,0,de,z+cauda/spb,spb);nos.set(p.id,c)}
  const Q=Math.round((z-de)*spb*SR),q=Math.round(de*spb*SR),lote=async k0=>{for(let k=k0;k<k0+8&&k*BLOCO<Q;k++){const t=Math.min(BLOCO,Q-k*BLOCO);for(const p of v.pistas){const l=vozes(v,p.id,fonte,spb,q+k*BLOCO,t);if(!l.length)continue;await Promise.all(precisa(l).map(x=>x.p));const [E,D]=misturar(l,t),b=new AudioBuffer({length:t,numberOfChannels:2,sampleRate:SR});b.copyToChannel(E,0);b.copyToChannel(D,1);const x=ctx.createBufferSource();x.buffer=b;x.connect(nos.get(p.id).ent);x.start(k*BLOCO/SR)}}};
  await lote(0);let falha=null;for(let k=8;k*BLOCO<n;k+=8)ctx.suspend((k-1)*BLOCO/SR).then(async()=>{try{if(!cancelado?.())await lote(k);avanco?.(Math.min(1,k*BLOCO/n))}catch(e){falha=e}ctx.resume()});
  const r=await ctx.startRendering();if(falha)throw falha;if(cancelado?.())return null;return r;
}
/* WAV de 24 bits com 12 dB de folga; o motor devolve o volume e segura o teto */
function wav24(b){const n=b.length,o=new Uint8Array(44+n*6),d=new DataView(o.buffer),t=(p,s)=>{for(let i=0;i<s.length;i++)o[p+i]=s.charCodeAt(i)};t(0,'RIFF');d.setUint32(4,36+n*6,true);t(8,'WAVEfmt ');d.setUint32(16,16,true);d.setUint16(20,1,true);d.setUint16(22,2,true);d.setUint32(24,b.sampleRate,true);d.setUint32(28,b.sampleRate*6,true);d.setUint16(32,6,true);d.setUint16(34,24,true);t(36,'data');d.setUint32(40,n*6,true);const c=[b.getChannelData(0),b.getChannelData(1)];let p=44;for(let i=0;i<n;i++)for(const k of c){const x=Math.max(-8388608,Math.min(8388607,Math.round(k[i]*8388607)));o[p++]=x&255;o[p++]=x>>8&255;o[p++]=x>>16&255}return new Blob([o],{type:'audio/wav'})}
/* música inteira na memória, só para os pratos do ao vivo */
async function inteira(url){const {pos,n}=await inicioDe(url),d=new Int16Array(await faixa(url,pos,pos+n*4-1)),q=d.length>>1,b=new AudioBuffer({length:Math.max(1,q),numberOfChannels:2,sampleRate:SR}),E=b.getChannelData(0),D=b.getChannelData(1);for(let i=0;i<q;i++){E[i]=d[2*i]/32768;D[i]=d[2*i+1]/32768}return b}
window.OFDJSom={SR,criar,gerar,wav24,inteira,valor,emCurva,fimDe,durTotal,PARAMS,NEUTRO,GRAUS,resposta,tresBandas,medidor,estereo,limite,curvaSuja,dB};
})();
