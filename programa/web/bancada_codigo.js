/* =====================================================================
   ORFEU · BANCADA DE MÚSICA EM CÓDIGO (bit) + BANCADA DJ  — 30/11/2026
   Pedido do doug: música programada no estilo Strudel/TidalCycles (live coding),
   divertida e educativa, e uma bancada de DJ (dois decks, crossfader, EQ, loop,
   sincronia de BPM, pads de batida estilo beatbox e sequenciador de 16 passos).
   Tudo roda no navegador com Web Audio, sem baixar nada: os sons de bateria e os
   sintetizadores são gerados por conta (síntese), não são amostras de fora.
   A linguagem é a mesma ideia da "mini-notação" do Strudel/Tidal (código livre):
     s("bd sd [hh hh] ~")   note("c3 e3 g3")   "<a b>"  "*2"  "bd(3,8)"  stack(...)
   ===================================================================== */
(function(){
'use strict';

/* ------------------------------------------------------------------ áudio comum */
let AC=null, MASTER=null, COMP=null, REV=null, REVIN=null, DLY=null, DLYIN=null, DLYFB=null, REC=null, ANALISE=null;
function audio(){
  if(AC) return AC;
  AC=new (window.AudioContext||window.webkitAudioContext)();
  MASTER=AC.createGain(); MASTER.gain.value=0.8;
  COMP=AC.createDynamicsCompressor(); COMP.threshold.value=-12; COMP.ratio.value=4;
  ANALISE=AC.createAnalyser(); ANALISE.fftSize=1024;
  MASTER.connect(COMP); COMP.connect(ANALISE); ANALISE.connect(AC.destination);
  // reverberação (impulso gerado por conta: ruído com queda exponencial)
  REV=AC.createConvolver(); const L=AC.sampleRate*2.2, b=AC.createBuffer(2,L,AC.sampleRate);
  for(let c=0;c<2;c++){const d=b.getChannelData(c); for(let i=0;i<L;i++) d[i]=(Math.random()*2-1)*Math.pow(1-i/L,2.6);}
  REV.buffer=b; REVIN=AC.createGain(); REVIN.connect(REV); REV.connect(MASTER);
  // eco (delay com realimentação)
  DLY=AC.createDelay(2); DLY.delayTime.value=0.375; DLYFB=AC.createGain(); DLYFB.gain.value=0.38;
  DLYIN=AC.createGain(); DLYIN.connect(DLY); DLY.connect(DLYFB); DLYFB.connect(DLY); DLY.connect(MASTER);
  return AC;
}
let RUIDO=null;
function ruido(){ if(RUIDO) return RUIDO; const n=AC.sampleRate*2; RUIDO=AC.createBuffer(1,n,AC.sampleRate); const d=RUIDO.getChannelData(0); for(let i=0;i<n;i++) d[i]=Math.random()*2-1; return RUIDO; }
let RUIDO_BIT=null;   // ruído de 8 bits (registrador de deslocamento, como nos videogames antigos)
function ruidoBit(){ if(RUIDO_BIT) return RUIDO_BIT; const n=AC.sampleRate; RUIDO_BIT=AC.createBuffer(1,n,AC.sampleRate); const d=RUIDO_BIT.getChannelData(0); let r=1, v=1;
  for(let i=0;i<n;i++){ if(i%24===0){ const bit=(r^(r>>1))&1; r=(r>>1)|(bit<<14); v=(r&1)?1:-1; } d[i]=v*0.7; } return RUIDO_BIT; }
const CURVAS={};
function crushCurva(bits){ if(CURVAS[bits]) return CURVAS[bits]; const n=4096, c=new Float32Array(n), q=Math.pow(2,bits-1);
  for(let i=0;i<n;i++){ const x=i/(n-1)*2-1; c[i]=Math.round(x*q)/q; } return CURVAS[bits]=c; }
const midiHz=m=>440*Math.pow(2,(m-69)/12);
const NOTAS={c:0,d:2,e:4,f:5,g:7,a:9,b:11};
function notaMidi(v){
  if(typeof v==='number') return v;
  const m=/^([a-gA-G])(#|b|s|f)?(-?\d)?$/.exec(String(v));
  if(!m){ const x=parseFloat(v); return isNaN(x)?null:x; }
  let n=NOTAS[m[1].toLowerCase()]; if(m[2]==='#'||m[2]==='s') n++; if(m[2]==='b'||m[2]==='f') n--;
  const oit=m[3]!==undefined?parseInt(m[3]):3; return n+12*(oit+1);
}
const ESCALAS={major:[0,2,4,5,7,9,11],maior:[0,2,4,5,7,9,11],minor:[0,2,3,5,7,8,10],menor:[0,2,3,5,7,8,10],
  pentatonic:[0,2,4,7,9],pentatonica:[0,2,4,7,9],minpent:[0,3,5,7,10],blues:[0,3,5,6,7,10],dorian:[0,2,3,5,7,9,10],
  dorico:[0,2,3,5,7,9,10],mixolydian:[0,2,4,5,7,9,10],phrygian:[0,1,3,5,7,8,10],chromatic:[0,1,2,3,4,5,6,7,8,9,10,11],
  harmonic:[0,2,3,5,7,8,11]};

/* ------------------------------------------------------------------ síntese: bateria e sintetizadores */
function envGain(t,ataque,queda,pico){ const g=AC.createGain(); g.gain.setValueAtTime(0.0001,t);
  g.gain.exponentialRampToValueAtTime(Math.max(0.0002,pico),t+Math.max(0.001,ataque)); g.gain.exponentialRampToValueAtTime(0.0001,t+ataque+queda); return g; }
function fonteRuido(t,dur,bit){ const s=AC.createBufferSource(); s.buffer=bit?ruidoBit():ruido(); s.loop=true; s.start(t,Math.random()*0.5); s.stop(t+dur+0.05); return s; }
function osc(tipo,f,t,dur){ const o=AC.createOscillator(); if(tipo==='pulse'){ o.setPeriodicWave(ondaPulso()); } else o.type=tipo; o.frequency.setValueAtTime(f,t); o.start(t); o.stop(t+dur+0.05); return o; }
let PULSO=null;
function ondaPulso(){ if(PULSO) return PULSO; const n=32, re=new Float32Array(n), im=new Float32Array(n), w=0.25;
  for(let k=1;k<n;k++){ im[k]=0; re[k]=(2/(k*Math.PI))*Math.sin(k*Math.PI*w); } PULSO=AC.createPeriodicWave(re,im); return PULSO; }

const BATERIA={
  bd(t,o,saida){ const bit=o.bank==='bit', longo=o.bank==='808'?0.55:(o.bank==='909'?0.22:0.32);
    const v=osc(bit?'square':'sine',(bit?110:155)*(o.speed||1)*(1+0.06*(o.n||0)),t,longo); v.frequency.exponentialRampToValueAtTime(bit?40:42,t+0.11);
    const g=envGain(t,0.002,longo,1.0); v.connect(g); g.connect(saida);
    if(o.bank==='909'||!o.bank){ const c=fonteRuido(t,0.02,false), cg=envGain(t,0.001,0.015,0.25); c.connect(cg); cg.connect(saida); } },
  sd(t,o,saida){ const bit=o.bank==='bit'; const r=fonteRuido(t,0.25,bit), f=AC.createBiquadFilter(); f.type='bandpass'; f.frequency.value=1900; f.Q.value=0.7;
    const g=envGain(t,0.001,0.2,0.8); r.connect(f); f.connect(g); g.connect(saida);
    const v=osc(bit?'square':'triangle',185*(o.speed||1),t,0.12), vg=envGain(t,0.001,0.1,0.55); v.connect(vg); vg.connect(saida); },
  hh(t,o,saida,aberto){ const r=fonteRuido(t,aberto?0.45:0.08,o.bank==='bit'), f=AC.createBiquadFilter(); f.type='highpass'; f.frequency.value=7200;
    const g=envGain(t,0.001,aberto?0.38:0.05,0.45); r.connect(f); f.connect(g); g.connect(saida); },
  oh(t,o,saida){ BATERIA.hh(t,o,saida,true); },
  cp(t,o,saida){ const r=fonteRuido(t,0.3,o.bank==='bit'), f=AC.createBiquadFilter(); f.type='bandpass'; f.frequency.value=1250; f.Q.value=1.2;
    const g=AC.createGain(); g.gain.setValueAtTime(0.0001,t); [0,0.011,0.022].forEach(d=>{ g.gain.setValueAtTime(0.8,t+d); g.gain.exponentialRampToValueAtTime(0.08,t+d+0.009); });
    g.gain.setValueAtTime(0.7,t+0.032); g.gain.exponentialRampToValueAtTime(0.0001,t+0.22); r.connect(f); f.connect(g); g.connect(saida); },
  rim(t,o,saida){ const v=osc('square',420,t,0.04), f=AC.createBiquadFilter(); f.type='bandpass'; f.frequency.value=1700; const g=envGain(t,0.001,0.035,0.5); v.connect(f); f.connect(g); g.connect(saida); },
  cb(t,o,saida){ const g=envGain(t,0.001,0.3,0.35), f=AC.createBiquadFilter(); f.type='bandpass'; f.frequency.value=2600; f.connect(g); g.connect(saida);
    [540,800].forEach(fr=>{ const v=osc('square',fr,t,0.32); v.connect(f); }); },
  tom(t,o,saida,base){ const v=osc(o.bank==='bit'?'square':'sine',(base||140)*(o.speed||1),t,0.35); v.frequency.exponentialRampToValueAtTime((base||140)*0.55,t+0.3);
    const g=envGain(t,0.002,0.32,0.8); v.connect(g); g.connect(saida); },
  lt(t,o,s){ BATERIA.tom(t,o,s,100); }, mt(t,o,s){ BATERIA.tom(t,o,s,145); }, ht(t,o,s){ BATERIA.tom(t,o,s,200); },
  cr(t,o,saida){ const r=fonteRuido(t,1.6,o.bank==='bit'), f=AC.createBiquadFilter(); f.type='highpass'; f.frequency.value=4800; const g=envGain(t,0.002,1.4,0.4); r.connect(f); f.connect(g); g.connect(saida); },
  blip(t,o,saida){ const v=osc('square',midiHz(o.note!=null?o.note:84),t,0.08); const g=envGain(t,0.001,0.07,0.35); v.connect(g); g.connect(saida); },
  laser(t,o,saida){ const v=osc('sawtooth',1800,t,0.25); v.frequency.exponentialRampToValueAtTime(120,t+0.22); const g=envGain(t,0.001,0.22,0.3); v.connect(g); g.connect(saida); },
  coin(t,o,saida){ const v=osc('square',988,t,0.35); v.frequency.setValueAtTime(1319,t+0.07); const g=envGain(t,0.001,0.32,0.3); v.connect(g); g.connect(saida); },
  // beatbox (boca): bumbo de boca, caixa "ts", chimbal "t"
  bx(t,o,saida){ const v=osc('sine',90,t,0.18); v.frequency.exponentialRampToValueAtTime(48,t+0.12); const r=fonteRuido(t,0.03,false), f=AC.createBiquadFilter(); f.type='lowpass'; f.frequency.value=900;
    const g=envGain(t,0.003,0.16,0.9); v.connect(g); r.connect(f); f.connect(g); g.connect(saida); },
  ts(t,o,saida){ const r=fonteRuido(t,0.14,false), f=AC.createBiquadFilter(); f.type='bandpass'; f.frequency.value=5200; f.Q.value=0.6; const g=envGain(t,0.004,0.12,0.6); r.connect(f); f.connect(g); g.connect(saida); },
  tk(t,o,saida){ const r=fonteRuido(t,0.03,false), f=AC.createBiquadFilter(); f.type='highpass'; f.frequency.value=3500; const g=envGain(t,0.001,0.025,0.5); r.connect(f); f.connect(g); g.connect(saida); },
};
const NOMES_BATERIA={bd:'bumbo',sd:'caixa',hh:'chimbal fechado',oh:'chimbal aberto',cp:'palma',rim:'aro',cb:'cowbell',lt:'tom grave',mt:'tom médio',ht:'tom agudo',
  cr:'prato',blip:'bip 8 bits',laser:'laser 8 bits',coin:'moeda 8 bits',bx:'bumbo de boca (beatbox)',ts:'caixa de boca',tk:'estalo de boca'};

function sintetizador(nome,t,dur,o,saida){
  const f=midiHz(o.note)*(o.speed||1);
  const ataque=o.attack!=null?o.attack:0.005, solta=o.release!=null?o.release:(nome==='pad'?0.6:0.08);
  const g=AC.createGain(); const pico=0.32; g.gain.setValueAtTime(0.0001,t); g.gain.exponentialRampToValueAtTime(pico,t+Math.max(0.002,ataque));
  let fimNota=t+Math.max(dur,ataque+0.01);
  if(nome==='pluck'||nome==='piano'){ g.gain.exponentialRampToValueAtTime(0.0001,t+ataque+(nome==='piano'?1.2:0.45)); fimNota=t+ataque+1.3; }
  else { g.gain.setValueAtTime(pico,fimNota); g.gain.exponentialRampToValueAtTime(0.0001,fimNota+solta); fimNota+=solta; }
  const durTot=fimNota-t;
  const tipos={sine:['sine'],seno:['sine'],square:['square'],quadrada:['square'],sawtooth:['sawtooth'],saw:['sawtooth'],triangle:['triangle'],tri:['triangle'],
    pulse:['pulse'],chip:['pulse'],bass:['sawtooth'],baixo:['sawtooth'],pluck:['sawtooth'],pad:['sawtooth','sawtooth'],piano:['triangle','sine'],supersaw:['sawtooth','sawtooth','sawtooth']};
  const lista=tipos[nome]||['triangle'];
  let entrada=g;
  if(nome==='bass'||nome==='baixo'||nome==='pluck'||nome==='pad'){ const lp=AC.createBiquadFilter(); lp.type='lowpass';
    lp.frequency.setValueAtTime(nome==='pluck'?4000:(nome==='pad'?1800:900),t); if(nome==='pluck') lp.frequency.exponentialRampToValueAtTime(400,t+0.3); lp.connect(g); entrada=lp; }
  lista.forEach((tp,i)=>{ const v=osc(tp,f*(i===1&&nome==='piano'?2:1),t,durTot); if(lista.length>1&&nome!=='piano') v.detune.value=(i-(lista.length-1)/2)*14;
    const vg=AC.createGain(); vg.gain.value=(nome==='piano'&&i===1)?0.25:1/lista.length; v.connect(vg); vg.connect(entrada); });
  if(nome==='noise'||nome==='ruido'){ const r=fonteRuido(t,durTot,true); r.connect(g); }
  g.connect(saida); return durTot;
}

/* toca um evento (objeto de controles) no tempo t, com duração dur (segundos) */
function tocarEvento(o,t,dur){
  audio();
  let saida=AC.createGain(); saida.gain.value=o.gain!=null?o.gain:0.9;
  let fim=saida;
  if(o.crush){ const ws=AC.createWaveShaper(); ws.curve=crushCurva(Math.max(1,Math.min(16,o.crush))); fim.connect(ws); fim=ws; }
  if(o.lpf){ const f=AC.createBiquadFilter(); f.type='lowpass'; f.frequency.value=o.lpf; f.Q.value=o.resonance||1; fim.connect(f); fim=f; }
  if(o.hpf){ const f=AC.createBiquadFilter(); f.type='highpass'; f.frequency.value=o.hpf; fim.connect(f); fim=f; }
  const pan=AC.createStereoPanner?AC.createStereoPanner():null;
  if(pan){ pan.pan.value=o.pan!=null?Math.max(-1,Math.min(1,o.pan*2-1)):0; fim.connect(pan); fim=pan; }
  fim.connect(MASTER);
  if(o.room){ const r=AC.createGain(); r.gain.value=Math.min(1,o.room); fim.connect(r); r.connect(REVIN); }
  if(o.delay){ const d=AC.createGain(); d.gain.value=Math.min(1,o.delay); fim.connect(d); d.connect(DLYIN); }
  const nome=o.s||(o.note!=null?'triangle':'bd');
  if(BATERIA[nome]&&o.note==null){ BATERIA[nome](t,o,saida); return; }
  if(BATERIA[nome]&&o.note!=null&&nome!=='blip'){ BATERIA[nome](t,o,saida); return; }
  if(o.note==null) o.note=48;
  sintetizador(nome,t,dur,o,saida);
}

/* ------------------------------------------------------------------ padrões (tempo em ciclos) */
class Pat{
  constructor(q){ this.q=q; }     // q(s,e) -> eventos {b,e,v} que tocam o intervalo [s,e)
  fmap(f){ return new Pat((s,e)=>this.q(s,e).map(ev=>({b:ev.b,e:ev.e,v:f(ev.v,ev)}))); }
  fast(x){ x=+x; if(!(x>0)) return silencio; return new Pat((s,e)=>this.q(s*x,e*x).map(ev=>({b:ev.b/x,e:ev.e/x,v:ev.v}))); }
  slow(x){ return this.fast(1/x); }
  late(x){ x=+x; return new Pat((s,e)=>this.q(s-x,e-x).map(ev=>({b:ev.b+x,e:ev.e+x,v:ev.v}))); }
  early(x){ return this.late(-x); }
  rev(){ return new Pat((s,e)=>{ const out=[]; for(let c=Math.floor(s);c<e;c++){ const a=Math.max(s,c), b=Math.min(e,c+1);
      this.q(2*c+1-b,2*c+1-a).forEach(ev=>out.push({b:2*c+1-ev.e,e:2*c+1-ev.b,v:ev.v})); } return out; }); }
  every(n,f){ const outro=f(this); return new Pat((s,e)=>{ const out=[]; for(let c=Math.floor(s);c<e;c++){ const a=Math.max(s,c), b=Math.min(e,c+1);
      (c%n===0?outro:this).q(a,b).forEach(ev=>out.push(ev)); } return out; }); }
  firstOf(n,f){ return this.every(n,f); }
  sometimesBy(p,f){ const outro=f(this); return new Pat((s,e)=>[...this.q(s,e).filter(ev=>acaso(ev.b,1)>=p), ...outro.q(s,e).filter(ev=>acaso(ev.b,1)<p)]); }
  sometimes(f){ return this.sometimesBy(0.5,f); } often(f){ return this.sometimesBy(0.75,f); } rarely(f){ return this.sometimesBy(0.25,f); }
  degradeBy(p){ return new Pat((s,e)=>this.q(s,e).filter(ev=>acaso(ev.b,7)>=p)); }
  degrade(){ return this.degradeBy(0.5); }
  ply(n){ return new Pat((s,e)=>{ const out=[]; this.q(s,e).forEach(ev=>{ const d=(ev.e-ev.b)/n; for(let i=0;i<n;i++) out.push({b:ev.b+i*d,e:ev.b+(i+1)*d,v:ev.v}); }); return out; }); }
  off(x,f){ return pilha([this, f(this.late(x))]); }
  jux(f){ return pilha([this.pan(0), f(this).pan(1)]); }
  superimpose(f){ return pilha([this, f(this)]); }
  palindrome(){ return this.every(2,p=>p.rev()); }
  // controles (aceitam número ou texto em mini-notação: "0.5 0.8")
  _ctl(nome,valor,conv){ if(typeof valor==='string'||valor instanceof Pat){ const vp=valor instanceof Pat?valor:mini(String(valor));
      return new Pat((s,e)=>this.q(s,e).map(ev=>{ const x=vp.q(ev.b,ev.b+1e-6).find(z=>z.b<=ev.b+1e-9); const val=x?x.v:null;
        return {b:ev.b,e:ev.e,v:Object.assign({},ev.v,val==null?{}:{[nome]:conv?conv(val):(isNaN(+val)?val:+val)})}; })); }
    return this.fmap(v=>Object.assign({},v,{[nome]:valor})); }
  s(x){ return this._ctl('s',x,v=>String(v)); } sound(x){ return this.s(x); }
  gain(x){ return this._ctl('gain',x); } velocity(x){ return this._ctl('gain',x); }
  lpf(x){ return this._ctl('lpf',x); } cutoff(x){ return this.lpf(x); } hpf(x){ return this._ctl('hpf',x); }
  resonance(x){ return this._ctl('resonance',x); } lpq(x){ return this.resonance(x); }
  room(x){ return this._ctl('room',x); } delay(x){ return this._ctl('delay',x); } pan(x){ return this._ctl('pan',x); }
  speed(x){ return this._ctl('speed',x); } attack(x){ return this._ctl('attack',x); } release(x){ return this._ctl('release',x); }
  crush(x){ return this._ctl('crush',x); } bank(x){ return this._ctl('bank',x,v=>String(v)); }
  legato(x){ return this._ctl('legato',x); }
  n(x){ return this._ctl('n',x); }
  note(x){ return this._ctl('note',x,notaMidi); }
  add(x){ return this.fmap(v=>Object.assign({},v,v.note!=null?{note:v.note+(+x)}:{n:(v.n||0)+(+x)})); }
  trans(x){ return this.add(x); }
  scale(nome){ const [raiz,tipo]=String(nome).split(':'); const base=notaMidi(/\d/.test(raiz)?raiz:raiz+'3'); const esc=ESCALAS[(tipo||'major').toLowerCase()]||ESCALAS.major;
    return this.fmap(v=>{ if(v.n==null) return v; const g=Math.round(+v.n), oit=Math.floor(g/esc.length), i=((g%esc.length)+esc.length)%esc.length;
      return Object.assign({},v,{note:base+12*oit+esc[i]}); }); }
}
function acaso(t,semente){ const x=Math.sin((t*1000.123+semente)*12.9898)*43758.5453; return x-Math.floor(x); }
const silencio=new Pat(()=>[]);
function puro(v){ return new Pat((s,e)=>{ const out=[]; for(let c=Math.floor(s);c<e;c++) out.push({b:c,e:c+1,v}); return out; }); }
function alterna(ps){ const n=ps.length; if(!n) return silencio;     // "<a b c>": um por ciclo
  return new Pat((s,e)=>{ const out=[]; for(let c=Math.floor(s);c<e;c++){ const a=Math.max(s,c), b=Math.min(e,c+1), i=((c%n)+n)%n, L=Math.floor(c/n), d=c-L;
    ps[i].q(a-d,b-d).forEach(ev=>out.push({b:ev.b+d,e:ev.e+d,v:ev.v})); } return out; }); }
function sequencia(ps,pesos){ const n=ps.length; if(!n) return silencio;
  if(!pesos||pesos.every(w=>w===1)) return alterna(ps).fast(n);
  const tot=pesos.reduce((a,b)=>a+b,0); let acum=0; const partes=ps.map((p,i)=>{ const ini=acum/tot; acum+=pesos[i]; return {p,ini,fim:acum/tot}; });
  return new Pat((s,e)=>{ const out=[]; for(let c=Math.floor(s);c<e;c++){ partes.forEach(({p,ini,fim})=>{ const a=Math.max(s,c+ini), b=Math.min(e,c+fim); if(b<=a) return;
      const esc=fim-ini; p.q(c+(a-c-ini)/esc,c+(b-c-ini)/esc).forEach(ev=>out.push({b:c+ini+(ev.b-c)*esc,e:c+ini+(ev.e-c)*esc,v:ev.v})); }); } return out; }); }
function pilha(ps){ ps=ps.filter(Boolean).map(p=>p instanceof Pat?p:mini(String(p))); return new Pat((s,e)=>ps.flatMap(p=>p.q(s,e))); }
function bjorklund(k,n){ // algoritmo de Bjorklund (o mesmo do Tidal/Strudel): espalha k batidas em n passos
  k=Math.max(0,Math.min(k,n)); if(!n) return []; if(!k) return Array(n).fill(0);
  let a=Array.from({length:k},()=>[1]), b=Array.from({length:n-k},()=>[0]);
  while(b.length>1){ const m=Math.min(a.length,b.length); const na=[]; for(let i=0;i<m;i++) na.push(a[i].concat(b[i]));
    const resto=a.length>m?a.slice(m):b.slice(m); a=na; b=resto; }
  return a.concat(b).flat(); }
function euclides(p,k,n,r){ let pas=bjorklund(k,n); r=r||0; if(r) pas=pas.slice(r%n).concat(pas.slice(0,r%n)); return sequencia(pas.map(x=>x?p:silencio)); }

/* ------------------------------------------------------------------ leitor da mini-notação */
function mini(texto){
  const tk=[]; const re=/\s*([\[\]<>{}(),*\/!?~@:._]|[^\s\[\]<>{}(),*\/!?@:_]+)/y; let m; re.lastIndex=0;
  const src=String(texto);
  while(re.lastIndex<src.length){ const ant=re.lastIndex; m=re.exec(src); if(!m){ if(/^\s*$/.test(src.slice(ant))) break; throw new Error('não entendi o texto perto de "'+src.slice(ant,ant+8)+'"'); } tk.push(m[1]); }
  let i=0; const ver=()=>tk[i], prox=()=>tk[i++];
  function sequenciaAte(fim){ // várias camadas separadas por vírgula
    const camadas=[]; let atual=[], pesos=[];
    while(i<tk.length&&ver()!==fim){
      if(ver()===','){ prox(); camadas.push(sequencia(atual,pesos)); atual=[]; pesos=[]; continue; }
      if(ver()==='!'&&atual.length){ prox(); if(/^\d+$/.test(ver()||'')){ const k=+prox(); for(let j=1;j<k;j++){ atual.push(atual[atual.length-1]); pesos.push(1); } } else { atual.push(atual[atual.length-1]); pesos.push(1); } continue; }
      if(ver()==='_'&&atual.length){ prox(); pesos[pesos.length-1]+=1; continue; }
      if(ver()==='.'){ prox(); continue; }
      let [p,peso]=termo(); atual.push(p); pesos.push(peso);
    }
    if(fim) { if(ver()!==fim) throw new Error('faltou fechar com '+fim); prox(); }
    camadas.push(sequencia(atual,pesos));
    return camadas.length>1?pilha(camadas):camadas[0];
  }
  function sequenciaAlterna(){ // dentro de < >
    const camadas=[]; let atual=[];
    while(i<tk.length&&ver()!=='>'){ if(ver()===','){ prox(); camadas.push(alterna(atual)); atual=[]; continue; }
      if(ver()==='!'&&atual.length){ prox(); atual.push(atual[atual.length-1]); continue; }
      atual.push(termo()[0]); }
    if(ver()!=='>') throw new Error('faltou fechar com >'); prox();
    camadas.push(alterna(atual)); return camadas.length>1?pilha(camadas):camadas[0];
  }
  function termo(){
    let t=prox(), p, peso=1;
    if(t==='[') p=sequenciaAte(']');
    else if(t==='<') p=sequenciaAlterna();
    else if(t==='~') p=silencio;
    else { let nome=t, n=null; if(ver()===':'){ prox(); n=+prox(); } p=puro(n!=null?nome+':'+n:nome); }
    for(;;){ const o=ver();
      if(o==='*'){ prox(); const x=fator(); p=p.fast(x); }
      else if(o==='/'){ prox(); const x=fator(); p=p.slow(x); }
      else if(o==='?'){ prox(); let q=0.5; if(/^0?\.\d+$|^\d+(\.\d+)?$/.test(ver()||'')&&tk[i-1]==='?') { const z=parseFloat(ver()); if(z<1){ q=z; prox(); } } p=p.degradeBy(q); }
      else if(o==='('){ prox(); const a=[]; while(ver()!==')'){ const x=prox(); if(x!==',') a.push(+x); if(i>=tk.length) throw new Error('faltou fechar o ritmo ( )'); } prox(); p=euclides(p,a[0],a[1],a[2]); }
      else if(o==='@'){ prox(); peso=+prox(); }
      else break; }
    return [p,peso];
  }
  function fator(){ const t=prox(); if(t==='<'){ const ps=[]; while(ver()!=='>') ps.push(+prox()); prox(); return ps[0]; } return +t; }
  const p=sequenciaAte(null);
  return p;
}

/* funções que o código pode usar */
function texto2pat(x){ return x instanceof Pat?x:mini(String(x)); }
function s(x){ return texto2pat(x).fmap(v=>{ const [nome,n]=String(v).split(':'); return n!=null?{s:nome,n:+n}:{s:nome}; }); }
function note(x){ return texto2pat(x).fmap(v=>({note:notaMidi(v)})); }
function n(x){ return texto2pat(x).fmap(v=>({n:+v})); }
function cat(...ps){ return alterna(ps.flat().map(texto2pat)); }
function seq(...ps){ return sequencia(ps.flat().map(texto2pat)); }
function stack(...ps){ return pilha(ps.flat()); }

/* ------------------------------------------------------------------ o tocador (agenda com antecedência) */
const TOC={ cps:0.5, pat:null, rodando:false, t0:0, ciclo0:0, prox:0, timer:null, historico:[], ultimo:'' };
function tempoParaCiclo(t){ return TOC.ciclo0+(t-TOC.t0)*TOC.cps; }
function cicloParaTempo(c){ return TOC.t0+(c-TOC.ciclo0)/TOC.cps; }
function agendar(){
  const ahead=0.12, agora=AC.currentTime, fimT=agora+ahead;
  const cIni=TOC.prox, cFim=tempoParaCiclo(fimT);
  if(cFim<=cIni) return;
  let evs=[]; try{ evs=TOC.pat.q(cIni,cFim).filter(ev=>ev.b>=cIni-1e-9&&ev.b<cFim); }catch(e){ mostrarErro(e); }
  evs.forEach(ev=>{ const t=cicloParaTempo(ev.b), dur=(ev.e-ev.b)/TOC.cps*(ev.v&&ev.v.legato||1);
    if(t<agora-0.01) return; try{ tocarEvento(Object.assign({},ev.v),Math.max(t,agora),dur); }catch(e){ mostrarErro(e); }
    TOC.historico.push({b:ev.b,e:ev.e,v:ev.v}); });
  if(TOC.historico.length>800) TOC.historico.splice(0,TOC.historico.length-800);
  TOC.prox=cFim;
}
function tocar(pat){
  audio(); if(AC.state==='suspended') AC.resume();
  TOC.pat=pat;
  if(!TOC.rodando){ TOC.rodando=true; TOC.t0=AC.currentTime+0.05; TOC.ciclo0=0; TOC.prox=0; TOC.historico=[];
    TOC.timer=setInterval(agendar,25); }
  DLY.delayTime.value=Math.min(1.9,0.375/TOC.cps*0.5);
}
function parar(){ TOC.rodando=false; clearInterval(TOC.timer); TOC.timer=null; }
function setcps(x){ if(TOC.rodando&&AC){ const c=tempoParaCiclo(AC.currentTime); TOC.ciclo0=c; TOC.t0=AC.currentTime; TOC.prox=Math.max(TOC.prox,c); } TOC.cps=+x; }
function setcpm(x){ setcps(x/60); }
function bpm(x){ setcps(x/60/4); }   // 4 tempos por ciclo
let mostrarErro=e=>console.error(e);

/* executa o código do usuário */
function avaliar(codigo){
  const ctx={s,sound:s,note,n,stack,cat,seq,fastcat:seq,slowcat:cat,silence:silencio,setcps,setcpm,bpm,mini,
    sine:'sine',saw:'sawtooth',square:'square',tri:'triangle'};
  const nomes=Object.keys(ctx), vals=nomes.map(k=>ctx[k]);
  if(/^\s*\$:/m.test(codigo)){
    const partes=codigo.split(/^\s*\$:/m); const corpo=partes[0]+'\nconst __p=[];\n'+partes.slice(1).map(p=>'__p.push(('+p+'\n));').join('\n')+'\nreturn stack(...__p);';
    return new Function(...nomes,'"use strict";'+corpo)(...vals);
  }
  // linhas de comando antes (setcps, bpm...) + a última expressão é a música
  const linhas=codigo.split('\n'); let corte=0;
  for(let k=0;k<linhas.length;k++){ const l=linhas[k].trim(); if(/^(setcps|setcpm|bpm|const|let|var)\b/.test(l)||l===''||l.startsWith('//')) corte=k+1; else break; }
  const antes=linhas.slice(0,corte).join('\n'), expr=linhas.slice(corte).join('\n').trim().replace(/;\s*$/,'');
  return new Function(...nomes,'"use strict";'+antes+'\nreturn ('+(expr||'silence')+'\n);')(...vals);
}

/* ------------------------------------------------------------------ lições (educativo) */
const LICOES=[
 {t:'1 · Primeira batida',x:'Cada palavra é um som e todas cabem num CICLO (um compasso). "bd" é o bumbo, "sd" a caixa. Quatro sons = quatro tempos iguais.',c:'bpm(110)\ns("bd sd bd sd")'},
 {t:'2 · Silêncio e chimbal',x:'"~" é uma pausa. "hh" é o chimbal. Experimente trocar a posição das pausas e ouvir a diferença.',c:'bpm(110)\nstack(\n  s("bd ~ bd ~"),\n  s("~ sd ~ sd"),\n  s("hh hh hh hh hh hh hh hh")\n)'},
 {t:'3 · Colchetes = dividir o tempo',x:'O que está entre [ ] cabe dentro de UM tempo. "[hh hh]" toca dois chimbais no lugar de um.',c:'bpm(100)\ns("bd [hh hh] sd [hh hh hh]")'},
 {t:'4 · Multiplicar e repetir',x:'"hh*8" = oito chimbais por ciclo. "bd!3" repete o bumbo 3 vezes. "*" acelera, "/" desacelera.',c:'bpm(120)\nstack(\n  s("bd!3 ~"),\n  s("hh*8").gain(0.5),\n  s("cp/2")\n)'},
 {t:'5 · Um por vez: < >',x:'Entre < > o Orfeu toca UM item por ciclo, alternando. Ótimo para variar o fim de cada compasso.',c:'bpm(118)\nstack(\n  s("bd*2 <sd cp>"),\n  s("hh*4 <hh*8 oh>").gain(0.45)\n)'},
 {t:'6 · Ritmo euclidiano',x:'"bd(3,8)" espalha 3 batidas o mais igual possível em 8 passos: é o tresillo, base do reggaeton e de muita música africana e latina. Teste (5,8), (7,16).',c:'bpm(100)\nstack(\n  s("bd(3,8)"),\n  s("~ cp"),\n  s("hh(5,8)").gain(0.4),\n  s("rim(7,16,2)").gain(0.5)\n)'},
 {t:'7 · Notas e melodia',x:'note("c4 e4 g4") toca notas (dó, mi, sol). .s("square") escolhe o timbre: sine, square, sawtooth, triangle, pulse, bass, pluck, pad, piano.',c:'bpm(96)\nnote("c4 e4 g4 <b3 c5>").s("piano").room(0.3)'},
 {t:'8 · Escalas: números viram notas',x:'n("0 2 4 7") são graus da escala. .scale("C:minor") transforma em notas de dó menor. Mude para "D:dorian" ou "A:blues".',c:'bpm(110)\nstack(\n  n("0 2 4 <7 6> 4 2").scale("C:minor").s("pluck").delay(0.3),\n  n("<0 -3 -2 -4>").scale("C2:minor").s("bass")\n)'},
 {t:'9 · Efeitos',x:'.lpf(800) corta os agudos (filtro), .room(0.5) põe reverberação, .delay(0.4) eco, .pan("0 1") muda de lado, .crush(4) deixa com cara de 8 bits.',c:'bpm(124)\nstack(\n  s("bd*4"),\n  s("hh*8").pan("0 1").gain(0.4),\n  note("c2 c2 eb2 g1").s("bass").lpf("<300 800 1500 3000>")\n)'},
 {t:'10 · Música 8 bits (videogame)',x:'.bank("bit") troca a bateria por sons de console antigo. "pulse" é a onda dos videogames. Sons extras: blip, coin, laser.',c:'bpm(140)\nstack(\n  s("bd sd bd sd").bank("bit"),\n  s("hh*8").bank("bit").gain(0.3),\n  n("0 2 4 7 9 7 4 2").scale("C5:major").s("pulse").gain(0.5),\n  n("<0 5 3 4>").scale("C3:major").s("square").crush(4).gain(0.6),\n  s("~ ~ ~ <coin ~ ~ laser>")\n)'},
 {t:'11 · Variação: every e sometimes',x:'.every(4, x=>x.fast(2)) acelera a cada 4 ciclos. .sometimes(x=>x.speed(2)) muda às vezes. Assim a música não fica repetitiva.',c:'bpm(115)\nstack(\n  s("bd ~ bd sd").every(4, x=>x.fast(2)),\n  s("hh*8").sometimes(x=>x.gain(0.15)).gain(0.45),\n  n("0 3 5 7").scale("A:minpent").s("sawtooth").lpf(1200).rev().every(2, x=>x.rev())\n)'},
 {t:'12 · Beatbox de boca',x:'bx = bumbo de boca, ts = caixa de boca, tk = estalo. Com eles dá para montar uma batida de beatbox.',c:'bpm(92)\ns("bx tk ts tk bx bx ts [tk tk]")'},
 {t:'13 · Camadas com $:',x:'Cada linha que começa com $: é uma camada separada (como no Strudel). Fica mais fácil ligar e desligar partes.',c:'bpm(122)\n$: s("bd*4").bank("909")\n$: s("~ cp ~ cp")\n$: s("hh*16").gain("0.2 0.5")\n$: note("<[c3,eb3,g3] [ab2,c3,eb3] [bb2,d3,f3] [g2,bb2,d3]>").s("pad").room(0.6).gain(0.5)'},
];

/* ------------------------------------------------------------------ DJ: decks */
function detectarBPM(buf){
  const sr=buf.sampleRate, d=buf.getChannelData(0), passo=Math.floor(sr/200);    // 200 pontos por segundo
  const n=Math.min(Math.floor(d.length/passo), 200*90); const env=new Float32Array(n);
  for(let i=0;i<n;i++){ let s=0; for(let k=0;k<passo;k++){ const x=d[i*passo+k]||0; s+=x*x; } env[i]=Math.sqrt(s/passo); }
  const on=new Float32Array(n); for(let i=1;i<n;i++) on[i]=Math.max(0,env[i]-env[i-1]);
  let melhor=0, lagM=0; for(let bpmT=70;bpmT<=180;bpmT+=0.5){ const lag=200*60/bpmT; let s=0;
    for(let i=0;i+lag*2<n;i+=1){ s+=on[i]*(on[Math.round(i+lag)]+0.5*on[Math.round(i+lag*2)]); }
    s*=Math.exp(-0.5*Math.pow(Math.log2(bpmT/120)/1.2,2));   // leve preferência pela faixa mais comum (perto de 120)
    if(s>melhor){ melhor=s; lagM=bpmT; } }
  return Math.round(lagM*10)/10;
}
function picos(buf,w){ const d=buf.getChannelData(0), por=Math.floor(d.length/w), out=new Float32Array(w);
  for(let i=0;i<w;i++){ let m=0; for(let k=0;k<por;k+=8){ const x=Math.abs(d[i*por+k]); if(x>m) m=x; } out[i]=m; } return out; }

function criarDeck(id){
  const ctx=audio();
  const D={id,buf:null,src:null,tocando:false,inicioCtx:0,pos:0,rate:1,bpm:null,cue:0,loop:null,nome:''};
  D.low=ctx.createBiquadFilter(); D.low.type='lowshelf'; D.low.frequency.value=250;
  D.mid=ctx.createBiquadFilter(); D.mid.type='peaking'; D.mid.frequency.value=1000; D.mid.Q.value=0.8;
  D.high=ctx.createBiquadFilter(); D.high.type='highshelf'; D.high.frequency.value=4000;
  D.filtro=ctx.createBiquadFilter(); D.filtro.type='allpass';
  D.vol=ctx.createGain(); D.xf=ctx.createGain(); D.eco=ctx.createGain(); D.eco.gain.value=0;
  D.low.connect(D.mid); D.mid.connect(D.high); D.high.connect(D.filtro); D.filtro.connect(D.vol); D.vol.connect(D.xf); D.xf.connect(MASTER);
  D.xf.connect(D.eco); D.eco.connect(DLYIN);
  D.posAtual=()=>{ if(!D.tocando) return D.pos; let p=D.pos+(AC.currentTime-D.inicioCtx)*D.rate;
    if(D.loop&&p>D.loop.fim){ const L=D.loop.fim-D.loop.ini; p=D.loop.ini+((p-D.loop.ini)%L); } return Math.min(p,D.buf?D.buf.duration:0); };
  D.play=()=>{ if(!D.buf||D.tocando) return; if(AC.state==='suspended') AC.resume();
    const s=AC.createBufferSource(); s.buffer=D.buf; s.playbackRate.value=D.rate; s.connect(D.low);
    if(D.loop){ s.loop=true; s.loopStart=D.loop.ini; s.loopEnd=D.loop.fim; }
    s.start(0,Math.min(D.pos,D.buf.duration-0.01)); D.src=s; D.inicioCtx=AC.currentTime; D.tocando=true;
    s.onended=()=>{ if(D.src===s&&D.tocando&&!D.loop){ D.tocando=false; D.pos=0; } }; };
  D.pause=()=>{ if(!D.tocando) return; D.pos=D.posAtual(); D.tocando=false; try{ D.src.stop(); }catch(_){} D.src=null; };
  D.irPara=t=>{ const estava=D.tocando; D.pause(); D.pos=Math.max(0,Math.min(t,(D.buf?D.buf.duration:0)-0.05)); if(estava) D.play(); };
  D.setRate=r=>{ if(D.tocando){ D.pos=D.posAtual(); D.inicioCtx=AC.currentTime; } D.rate=r; if(D.src) D.src.playbackRate.value=r; };
  D.setLoop=batidas=>{ if(!D.buf) return; if(!batidas){ const estava=D.tocando; D.pause(); D.loop=null; if(estava) D.play(); return; }
    const bt=60/(D.bpm||120); const ini=D.posAtual(); D.loop={ini,fim:Math.min(D.buf.duration,ini+bt*batidas),batidas};
    const estava=D.tocando; D.pause(); D.pos=ini; if(estava) D.play(); };
  D.setFiltro=v=>{ // -1 = só graves (passa-baixa) · 0 = neutro · +1 = só agudos (passa-alta)
    if(Math.abs(v)<0.04){ D.filtro.type='allpass'; return; }
    if(v<0){ D.filtro.type='lowpass'; D.filtro.frequency.value=20000*Math.pow(0.01,-v); D.filtro.Q.value=1.2; }
    else { D.filtro.type='highpass'; D.filtro.frequency.value=20*Math.pow(400,v); D.filtro.Q.value=1.2; } };
  return D;
}

/* ------------------------------------------------------------------ MIDI (arquivo .mid padrão, tipo 0) */
const GM_BATERIA={bd:36,bx:36,sd:38,ts:38,rim:37,tk:37,cp:39,hh:42,oh:46,lt:45,mt:47,ht:50,cr:49,cb:56,blip:76,coin:81,laser:80};
function vlq(n){ const b=[n&0x7f]; n>>=7; while(n>0){ b.unshift((n&0x7f)|0x80); n>>=7; } return b; }
function midiDeEventos(evs,cps,ciclos){ // evs: [{b,e,v}] em ciclos
  const PPQ=480, porCiclo=PPQ*4, usPorNegra=Math.round(1e6/(cps*4)); const msgs=[];
  evs.forEach(ev=>{ const v=ev.v||{}; const t0=Math.round(ev.b*porCiclo), t1=Math.max(t0+1,Math.round(ev.e*porCiclo*(v.legato||1)));
    const vel=Math.max(1,Math.min(127,Math.round((v.gain!=null?v.gain:0.9)*110)));
    let canal, nota;
    if(v.note==null&&GM_BATERIA[v.s]!=null){ canal=9; nota=GM_BATERIA[v.s]; }
    else { canal=0; nota=Math.round(v.note!=null?v.note:48); }
    if(nota<0||nota>127) return;
    msgs.push([t0,0x90|canal,nota,vel]); msgs.push([canal===9?t0+60:t1,0x80|canal,nota,0]); });
  msgs.sort((a,b)=>a[0]-b[0]||((a[1]&0xf0)-(b[1]&0xf0)));
  const trilha=[0,0xff,0x51,3,(usPorNegra>>16)&255,(usPorNegra>>8)&255,usPorNegra&255, 0,0xff,0x58,4,4,2,24,8];
  let ult=0; msgs.forEach(m=>{ trilha.push(...vlq(m[0]-ult),m[1],m[2],m[3]); ult=m[0]; });
  trilha.push(...vlq(Math.max(0,ciclos*porCiclo-ult)),0xff,0x2f,0);
  const cab=[0x4d,0x54,0x68,0x64,0,0,0,6,0,0,0,1,(PPQ>>8)&255,PPQ&255];
  const tl=trilha.length; const corpo=[0x4d,0x54,0x72,0x6b,(tl>>24)&255,(tl>>16)&255,(tl>>8)&255,tl&255,...trilha];
  return new Uint8Array([...cab,...corpo]);
}
function baixar(bytes,nome,tipo){ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([bytes],{type:tipo||'audio/midi'}));
  a.download=nome; document.body.appendChild(a); a.click(); a.remove(); }

/* ------------------------------------------------------------------ tela */
const COR=(n,f)=>{ const v=getComputedStyle(document.documentElement).getPropertyValue(n).trim(); return v||f; };
const CSS=`
.bc-abas{display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap}
.bc-aba{padding:8px 14px;border-radius:9px;border:1px solid var(--line2);background:rgba(255,255,255,.03);color:var(--dim);cursor:pointer;font-weight:600}
.bc-aba.on{color:var(--cyan);border-color:var(--blue);background:rgba(47,169,255,.12)}
.bc-grade{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(260px,1fr);gap:14px}
@media(max-width:900px){.bc-grade{grid-template-columns:1fr}}
.bc-cod{width:100%;min-height:260px;font-family:'JetBrains Mono',monospace;font-size:14px;line-height:1.55;background:var(--bg);color:var(--ink);border:1px solid var(--line2);border-radius:10px;padding:12px;resize:vertical;tab-size:2}
.bc-cod:focus{outline:none;border-color:var(--blue)}
.bc-erro{color:var(--red);font-size:12px;min-height:16px;font-family:'JetBrains Mono',monospace;white-space:pre-wrap}
.bc-roll{width:100%;height:170px;background:var(--bg);border:1px solid var(--line);border-radius:10px;display:block}
.bc-lic{padding:9px 10px;border:1px solid var(--line);border-radius:9px;margin-bottom:7px;cursor:pointer;background:rgba(255,255,255,.02)}
.bc-lic:hover{border-color:var(--blue)} .bc-lic b{font-size:13px} .bc-lic p{font-size:12px;color:var(--dim);margin-top:4px;line-height:1.45}
.bc-sons{display:flex;flex-wrap:wrap;gap:5px} .bc-som{font-family:'JetBrains Mono';font-size:11px;padding:4px 7px;border-radius:7px;border:1px solid var(--line2);cursor:pointer;color:var(--ink)}
.bc-som:hover{border-color:var(--cyan)}
.dj-decks{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:900px){.dj-decks{grid-template-columns:1fr}}
.dj-deck{border:1px solid var(--line);border-radius:12px;padding:12px;background:var(--panel)}
.dj-onda{width:100%;height:70px;background:var(--bg);border-radius:8px;display:block;cursor:pointer}
.dj-lin{display:flex;align-items:center;gap:8px;margin-top:8px;flex-wrap:wrap}
.dj-lin label{font-size:11px;color:var(--dim);min-width:58px}
.dj-lin input[type=range]{flex:1;min-width:90px}
.dj-big{font-family:'JetBrains Mono';font-size:20px;color:var(--cyan)}
.dj-meio{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;border:1px solid var(--line);border-radius:12px;padding:10px}
.dj-pads{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.dj-pad{height:62px;border-radius:10px;border:1px solid var(--line2);background:var(--panel2);color:var(--ink);font-weight:700;cursor:pointer;font-size:12px;user-select:none}
.dj-pad.on,.dj-pad:active{background:var(--blue);color:var(--bg);border-color:var(--cyan)}
.dj-pad small{display:block;font-weight:400;color:var(--dim);font-size:10px}
.dj-seq{display:grid;grid-template-columns:110px repeat(16,1fr);gap:3px;align-items:center;overflow-x:auto}
.dj-seq .nm{font-size:11px;color:var(--dim)}
.dj-passo{height:24px;border-radius:5px;border:1px solid var(--line2);background:var(--panel2);cursor:pointer}
.dj-passo.b4{border-color:var(--dim2)} .dj-passo.on{background:var(--blue)} .dj-passo.agora{box-shadow:0 0 0 2px var(--amber) inset}
.bc-dica{font-size:12px;color:var(--dim);line-height:1.5}
#scr-codigo .panel-t{flex-wrap:wrap;gap:6px}
#bc-dj[data-tam="compacto"] [data-nivel="completo"],#bc-dj[data-tam="mini"] [data-nivel]{display:none}
#bc-dj[data-tam="mini"] [data-sync],#bc-dj[data-tam="mini"] [data-nudge],#bc-dj[data-tam="mini"] [data-cue],#bc-dj[data-tam="mini"] [data-volta]{display:none}
.bc-vu{height:8px;border-radius:5px;background:var(--panel2);overflow:hidden} .bc-vu i{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--green),var(--amber),var(--red))}
`;

const SONS_LISTA=['bd','sd','hh','oh','cp','rim','cb','lt','mt','ht','cr','bx','ts','tk','blip','coin','laser'];
const SINTES=['sine','square','sawtooth','triangle','pulse','bass','pluck','pad','piano','supersaw'];

function render(){ return `<style>${CSS}</style>
 <div class="screen-head"><h1>Bancada de música em código</h1><span class="subtitle">Programe batidas e melodias (estilo Strudel) ou mixe como DJ — divertido, educativo, tudo no seu PC</span></div>
 <div class="bc-abas"><div class="bc-aba on" data-bcaba="cod">💻 Código (bit)</div><div class="bc-aba" data-bcaba="dj">🎧 DJ</div>
   <span style="margin-left:auto" class="row"><button class="btn sm" id="bc-gravar">⏺ Gravar o que toca</button><span class="tag" id="bc-gravando"></span></span></div>
 <div class="bc-vu" style="margin-bottom:10px"><i id="bc-vu"></i></div>

 <div id="bc-cod" class="bc-grade">
   <div class="stack">
     <div class="panel"><div class="panel-t">Código <span class="lbl" style="margin-left:8px">Ctrl+Enter toca/atualiza · Ctrl+. para</span>
       <span style="margin-left:auto" class="row"><button class="btn pri sm" id="bc-tocar">▶ Tocar / atualizar</button><button class="btn sm" id="bc-parar">⏹ Parar</button>
       <button class="btn sm" id="bc-surpresa">🎲 Surpresa</button><button class="btn sm" id="bc-salvar">💾 Guardar no Orfeu</button><button class="btn sm" id="bc-midi" title="baixa 4 ciclos em MIDI: abre em qualquer programa de música ou partitura">🎼 MIDI</button></span></div>
       <div style="padding:12px" class="stack"><textarea class="bc-cod" id="bc-texto" spellcheck="false"></textarea><div class="bc-erro" id="bc-erro"></div>
       <canvas class="bc-roll" id="bc-roll"></canvas><div class="lbl" id="bc-info">O desenho mostra cada som no tempo: a linha amarela é o agora.</div></div></div>
     <div class="panel"><div class="panel-t">Sons que você pode usar (clique para ouvir)</div><div style="padding:12px" class="stack">
       <div class="lbl">Bateria e efeitos — use em s("...")</div><div class="bc-sons">${SONS_LISTA.map(x=>`<span class="bc-som" data-som="${x}" title="${NOMES_BATERIA[x]||x}">${x}</span>`).join('')}</div>
       <div class="lbl">Timbres para notas — use em .s("...")</div><div class="bc-sons">${SINTES.map(x=>`<span class="bc-som" data-sinte="${x}">${x}</span>`).join('')}</div>
       <div class="lbl">Bancos de bateria: .bank("808") grave e longo · .bank("909") seco · .bank("bit") 8 bits</div>
       <div class="bc-dica">Mini-notação: <b>~</b> pausa · <b>[a b]</b> divide um tempo · <b>&lt;a b&gt;</b> um por ciclo · <b>a*2</b> mais rápido · <b>a/2</b> mais lento · <b>a!3</b> repete · <b>a?</b> às vezes · <b>a(3,8)</b> euclidiano · <b>[a,b]</b> junto (acorde) · <b>a@3</b> mais comprido · <b>bd:2</b> variação.<br>
       Funções: stack, cat, seq · .fast .slow .rev .every .sometimes .degradeBy .ply .off .jux · .gain .lpf .hpf .room .delay .pan .crush .speed .attack .release .legato · n(...).scale("C:minor") · .add(12) · bpm(120)</div>
     </div></div>
   </div>
   <div class="panel"><div class="panel-t">📘 Lições (clique para carregar)</div><div style="padding:12px;max-height:880px;overflow:auto" id="bc-licoes">
     ${LICOES.map((l,i)=>`<div class="bc-lic" data-lic="${i}"><b>${l.t}</b><p>${l.x}</p></div>`).join('')}
     <div class="lbl" style="margin-top:10px">Guardadas no Orfeu</div><div id="bc-guardadas" class="stack" style="margin-top:6px"></div>
   </div></div>
 </div>

 <div id="bc-dj" class="stack" style="display:none">
   <div class="panel"><div style="padding:8px 12px" class="dj-lin" id="dj-partes"><label style="min-width:0">Mostrar:</label>
     ${[['decks','🎚 Decks'],['xf','↔ Crossfader'],['seq','🥁 Sequenciador'],['pads','👊 Pads'],['dica','📘 Dicas']].map(([k,t])=>`<button class="btn sm pri" data-parte="${k}">${t}</button>`).join('')}
     <label style="min-width:0;margin-left:10px">Tamanho dos decks:</label>
     <select class="field" id="dj-tamanho"><option value="completo">Completo</option><option value="compacto">Compacto (sem EQ/efeitos)</option><option value="mini">Mini (só onda e play)</option></select></div></div>
   <div class="dj-decks" data-bloco="decks">${['A','B'].map(d=>`
     <div class="dj-deck" data-deck="${d}">
       <div class="row" style="justify-content:space-between"><b>Deck ${d}</b><span class="dj-big" data-bpm>— BPM</span></div>
       <div class="dj-lin"><select class="field" data-musica style="flex:1;min-width:150px"></select><label class="btn sm" style="min-width:0">📂 Arquivo<input type="file" accept="audio/*" data-arquivo style="display:none"></label></div>
       <div class="lbl" data-nome style="margin-top:6px">nenhuma música carregada</div>
       <canvas class="dj-onda" data-onda></canvas>
       <div class="dj-lin"><button class="btn pri sm" data-play>▶</button><button class="btn sm" data-cue title="marca o ponto de volta (cue)">CUE</button><button class="btn sm" data-volta title="volta ao cue">⏮</button>
         <button class="btn sm" data-sync title="iguala o BPM ao outro deck">SYNC</button><button class="btn sm" data-nudge="-1" title="empurra para trás">◀</button><button class="btn sm" data-nudge="1" title="empurra para frente">▶</button>
         <span class="tag" data-tempo>0:00</span></div>
       <div class="dj-lin" data-nivel="compacto"><label>Loop</label>${[1,2,4,8].map(b=>`<button class="btn sm" data-loop="${b}">${b}</button>`).join('')}<button class="btn sm" data-loop="0">sair</button></div>
       <div class="dj-lin" data-nivel="completo"><label>Andamento</label><input type="range" min="-16" max="16" step="0.1" value="0" data-pitch><span class="tag" data-pitchv>0%</span></div>
       <div class="dj-lin" data-nivel="completo"><label>Graves</label><input type="range" min="-30" max="8" step="1" value="0" data-eq="low"><button class="btn sm" data-kill="low">✕</button></div>
       <div class="dj-lin" data-nivel="completo"><label>Médios</label><input type="range" min="-30" max="8" step="1" value="0" data-eq="mid"><button class="btn sm" data-kill="mid">✕</button></div>
       <div class="dj-lin" data-nivel="completo"><label>Agudos</label><input type="range" min="-30" max="8" step="1" value="0" data-eq="high"><button class="btn sm" data-kill="high">✕</button></div>
       <div class="dj-lin" data-nivel="completo"><label>Filtro</label><input type="range" min="-1" max="1" step="0.01" value="0" data-filtro></div>
       <div class="dj-lin" data-nivel="completo"><label>Eco</label><input type="range" min="0" max="0.8" step="0.01" value="0" data-eco></div>
       <div class="dj-lin" data-nivel="completo"><label>Volume</label><input type="range" min="0" max="1.2" step="0.01" value="1" data-vol></div>
     </div>`).join('')}</div>
   <div class="panel" data-bloco="xf"><div class="panel-t">Crossfader <span class="lbl" style="margin-left:8px">esquerda = Deck A · direita = Deck B</span></div>
     <div style="padding:12px" class="dj-lin"><b>A</b><input type="range" min="0" max="1" step="0.005" value="0.5" id="dj-xf" style="flex:1"><b>B</b>
       <label style="min-width:0">curva</label><select class="field" id="dj-curva"><option value="suave">suave (mix longo)</option><option value="corte">corte (scratch)</option></select></div></div>
   <div class="bc-grade">
     <div class="panel" data-bloco="seq"><div class="panel-t">🥁 Sequenciador de 16 passos <span style="margin-left:auto" class="row"><label class="lbl">BPM</label><input class="field" id="dj-bpm" type="number" value="120" style="width:72px">
       <button class="btn pri sm" id="dj-seqplay">▶</button><button class="btn sm" id="dj-seqlimpa">limpar</button><button class="btn sm" id="dj-seqcod">➜ virar código</button><button class="btn sm" id="dj-seqmidi">🎼 MIDI</button></span></div>
       <div style="padding:12px"><div class="dj-seq" id="dj-seq"></div><div class="bc-dica" style="margin-top:8px">Clique nos quadrados para ligar o som naquele passo. Os 16 passos são um compasso (4 tempos × 4). "virar código" mostra a mesma batida na língua da bancada de código — assim dá para aprender os dois jeitos.</div></div></div>
     <div class="panel" data-bloco="pads"><div class="panel-t">👊 Pads de batida (beatbox) <span class="lbl" style="margin-left:8px">teclas 1-8</span></div>
       <div style="padding:12px"><div class="dj-pads" id="dj-pads"></div>
       <div class="dj-lin"><label style="min-width:0">banco</label><select class="field" id="dj-banco"><option value="">normal</option><option value="808">808</option><option value="909">909</option><option value="bit">8 bits</option><option value="boca">beatbox (boca)</option></select></div></div></div>
   </div>
   <div class="panel" data-bloco="dica"><div class="panel-t">📘 Como fazer uma transição de DJ</div><div style="padding:12px" class="bc-dica">
     1) Toque a música no Deck A e deixe o crossfader na esquerda. 2) Carregue a próxima no Deck B, aperte SYNC para igualar o BPM e use ◀ ▶ para alinhar as batidas (ouça os bumbos juntos).
     3) Abaixe os GRAVES do Deck B, dê play no começo de um compasso e leve o crossfader devagar para o meio. 4) Troque os graves: abaixe os do A e suba os do B (dois bumbos juntos embolam).
     5) Termine o crossfader na direita. Truques: LOOP de 4 batidas para ganhar tempo; FILTRO para a esquerda tira os agudos antes da troca; ECO no fim da música que sai.
     <br>BPM = batidas por minuto. O Orfeu mede o BPM sozinho quando a música carrega (procura a repetição das batidas).</div></div>
 </div>`; }

function init(){
  const raiz=document.getElementById('scr-codigo')||document;
  const q=sel=>raiz.querySelector(sel), qa=sel=>[...raiz.querySelectorAll(sel)];
  const txt=q('#bc-texto'), err=q('#bc-erro');
  mostrarErro=e=>{ err.textContent='⚠ '+(e&&e.message||e); };
  let salvo=''; try{ salvo=localStorage.getItem('orfeu_bancada_codigo')||''; }catch(_){}
  txt.value=salvo||LICOES[1].c;
  qa('[data-bcaba]').forEach(a=>a.onclick=()=>{ qa('[data-bcaba]').forEach(b=>b.classList.toggle('on',b===a));
    q('#bc-cod').style.display=a.dataset.bcaba==='cod'?'':'none'; q('#bc-dj').style.display=a.dataset.bcaba==='dj'?'':'none'; if(a.dataset.bcaba==='dj') iniciarDJ(); });
  function rodar(){ err.textContent=''; try{ audio(); const p=avaliar(txt.value); if(!(p instanceof Pat)) throw new Error('a última linha tem de ser uma música, ex.: s("bd sd")');
      p.q(0,1); tocar(p); TOC.ultimo=txt.value; try{ localStorage.setItem('orfeu_bancada_codigo',txt.value); }catch(_){}
    }catch(e){ mostrarErro(e); } }
  q('#bc-tocar').onclick=rodar; q('#bc-parar').onclick=parar;
  txt.addEventListener('keydown',e=>{ if(e.ctrlKey&&e.key==='Enter'){ e.preventDefault(); rodar(); } if(e.ctrlKey&&e.key==='.'){ e.preventDefault(); parar(); }
    if(e.key==='Tab'){ e.preventDefault(); const a=txt.selectionStart; txt.value=txt.value.slice(0,a)+'  '+txt.value.slice(txt.selectionEnd); txt.selectionStart=txt.selectionEnd=a+2; } });
  qa('[data-lic]').forEach(l=>l.onclick=()=>{ txt.value=LICOES[+l.dataset.lic].c; rodar(); });
  qa('[data-som]').forEach(b=>b.onclick=()=>{ audio(); if(AC.state==='suspended') AC.resume(); tocarEvento({s:b.dataset.som},AC.currentTime+0.02,0.3); });
  qa('[data-sinte]').forEach(b=>b.onclick=()=>{ audio(); if(AC.state==='suspended') AC.resume(); [60,64,67].forEach((m,i)=>tocarEvento({s:b.dataset.sinte,note:m},AC.currentTime+0.02+i*0.22,0.2)); });
  q('#bc-surpresa').onclick=()=>{ const r=a=>a[Math.floor(Math.random()*a.length)];
    const esc=r(['C:minor','A:minpent','D:dorian','E:phrygian','F:major','G:blues']), tim=r(['pluck','pulse','sawtooth','piano','square']);
    const kb=r(['bd*4','bd(3,8)','bd ~ bd ~','bd [~ bd] ~ bd','bd(5,8)']), ritmo=r(['~ sd','~ cp ~ [cp cp]','~ sd ~ <sd cp>']);
    txt.value=`bpm(${r([92,100,110,120,128,140])})\nstack(\n  s("${kb}")${r(['','.bank("808")','.bank("909")','.bank("bit")'])},\n  s("${ritmo}"),\n  s("hh*${r([4,8,16])}").gain(0.35),\n  n("${Array.from({length:r([4,6,8])},()=>r([0,1,2,3,4,5,7,'~'])).join(' ')}").scale("${esc}").s("${tim}").delay(0.25).room(0.3),\n  n("<0 ${r([3,5,-2])} ${r([4,-3,2])} ${r([5,-4,1])}>").scale("${esc.replace(':','2:')}").s("bass")\n)`;
    rodar(); };
  q('#bc-midi').onclick=()=>{ err.textContent=''; try{ const p=avaliar(txt.value); const ciclos=4;
      const evs=p.q(0,ciclos).filter(ev=>ev.b>=0&&ev.b<ciclos); if(!evs.length) throw new Error('a música não tem nenhuma nota nos 4 primeiros ciclos');
      baixar(midiDeEventos(evs,TOC.cps,ciclos),'orfeu_codigo_'+new Date().toISOString().slice(0,19).replace(/[:T]/g,'-')+'.mid');
      toast('MIDI salvo em Downloads ('+evs.length+' notas, '+Math.round(TOC.cps*240)+' BPM)'); }catch(e){ mostrarErro(e); } };
  q('#bc-salvar').onclick=async()=>{ const titulo=await window.ORFEUDialog.prompt('Nome desta música em código:','batida '+new Date().toLocaleTimeString().slice(0,5)); if(!titulo) return;
    try{ const r=await API.post('/api/codigo_musica',{titulo,codigo:txt.value,tipo:'codigo',bpm:Math.round(TOC.cps*240)}); toast('Guardada no Orfeu: '+(r.arquivo||'ok')); listarGuardadas(); }catch(e){ toast('Não guardou: '+e.message,'err'); } };
  async function listarGuardadas(){ try{ const r=await API.get('/api/codigo_musica'); const box=q('#bc-guardadas');
      box.innerHTML=(r.itens||[]).slice(0,30).map((it,i)=>`<div class="bc-lic" data-guard="${i}"><b>${it.titulo}</b><p>${it.data||''}</p></div>`).join('')||'<div class="lbl">nenhuma ainda</div>';
      box.querySelectorAll('[data-guard]').forEach(d=>d.onclick=()=>{ txt.value=r.itens[+d.dataset.guard].codigo; rodar(); }); }catch(_){} }
  listarGuardadas();

  // gravação (webm) do que sai no alto-falante
  let gravador=null, pedacos=[];
  q('#bc-gravar').onclick=()=>{ audio(); if(gravador){ gravador.stop(); return; }
    if(!REC){ REC=AC.createMediaStreamDestination(); ANALISE.connect(REC); }
    pedacos=[]; gravador=new MediaRecorder(REC.stream); gravador.ondataavailable=e=>pedacos.push(e.data);
    gravador.onstop=()=>{ const b=new Blob(pedacos,{type:'audio/webm'}); const a=document.createElement('a'); a.href=URL.createObjectURL(b);
      a.download='orfeu_bancada_'+new Date().toISOString().slice(0,19).replace(/[:T]/g,'-')+'.webm'; document.body.appendChild(a); a.click(); a.remove();
      gravador=null; q('#bc-gravando').textContent='arquivo salvo em Downloads'; q('#bc-gravar').textContent='⏺ Gravar o que toca'; };
    gravador.start(); q('#bc-gravar').textContent='⏹ Parar gravação'; q('#bc-gravando').textContent='gravando…'; };

  // desenho (pianola) + medidor
  const cv=q('#bc-roll'), g=cv.getContext('2d');
  const vu=q('#bc-vu'); const dadosVU=new Uint8Array(512);
  function desenhar(){
    requestAnimationFrame(desenhar);
    if(ANALISE){ ANALISE.getByteTimeDomainData(dadosVU); let m=0; for(const x of dadosVU) m=Math.max(m,Math.abs(x-128)); vu.style.width=Math.min(100,m/128*140)+'%'; }
    if(!raiz.classList.contains('active')&&raiz!==document) return;
    if(cv.width!==cv.clientWidth){ cv.width=cv.clientWidth; cv.height=170; }
    g.fillStyle=COR('--bg','#060a14'); g.fillRect(0,0,cv.width,cv.height);
    if(!TOC.rodando||!AC) { g.fillStyle=COR('--dim2','#5a6a8a'); g.font='12px Inter'; g.fillText('aperte ▶ Tocar (ou Ctrl+Enter)',12,22); return; }
    const agora=tempoParaCiclo(AC.currentTime), c0=Math.floor(agora), W=cv.width, H=cv.height;
    // grade dos tempos
    for(let k=0;k<=8;k++){ g.strokeStyle=k%4===0?COR('--line2','#25395c'):COR('--line','#13213a'); g.beginPath(); const x=k/8*W; g.moveTo(x,0); g.lineTo(x,H); g.stroke(); }
    const evs=TOC.historico.filter(ev=>ev.e>c0&&ev.b<c0+2);
    const linhas={}; let nl=0; const chave=ev=>ev.v.note!=null?'n'+Math.round(ev.v.note):'s'+(ev.v.s||'');
    const notas=evs.filter(ev=>ev.v.note!=null).map(ev=>ev.v.note); const nmin=Math.min(...notas,60), nmax=Math.max(...notas,60);
    const sons=[...new Set(evs.filter(ev=>ev.v.note==null).map(ev=>ev.v.s))];
    evs.forEach(ev=>{ const x=(ev.b-c0)/2*W, w=Math.max(3,(ev.e-ev.b)/2*W-2); let y, h;
      if(ev.v.note!=null){ y=H*0.45+ (1-(ev.v.note-nmin)/Math.max(1,nmax-nmin))*H*0.5-6; h=7; } else { const i=sons.indexOf(ev.v.s); h=Math.max(5,H*0.42/Math.max(1,sons.length)-3); y=4+i*(h+3); }
      const ativo=ev.b<=agora&&agora<ev.e; g.fillStyle=ativo?COR('--amber','#f0c04a'):(ev.v.note!=null?COR('--cyan','#5CE1E6'):COR('--blue','#2FA9FF')); g.fillRect(x,y,w,h); });
    g.fillStyle=COR('--dim','#7d8aa5'); g.font='10px JetBrains Mono'; sons.forEach((s_,i)=>{ const h=Math.max(5,H*0.42/Math.max(1,sons.length)-3); g.fillText(s_,4,4+i*(h+3)+h-1); });
    const xa=(agora-c0)/2*W; g.strokeStyle=COR('--amber','#f0c04a'); g.lineWidth=2; g.beginPath(); g.moveTo(xa,0); g.lineTo(xa,H); g.stroke(); g.lineWidth=1;
    q('#bc-info').textContent=`ciclo ${c0+1} · ${Math.round(TOC.cps*240)} BPM (4 tempos por ciclo) · o desenho mostra 2 ciclos`;
  }
  desenhar();

  /* ---------------- DJ ---------------- */
  let djPronto=false; const DECKS={};
  async function iniciarDJ(){ if(djPronto) return; djPronto=true; audio();
    let musicas=[]; try{ const b=await API.get('/api/biblioteca'); musicas=(b.sons||[]).filter(x=>x.url);
      musicas.sort((x,y)=>(/musi|master/i.test(y.tipo||'')?1:0)-(/musi|master/i.test(x.tipo||'')?1:0)); musicas=musicas.slice(0,200); }catch(_){}
    ['A','B'].forEach(id=>{ const D=criarDeck(id); DECKS[id]=D; const box=q(`[data-deck="${id}"]`); const b=sel=>box.querySelector(sel);
      b('[data-musica]').innerHTML='<option value="">— escolha uma música da Biblioteca —</option>'+musicas.map(m=>`<option value="${m.url}">${(m.nome||m.url).replace(/^Musica: /,'').slice(0,60)}</option>`).join('');
      async function carregar(arrayBuf,nome){ b('[data-nome]').textContent='carregando '+nome+'…';
        try{ D.pause(); D.buf=await AC.decodeAudioData(arrayBuf); D.pos=0; D.cue=0; D.loop=null; D.nome=nome; D.bpm=detectarBPM(D.buf); D.pk=null;
          b('[data-bpm]').textContent=D.bpm+' BPM'; b('[data-nome]').textContent=nome+' · '+fmtT(D.buf.duration); }
        catch(e){ b('[data-nome]').textContent='não consegui abrir: '+e.message; } }
      b('[data-musica]').onchange=async e=>{ const u=e.target.value; if(!u) return; const r=await fetch(u); carregar(await r.arrayBuffer(),e.target.selectedOptions[0].textContent); };
      b('[data-arquivo]').onchange=async e=>{ const f=e.target.files[0]; if(f) carregar(await f.arrayBuffer(),f.name); };
      b('[data-play]').onclick=()=>{ if(D.tocando){ D.pause(); b('[data-play]').textContent='▶'; } else { D.play(); b('[data-play]').textContent='⏸'; } };
      b('[data-bpm]').title='clique para corrigir o BPM (às vezes a medida pega o dobro ou a metade)'; b('[data-bpm]').style.cursor='pointer';
      b('[data-bpm]').onclick=async()=>{ if(!D.buf) return; const v=parseFloat(await window.ORFEUDialog.prompt('BPM desta música (medido: '+D.bpm+'). Dica: o dobro é '+(D.bpm*2)+', a metade é '+(D.bpm/2),D.bpm));
        if(v>30&&v<300){ D.bpm=v; b('[data-bpm]').textContent=(v*D.rate).toFixed(1)+' BPM'; } };
      b('[data-cue]').onclick=()=>{ D.cue=D.posAtual(); toast('Deck '+id+': cue em '+fmtT(D.cue)); };
      b('[data-volta]').onclick=()=>D.irPara(D.cue);
      b('[data-sync]').onclick=()=>{ const O=DECKS[id==='A'?'B':'A']; if(!O.bpm||!D.bpm) return toast('carregue músicas nos dois decks');
        const alvo=O.bpm*O.rate; const r=alvo/D.bpm; D.setRate(r); b('[data-pitch]').value=((r-1)*100).toFixed(1); b('[data-pitchv]').textContent=((r-1)*100).toFixed(1)+'%';
        b('[data-bpm]').textContent=(D.bpm*r).toFixed(1)+' BPM'; };
      box.querySelectorAll('[data-nudge]').forEach(n_=>n_.onclick=()=>{ D.irPara(D.posAtual()+(+n_.dataset.nudge)*0.02); });
      box.querySelectorAll('[data-loop]').forEach(l=>l.onclick=()=>{ D.setLoop(+l.dataset.loop); box.querySelectorAll('[data-loop]').forEach(x=>x.classList.toggle('pri',x===l&&+l.dataset.loop>0)); });
      b('[data-pitch]').oninput=e=>{ const r=1+(+e.target.value)/100; D.setRate(r); b('[data-pitchv]').textContent=(+e.target.value).toFixed(1)+'%'; if(D.bpm) b('[data-bpm]').textContent=(D.bpm*r).toFixed(1)+' BPM'; };
      box.querySelectorAll('[data-eq]').forEach(r=>r.oninput=()=>{ D[r.dataset.eq].gain.value=+r.value; });
      box.querySelectorAll('[data-kill]').forEach(k=>k.onclick=()=>{ const f=D[k.dataset.kill], r=box.querySelector(`[data-eq="${k.dataset.kill}"]`);
        const morto=f.gain.value<=-29; f.gain.value=morto?0:-30; r.value=f.gain.value; k.classList.toggle('pri',!morto); });
      b('[data-filtro]').oninput=e=>D.setFiltro(+e.target.value);
      b('[data-eco]').oninput=e=>{ D.eco.gain.value=+e.target.value; if(D.bpm) DLY.delayTime.value=Math.min(1.9,60/(D.bpm*D.rate)*0.75); };
      b('[data-vol]').oninput=e=>{ D.vol.gain.value=+e.target.value; };
      const cvs=b('[data-onda]'); cvs.onclick=e=>{ if(!D.buf) return; const r=cvs.getBoundingClientRect(); D.irPara((e.clientX-r.left)/r.width*D.buf.duration); };
    });
    const xf=q('#dj-xf'); const aplicaXF=()=>{ const x=+xf.value, curva=q('#dj-curva').value;
      let a,b; if(curva==='corte'){ a=x<0.95?1:0; b=x>0.05?1:0; } else { a=Math.cos(x*Math.PI/2); b=Math.cos((1-x)*Math.PI/2); }
      DECKS.A.xf.gain.value=a; DECKS.B.xf.gain.value=b; };
    xf.oninput=aplicaXF; q('#dj-curva').onchange=aplicaXF; aplicaXF();
    // desenho das ondas
    (function ondas(){ requestAnimationFrame(ondas); if(!raiz.classList.contains('active')) return;
      ['A','B'].forEach(id=>{ const D=DECKS[id], box=q(`[data-deck="${id}"]`), cvs=box.querySelector('[data-onda]'), g2=cvs.getContext('2d');
        if(cvs.width!==cvs.clientWidth){ cvs.width=cvs.clientWidth; cvs.height=70; D.pk=null; }
        g2.fillStyle=COR('--bg','#060a14'); g2.fillRect(0,0,cvs.width,cvs.height); if(!D.buf) return;
        if(!D.pk) D.pk=picos(D.buf,cvs.width); const pos=D.posAtual(), xp=pos/D.buf.duration*cvs.width;
        for(let i=0;i<cvs.width;i++){ const h=D.pk[i]*cvs.height*0.9; g2.fillStyle=i<xp?COR('--dim2','#2f6fb0'):COR('--cyan','#5CE1E6'); g2.fillRect(i,(cvs.height-h)/2,1,h); }
        if(D.loop){ g2.fillStyle='rgba(224,200,145,.25)'; g2.fillRect(D.loop.ini/D.buf.duration*cvs.width,0,(D.loop.fim-D.loop.ini)/D.buf.duration*cvs.width,cvs.height); }
        g2.fillStyle=COR('--red','#ff5c6a'); g2.fillRect(D.cue/D.buf.duration*cvs.width,0,2,cvs.height);
        g2.fillStyle=COR('--amber','#f0c04a'); g2.fillRect(xp,0,2,cvs.height);
        box.querySelector('[data-tempo]').textContent=fmtT(pos)+' / '+fmtT(D.buf.duration); }); })();
    montarSequenciador(); montarPads();
    // partes que ligam/desligam + tamanho dos decks (fica salvo)
    let pref={}; try{ pref=JSON.parse(localStorage.getItem('orfeu_dj_partes')||'{}'); }catch(_){}
    const salvaPref=()=>{ try{ localStorage.setItem('orfeu_dj_partes',JSON.stringify(pref)); }catch(_){} };
    const aplica=()=>{ qa('[data-parte]').forEach(b=>{ const on=pref[b.dataset.parte]!==false; b.classList.toggle('pri',on);
        const bl=q(`[data-bloco="${b.dataset.parte}"]`); if(bl) bl.style.display=on?'':'none'; });
      q('#bc-dj').dataset.tam=pref.tam||'completo'; q('#dj-tamanho').value=pref.tam||'completo'; Object.values(DECKS).forEach(D=>D.pk=null); };
    qa('[data-parte]').forEach(b=>b.onclick=()=>{ pref[b.dataset.parte]=pref[b.dataset.parte]===false; salvaPref(); aplica(); });
    q('#dj-tamanho').onchange=e=>{ pref.tam=e.target.value; salvaPref(); aplica(); };
    aplica();
  }

  // sequenciador de 16 passos
  const LINHAS_SEQ=['bd','sd','cp','hh','oh','rim','cb','lt'];
  const grade=LINHAS_SEQ.map((_,i)=>Array.from({length:16},(_,k)=>(i===0&&k%4===0)||(i===1&&k%8===4)||(i===3&&k%2===0)));
  let seqTimer=null, passo=0, proxT=0;
  function bancoAtual(){ const v=q('#dj-banco').value; return v==='boca'?'':v; }
  function somDaLinha(nome){ if(q('#dj-banco').value==='boca') return ({bd:'bx',sd:'ts',cp:'ts',hh:'tk',oh:'ts',rim:'tk',cb:'tk',lt:'bx'})[nome]||nome; return nome; }
  function montarSequenciador(){ const box=q('#dj-seq');
    box.innerHTML=LINHAS_SEQ.map((nm,i)=>`<div class="nm">${nm} · ${NOMES_BATERIA[nm]}</div>`+grade[i].map((on,k)=>`<div class="dj-passo ${k%4===0?'b4':''} ${on?'on':''}" data-l="${i}" data-k="${k}"></div>`).join('')).join('');
    box.querySelectorAll('.dj-passo').forEach(p=>p.onclick=()=>{ const i=+p.dataset.l,k=+p.dataset.k; grade[i][k]=!grade[i][k]; p.classList.toggle('on',grade[i][k]); });
    q('#dj-seqplay').onclick=()=>{ if(seqTimer){ clearInterval(seqTimer); seqTimer=null; q('#dj-seqplay').textContent='▶'; return; }
      audio(); if(AC.state==='suspended') AC.resume(); passo=0; proxT=AC.currentTime+0.05; q('#dj-seqplay').textContent='⏸';
      seqTimer=setInterval(()=>{ const bpmV=Math.max(40,Math.min(220,+q('#dj-bpm').value||120)), dt=60/bpmV/4;
        while(proxT<AC.currentTime+0.12){ const k=passo%16; LINHAS_SEQ.forEach((nm,i)=>{ if(grade[i][k]) tocarEvento({s:somDaLinha(nm),bank:bancoAtual(),gain:nm==='hh'?0.5:0.9},proxT,dt); });
          const kk=k, quando=(proxT-AC.currentTime)*1000; setTimeout(()=>{ box.querySelectorAll('.dj-passo').forEach(p=>p.classList.toggle('agora',+p.dataset.k===kk)); },Math.max(0,quando));
          proxT+=dt; passo++; } },25); };
    q('#dj-seqmidi').onclick=()=>{ const bpmV=+q('#dj-bpm').value||120, evs=[];
      LINHAS_SEQ.forEach((nm,i)=>grade[i].forEach((on,k)=>{ if(on) evs.push({b:k/16,e:(k+1)/16,v:{s:nm,gain:nm==='hh'?0.5:0.9}}); }));
      if(!evs.length) return toast('ligue alguns passos antes');
      baixar(midiDeEventos(evs,bpmV/240,1),'orfeu_batida_'+bpmV+'bpm.mid'); toast('MIDI da batida salvo em Downloads'); };
    q('#dj-seqlimpa').onclick=()=>{ grade.forEach(l=>l.fill(false)); box.querySelectorAll('.dj-passo').forEach(p=>p.classList.remove('on')); };
    q('#dj-seqcod').onclick=()=>{ const bpmV=+q('#dj-bpm').value||120, bk=bancoAtual();
      const camadas=LINHAS_SEQ.map((nm,i)=>grade[i].some(Boolean)?`  s("${grade[i].map(on=>on?somDaLinha(nm):'~').join(' ')}")${bk?`.bank("${bk}")`:''}${nm==='hh'?'.gain(0.5)':''}`:null).filter(Boolean);
      txt.value=`bpm(${bpmV})\n// batida feita no sequenciador: cada linha tem 16 passos ("~" = vazio)\nstack(\n${camadas.join(',\n')}\n)`;
      qa('[data-bcaba]')[0].click(); rodar(); };
  }
  function montarPads(){ const box=q('#dj-pads'); const PADS=['bd','sd','hh','oh','cp','rim','cb','cr'];
    box.innerHTML=PADS.map((p,i)=>`<button class="dj-pad" data-pad="${p}">${i+1}<small>${p} · ${NOMES_BATERIA[p]}</small></button>`).join('');
    const bater=p=>{ audio(); if(AC.state==='suspended') AC.resume(); tocarEvento({s:somDaLinha(p),bank:bancoAtual()},AC.currentTime+0.005,0.3);
      const b=box.querySelector(`[data-pad="${p}"]`); b.classList.add('on'); setTimeout(()=>b.classList.remove('on'),120); };
    box.querySelectorAll('[data-pad]').forEach(b=>b.onpointerdown=()=>bater(b.dataset.pad));
    document.addEventListener('keydown',e=>{ if(!raiz.classList.contains('active')||q('#bc-dj').style.display==='none') return; if(/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
      const i=+e.key; if(i>=1&&i<=8) bater(PADS[i-1]); });
  }
}

window.BANCADA_CODIGO={icon:'💻',nome:'Código & DJ',render,init};
// para testes: a mesma máquina, fora da tela
window.__BANCADA={avaliar,mini,Pat,s,note,n,stack,TOC,detectarBPM,LICOES,midiDeEventos};
})();
