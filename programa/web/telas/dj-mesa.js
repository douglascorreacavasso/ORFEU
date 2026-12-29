/* Mesa ao vivo do DJ: dois pratos, equalizador, crossfader, efeitos, fones em outra saída, amostras e gravação.
   O mesmo desenho de som serve para tocar e para a prévia feita fora do tempo real. */
(()=>{'use strict';
const SR=48000,L=['A','B'],lim=(x,a,b)=>Math.max(a,Math.min(b,x));
const ganhoEq=v=>v<0?-40*(-v)**1.5:9*v,cruzA=c=>Math.cos(lim(c,0,1)*Math.PI/2),cruzB=c=>Math.sin(lim(c,0,1)*Math.PI/2),corteBaixo=x=>x<0?20000*(140/20000)**-x:20000,corteAlto=x=>x>0?20*(5000/20)**x:20;
const suave=(p,v,t,q=.015)=>{p.cancelScheduledValues(t);p.setTargetAtTime(v,t,q)};
function efeitos(ctx){
  const g=v=>{const n=ctx.createGain();n.gain.value=v;return n},ent=g(1),sai=g(1),seco=g(1),grava=g(1),volta=g(0),rep=g(0),dr=ctx.createDelay(4),junta=g(1),ab=ctx.createBiquadFilter(),af=ctx.createBiquadFilter(),em=g(0),de=ctx.createDelay(4),er=g(.55),ec=ctx.createBiquadFilter(),rm=g(0),rv=ctx.createConvolver();
  dr.delayTime.value=.5;de.delayTime.value=.5;ab.type='lowpass';ab.frequency.value=20000;ab.Q.value=1.2;af.type='highpass';af.frequency.value=20;af.Q.value=1.2;ec.type='lowpass';ec.frequency.value=5200;rv.normalize=false;rv.buffer=OFDJSom.resposta(ctx,.55);
  ent.connect(seco).connect(junta);ent.connect(grava).connect(dr);dr.connect(volta).connect(dr);dr.connect(rep).connect(junta);junta.connect(af).connect(ab).connect(sai);
  ab.connect(em).connect(de);de.connect(ec).connect(er).connect(de);ec.connect(sai);ab.connect(rm).connect(rv).connect(sai);
  return {ent,sai,seco,grava,volta,rep,dr,ab,af,em,de,er,rm,params:{eco:em.gain,reverb:rm.gain,retorno:er.gain}};
}
function montar(ctx,saida){
  const g=v=>{const n=ctx.createGain();n.gain.value=v;return n},m={ctx},bus=g(1),fim=g(.84),dc=ctx.createDynamicsCompressor();dc.threshold.value=-2;dc.knee.value=0;dc.ratio.value=20;dc.attack.value=.002;dc.release.value=.12;
  for(const l of L){const c={ent:g(1),graves:ctx.createBiquadFilter(),medios:ctx.createBiquadFilter(),agudos:ctx.createBiquadFilter(),vol:g(1),cruz:g(1),fx:efeitos(ctx)};c.graves.type='lowshelf';c.graves.frequency.value=220;c.medios.type='peaking';c.medios.frequency.value=1000;c.medios.Q.value=.6;c.agudos.type='highshelf';c.agudos.frequency.value=3800;c.ent.connect(c.graves).connect(c.medios).connect(c.agudos).connect(c.vol).connect(c.cruz).connect(c.fx.ent);c.fx.sai.connect(bus);m[l]=c}
  m.amostras=g(.9);m.amostras.connect(bus);m.Mix={fx:efeitos(ctx)};bus.connect(m.Mix.fx.ent);m.Mix.fx.sai.connect(fim).connect(dc).connect(saida);m.fim=dc;return m;
}
const efeito=(m,alvo)=>m[alvo].fx;
function porEstado(m,e,t,q){const s=(p,v)=>q===0?(p.value=v,p.setValueAtTime(v,t)):suave(p,v,t,q);for(const l of L){const c=m[l],k=e[l];s(c.graves.gain,ganhoEq(k.graves));s(c.medios.gain,ganhoEq(k.medios));s(c.agudos.gain,ganhoEq(k.agudos));s(c.vol.gain,k.vol**1.6*1.25)}s(m.A.cruz.gain,cruzA(e.cruz));s(m.B.cruz.gain,cruzB(e.cruz))}
/* programa do Remix: rampas em batidas, iguais na prévia e ao vivo */
function programar(m,e,prog,T,spb){
  const rampa=(p,pts,f,passo=.5)=>{p.cancelScheduledValues(T);const v=b=>{let i=pts.findIndex(q=>q[0]>b);if(i<0)return pts.at(-1)[1];if(!i)return pts[0][1];const [x0,y0]=pts[i-1],[x1,y1]=pts[i];return y0+(y1-y0)*(b-x0)/(x1-x0)};const z=pts.at(-1)[0];p.setValueAtTime(f(v(0)),T);for(let b=passo;b<=z+1e-6;b+=passo)p.linearRampToValueAtTime(f(v(b)),T+b*spb)};
  for(const r of prog.rampas){if(r.p==='cruz'){rampa(m.A.cruz.gain,r.pts,cruzA);rampa(m.B.cruz.gain,r.pts,cruzB)}else if(r.p==='vol')rampa(m[r.a].vol.gain,r.pts,v=>v**1.6*1.25);else if(['graves','medios','agudos'].includes(r.p))rampa(m[r.a][r.p].gain,r.pts,ganhoEq);else if(r.p==='filtro'){rampa(m[r.a].fx.ab.frequency,r.pts,corteBaixo,.25);rampa(m[r.a].fx.af.frequency,r.pts,corteAlto,.25)}else{if(r.p==='eco')m[r.a].fx.de.delayTime.setValueAtTime(Math.min(4,(r.tempo||.75)*spb),T);rampa(m[r.a].fx.params[r.p],r.pts,v=>v)}}
  for(const q of prog.repete||[])repetir(m[q.a].fx,T+q.de*spb,q.tempo*spb,T+q.ate*spb);
  for(const s of prog.sons||[]){const f=m.ctx.createBufferSource(),g=m.ctx.createGain(),k=s.vel||1;f.buffer=s.buf;f.playbackRate.value=k;g.gain.value=s.g??.8;f.connect(g).connect(s.eco?(m._eco??=(()=>{const x=efeitos(m.ctx);x.em.gain.value=s.eco;x.de.delayTime.value=Math.min(4,.75*spb);x.sai.connect(m.amostras);return x})()).ent:m.amostras);f.start(T+s.b*spb,0,s.dur?s.dur*spb*k:undefined);(m._sons??=[]).push(f)}
}
function repetir(fx,t,d,ate){fx.dr.delayTime.setValueAtTime(lim(d,.01,4),Math.max(0,t-d-.05));for(const [p,a,b] of [[fx.seco,1,0],[fx.grava,1,0],[fx.volta,0,1],[fx.rep,0,1]]){p.gain.cancelScheduledValues(t);p.gain.setValueAtTime(b,t);if(ate)p.gain.setValueAtTime(a,ate)}}
class Prato{
  constructor(m,l){this.m=m;this.l=l;this.buf=null;this.zero=0;this.bpm=120;this.taxa=1;this.pos0=0;this.t0=0;this.tocando=false;this.laco=null;this.cue=0;this.src=null}
  get t(){return this.m.ctx.currentTime}
  get dur(){return this.buf?.duration||0}
  usar(buf,zero,bpm){this.solta();this.tocando=false;this.buf=buf;this.zero=zero;this.bpm=bpm;this.laco=null;this.pos0=this.cue=Math.min(zero,Math.max(0,buf.duration-.1));this.t0=this.t}
  trocarBuf(buf){const p=this.pos(),t=this.tocando;this.solta();this.buf=buf;this.pos0=Math.min(p,this.dur);if(t)this.liga(this.t+.01,p)}
  pos(t=this.t){if(!this.tocando)return this.pos0;let p=this.pos0+(t-this.t0)*this.taxa;const l=this.laco;if(l&&this.pos0<l.ate&&p>=l.ate)p=l.de+(p-l.de)%(l.ate-l.de);return Math.min(Math.max(p,0),this.dur)}
  batida(t){return (this.pos(t)-this.zero)*this.bpm/60}
  segundo(b){return this.zero+b*60/this.bpm}
  get bpmReal(){return this.bpm*this.taxa}
  liga(t,p){const s=this.m.ctx.createBufferSource(),g=this.m.ctx.createGain();s.buffer=this.buf;s.playbackRate.value=this.taxa;if(this.laco&&p<this.laco.ate){s.loop=true;s.loopStart=this.laco.de;s.loopEnd=this.laco.ate}s.connect(g).connect(this.m[this.l].ent);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(1,t+.004);s.start(t,p);this.src={s,g};this.pos0=p;this.t0=t;this.tocando=true;s.onended=()=>{if(this.src?.s===s){this.pos0=this.dur;this.tocando=false;this.src=null;this.fim?.()}}}
  solta(t=this.t){const q=this.src;this.src=null;if(!q)return;q.s.onended=null;q.g.gain.cancelScheduledValues(t);q.g.gain.setValueAtTime(1,t);q.g.gain.linearRampToValueAtTime(0,t+.004);try{q.s.stop(t+.01)}catch(_){}}
  tocar(t=this.t+.01){if(!this.buf||this.tocando)return;if(this.pos0>=this.dur-.02)this.pos0=0;this.liga(t,this.pos0)}
  parar(){if(!this.tocando)return;const p=this.pos();this.solta();this.tocando=false;this.pos0=p}
  ir(p,t=this.t+.01){p=lim(p,0,Math.max(0,this.dur-.02));if(this.laco&&(p<this.laco.de-1e-6||p>=this.laco.ate))this.laco=null;if(this.tocando){this.solta(t);this.liga(t,p)}else this.pos0=p}
  velocidade(r){const t=this.t+.01;if(this.tocando){this.pos0=this.pos(t);this.t0=t;this.src.s.playbackRate.cancelScheduledValues(t);this.src.s.playbackRate.setValueAtTime(r,t)}this.taxa=r}
  repetir(n){if(!n){this.laco=null;if(this.src){const t=this.t+.01,p=this.pos(t);this.solta(t);this.liga(t,p)}return}const t=this.t+.01,p=this.pos(t),q=Math.min(1,n),ini=this.laco?this.laco.de:this.segundo(Math.floor(this.batida(t)/q+1e-6)*q),de=Math.max(0,ini),ate=Math.min(this.dur,de+n*60/this.bpm);if(ate-de<.02)return;const nova=p>=ate?de+(p-de)%(ate-de):Math.max(p,de);this.laco={de,ate,n};if(this.tocando){this.solta(t);this.liga(t,nova)}else this.pos0=nova}
  /* próxima batida cheia (ou compasso) no relógio do som */
  proxima(q=1,folga=.03){const t=this.t+folga,b=this.batida(t),d=Math.ceil(b/q-1e-4)*q-b;return t+d*60/this.bpmReal}
}
async function criar(){
  const ctx=new AudioContext({sampleRate:SR,latencyHint:'interactive'}),fim=ctx.createGain(),grava=ctx.createMediaStreamDestination(),m=montar(ctx,fim);fim.connect(ctx.destination);fim.connect(grava);
  const med=n=>{const a=ctx.createAnalyser();a.fftSize=1024;n.connect(a);const b=new Float32Array(1024);return()=>{a.getFloatTimeDomainData(b);let p=0;for(let i=0;i<1024;i++){const x=Math.abs(b[i]);if(x>p)p=x}return p>1e-5?20*Math.log10(p):-100}},sp=ctx.createChannelSplitter(2);fim.connect(sp);const lado=i=>{const g=ctx.createGain();sp.connect(g,i);return med(g)};
  m.niveis={A:med(m.A.vol),B:med(m.B.vol),L:lado(0),R:lado(1)};
  const g=v=>{const n=ctx.createGain();n.gain.value=v;return n},fones=g(.8),fs=ctx.createMediaStreamDestination();m.tap={A:g(0),B:g(0),mix:g(1)};m.A.agudos.connect(m.tap.A).connect(fones);m.B.agudos.connect(m.tap.B).connect(fones);fim.connect(m.tap.mix).connect(fones);fones.connect(fs);m.fones=fones;m.previa=g(1);m.previa.connect(fones);m.fim2=fim;
  m.saidaFones=async id=>{if(!id){m.audio?.pause();m.audio=null;return}const a=m.audio||new Audio();a.srcObject=fs.stream;await a.setSinkId(id);await a.play();m.audio=a};
  m.gravar=()=>{const r=new MediaRecorder(grava.stream,{mimeType:'audio/webm;codecs=opus',audioBitsPerSecond:320000}),p=[];r.ondataavailable=e=>e.data.size&&p.push(e.data);r.start(1000);const ini=Date.now();return {ini,parar:()=>new Promise(ok=>{r.onstop=()=>ok(new Blob(p,{type:'audio/webm'}));r.stop()})}};
  m.pratos={A:new Prato(m,'A'),B:new Prato(m,'B')};return m;
}
/* prévia do Remix, feita fora do tempo real com o estado atual da mesa */
async function previa(m,e,prog,T,spb,bat){
  const n=Math.ceil((bat*spb+1.5)*SR),off=new OfflineAudioContext(2,n,SR),x=montar(off,off.destination);porEstado(x,e,0,0);
  for(const l of L){const p=m.pratos[l],ini=prog.toca?.[l];if(!p.buf||!(p.tocando||ini!==undefined))continue;const s=off.createBufferSource();s.buffer=prog.buf?.[l]||p.buf;s.playbackRate.value=prog.taxa?.[l]||p.taxa;const q=ini!==undefined?ini:p.pos(T);if(p.laco&&ini===undefined){s.loop=true;s.loopStart=p.laco.de;s.loopEnd=p.laco.ate}s.connect(x[l].ent);s.start(0,q)}
  programar(x,e,prog,0,spb);return off.startRendering();
}
window.OFDJMesa={criar,montar,Prato,porEstado,programar,repetir,previa,suave,corteBaixo,corteAlto,lim,cruzA,cruzB};
})();
