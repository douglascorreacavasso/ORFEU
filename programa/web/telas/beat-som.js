/* Beatbox: achar os sons na gravação, tocar os padrões e misturar. A mesma lista de batidas serve para tocar e para o arquivo final. */
(()=>{'use strict';
const SR=48000,lim=(x,a,b)=>Math.max(a,Math.min(b,x));
const TIPOS={bumbo:['B','Bumbo','#2ef5a8'],chimbal:['Ts','Chimbal','#ffc93c'],caixa:['Pf','Caixa','#d57bff'],grave:['Br','Grave','#3fa9ff'],estalo:['K','Estalo','#ff8a5c'],prato:['Tsh','Prato','#5fe0ea'],voz:['Ah','Voz','#ff7fb4'],outro:['?','Som','#b9c7cc']};
const mono=b=>{const a=b.getChannelData(0);if(b.numberOfChannels<2)return a;const d=b.getChannelData(1),r=new Float32Array(a.length);for(let i=0;i<r.length;i++)r[i]=(a[i]+d[i])/2;return r};
/* FFT simples, real, tamanho potência de 2 */
const TAB={};function fft(x){const n=x.length,re=Float32Array.from(x),im=new Float32Array(n);const t=TAB[n]??=(()=>{const c=new Float32Array(n/2),s=new Float32Array(n/2);for(let i=0;i<n/2;i++){c[i]=Math.cos(2*Math.PI*i/n);s[i]=-Math.sin(2*Math.PI*i/n)}return {c,s}})();for(let i=1,j=0;i<n;i++){let b=n>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){const q=re[i];re[i]=re[j];re[j]=q}}for(let l=2;l<=n;l<<=1){const h=l>>1,p=n/l;for(let i=0;i<n;i+=l)for(let k=0;k<h;k++){const c=t.c[k*p],s=t.s[k*p],a=i+k,b=a+h,u=re[b]*c-im[b]*s,v=re[b]*s+im[b]*c;re[b]=re[a]-u;im[b]=im[a]-v;re[a]+=u;im[a]+=v}}const m=new Float32Array(n/2);for(let i=0;i<n/2;i++)m[i]=Math.hypot(re[i],im[i]);return m}
const HAN={};const janela=(x,i,n)=>{const w=HAN[n]??=Float32Array.from({length:n},(_,k)=>.5-.5*Math.cos(2*Math.PI*k/n)),r=new Float32Array(n);for(let k=0;k<n;k++)r[k]=(x[i+k]||0)*w[k];return r};
function espectro(b,w,a,de=0,ate=b.duration){/* imagem em escala de oitavas, 100 Hz a 16 kHz */
  const x=mono(b),n=2048,c=document.createElement('canvas');c.width=w;c.height=a;const g=c.getContext('2d'),im=g.createImageData(w,a),sr=b.sampleRate,L=Array.from({length:a+1},(_,y)=>100*160**(1-y/a)*n/sr);let mx=1e-6;const cols=[];
  for(let i=0;i<w;i++){const m=fft(janela(x,Math.round((de+(i+.5)/w*(ate-de))*sr)-n/2,n)),k=new Float32Array(a);for(let y=0;y<a;y++){const lo=L[y+1],hi=L[y];let v=0;if(hi-lo<1){const q=(lo+hi)/2,j=q|0;v=m[j]+(m[j+1]-m[j])*(q-j)}else for(let j=Math.floor(lo);j<=hi;j++)v=Math.max(v,m[j]);k[y]=v;if(v>mx)mx=v}cols.push(k)}
  const cor=[[3,2,16],[24,8,66],[76,14,120],[150,34,128],[222,70,80],[252,146,40],[252,246,150]];for(let i=0;i<w;i++)for(let y=0;y<a;y++){const v=lim((20*Math.log10(cols[i][y]/mx+1e-9)+66)/66,0,1)*5.999,j=v|0,f=v-j,p=(y*w+i)*4;for(let q=0;q<3;q++)im.data[p+q]=cor[j][q]*(1-f)+cor[j+1][q]*f;im.data[p+3]=255}g.putImageData(im,0,0);return c;
}
function classe(x,sr,de,ate){
  const i=Math.round(de*sr),n=4096;let soma=0,peso=0,alto=0,baixo=0;for(const d of [0,1024,2048]){const m=fft(janela(x,i+d,n));for(let k=2;k<n/2;k++){const f=k*sr/n,e=m[k]*m[k];peso+=e;soma+=e*Math.log2(f);if(f>3000)alto+=e;if(f<220)baixo+=e}}
  const f=2**(soma/Math.max(peso,1e-12)),E=(a,b)=>{let s=0;const p=Math.round(a*sr),q=Math.round(b*sr);for(let k=p;k<q;k++)s+=x[k]*x[k];return s/Math.max(1,q-p)},dur=ate-de,segura=E(de+dur*.45,de+dur*.75)/Math.max(1e-12,E(de,de+dur*.3));
  if(baixo/peso>.45||f<420)return dur>.3&&segura>.12?'grave':'bumbo';if(alto/peso>.6)return dur>.42&&segura>.06?'prato':'chimbal';if(dur>.35&&segura>.25)return 'voz';return 'caixa';
}
function detectar(b){
  const x=mono(b),sr=b.sampleRate,h=Math.round(sr*.004),n=Math.floor(x.length/h),e=new Float32Array(n);let mx=0;for(let i=0;i<n;i++){let s=0;for(let k=i*h;k<(i+1)*h;k++)s+=x[k]*x[k];e[i]=Math.sqrt(s/h);if(e[i]>mx)mx=e[i]}if(mx<.0015)return [];
  const v=e.map((_,i)=>{let m=0;for(let k=Math.max(0,i-5);k<=i;k++)m=Math.max(m,e[k]);return m});/* segura os vales dentro de um som grave */const ord=Float32Array.from(e).sort(),ruido=ord[Math.floor(n*.15)],alto=Math.max(mx*.09,ruido*4),bai=Math.max(mx*.012,ruido*1.9),r=[];let i=0;
  while(i<n){if(e[i]<alto){i++;continue}let a=i;while(a>0&&e[a-1]>bai&&i-a<12&&(!r.length||(a-1)*h/sr>r.at(-1).ate))a--;let z=i,pico=e[i],quieto=0,vale=e[i];while(z<n){z++;if(z>=n)break;if(v[z]>pico)pico=v[z];if(v[z]<vale)vale=v[z];if(v[z]<bai){if(++quieto>5)break}else quieto=0;if(z-i>25&&v[z]>alto&&vale<pico*.28&&v[z]>vale*3.2&&v[z]>v[Math.max(0,z-3)]*2)break}
    const de=Math.max(0,a*h/sr-.004),ate=Math.min(b.duration,(z-quieto-(quieto?5:0))*h/sr+.012);if(ate-de>.025)r.push({de,ate});i=z+1}
  return r.slice(0,64).map(q=>({...q,tipo:classe(x,sr,q.de,q.ate)}));
}
/* recorte pronto para tocar: tira o silêncio, suaviza as bordas e acerta o ganho */
function aparar(b,s){
  const sr=b.sampleRate,x=mono(b);let i=Math.round(s.de*sr),z=Math.min(b.length,Math.round(s.ate*sr));if(s.sil>0){let mx=0;for(let k=i;k<z;k++)mx=Math.max(mx,Math.abs(x[k]));const t=mx*10**((-62+44*s.sil)/20);let a=i,f=z-1;while(a<f&&Math.abs(x[a])<t)a++;while(f>a&&Math.abs(x[f])<t)f--;i=Math.max(i,a-Math.round(.0015*sr));z=Math.min(z,f+Math.round(.004*sr))}return {i,z:Math.max(i+64,z)};
}
function fazer(b,s){const {i,z}=aparar(b,s),n=z-i,r=new AudioBuffer({length:n,numberOfChannels:2,sampleRate:b.sampleRate}),g=10**((s.ganho||0)/20),fi=Math.max(24,Math.round((s.suave||0)*.02*b.sampleRate)),fo=Math.max(96,Math.round(n*.6*(s.suave||0)));for(let c=0;c<2;c++){const d=b.getChannelData(Math.min(c,b.numberOfChannels-1)).slice(i,z);for(let k=0;k<n;k++)d[k]*=g*Math.min(1,k/fi,(n-1-k)/fo);r.copyToChannel(d,c)}return r}
/* batidas de um padrão: início em tempos, na ordem */
const durPadrao=p=>p.passos*p.grade;
function batidasDe(p,swing=50){const r=[];for(const [k,l] of Object.entries(p.notas))for(const [i,n] of Object.entries(l)){const q=+i;if(q>=p.passos)continue;const b=q*p.grade+(q%2&&p.grade<=.5?(swing-50)/50*p.grade:0),v=Math.max(1,n.rep||1);for(let j=0;j<v;j++)r.push({b:b+j*p.grade/v,k,f:(n.f??.8)*(j?.82**j:1),ms:n.ms||0,passo:q})}return r.sort((x,y)=>x.b-y.b)}
const totalBlocos=S=>S.blocos.reduce((s,b)=>s+b.dur,0);
function batidasArranjo(S){const r=[];let t=0;for(const b of S.blocos){const p=S.padroes.find(x=>x.id===b.padrao);if(p){const d=durPadrao(p),l=batidasDe(p,S.swing);for(let v=0;v*d<b.dur-1e-6;v++)for(const n of l){const q=v*d+n.b;if(q<b.dur-1e-6&&!b.sem?.includes(n.k))r.push({...n,b:t+q})}}t+=b.dur}return r}
const emCurva=(p,x)=>window.OFDJSom.emCurva(p,x,'suave');
const AUTO={volume:['Volume',v=>v**1.5*1.3,.85],filtro:['Filtro',v=>200*(18000/200)**v,1],eco:['Eco',v=>v*.8,0]};
function saida(ctx,dest,S,arranjo){const vol=ctx.createGain(),f=ctx.createBiquadFilter(),e=ctx.createGain(),d=ctx.createDelay(3),r=ctx.createGain(),c=ctx.createDynamicsCompressor(),fim=ctx.createGain();f.type='lowpass';f.frequency.value=20000;f.Q.value=.7;e.gain.value=0;d.delayTime.value=Math.min(3,.75*60/S.bpm);r.gain.value=.45;c.threshold.value=-3;c.knee.value=0;c.ratio.value=20;c.attack.value=.002;c.release.value=.09;fim.gain.value=.82;vol.connect(f).connect(c).connect(fim).connect(dest);f.connect(e).connect(d).connect(r).connect(d);d.connect(c);const s={vol,f,e,fim,por:(b,t,ja)=>{for(const [k,p] of [['volume',vol.gain],['filtro',f.frequency],['eco',e.gain]]){const a=arranjo&&S.auto?.[k],v=a?.length?AUTO[k][1](emCurva(a,b)):k==='volume'?AUTO.volume[1](AUTO.volume[2]):k==='filtro'?20000:0;ja?p.setValueAtTime(v,t):p.linearRampToValueAtTime(v,t)}}};return s}
const audivel=(S,k)=>{const q=S.kit.find(x=>x.id===k);return q&&!q.mudo&&(!S.kit.some(x=>x.solo)||q.solo)};
function soltarNota(ctx,s,buf,n,t){const x=ctx.createBufferSource(),g=ctx.createGain();x.buffer=buf;g.gain.value=n.f**1.6*1.15;x.connect(g).connect(s.vol);x.start(Math.max(0,t));return x}
function criar(){/* tocador com agenda curta: mudanças na grade são ouvidas na volta seguinte */
  let ctx=null,s=null,rel=0,med=null;const o={tocando:false,b0:0,t0:0,ouv:new Set(),fontes:new Set()};
  o.ctx=()=>{if(!ctx){ctx=new AudioContext({sampleRate:SR,latencyHint:'interactive'});med=ctx.createAnalyser();med.fftSize=1024;med.connect(ctx.destination)}if(ctx.state==='suspended')ctx.resume();return ctx};
  o.ouvir=f=>{o.ouv.add(f);return()=>o.ouv.delete(f)};const avisa=()=>{for(const f of [...o.ouv])f()};
  o.pos=()=>{if(!o.tocando)return o.b0;let b=o.b0+(ctx.currentTime-o.t0)*o.bpm/60;return Math.max(o.b0,b)};
  o.dentro=()=>{const b=o.pos(),d=o.fonte?.dur();return o.tocando&&o.fonte.loop()&&d?b%d:Math.min(b,d||b)};
  /* fonte: {S,bufs,lista(),dur(),loop(),arranjo} */
  o.tocar=async(fonte,de=0,ate=0)=>{o.parar();o.ctx();await ctx.resume();o.fonte=fonte;const S=fonte.S();o.bpm=S.bpm;s=saida(ctx,med,S,fonte.arranjo);o.b0=de;o.t0=ctx.currentTime+.06;o.tocando=true;s.por(de,ctx.currentTime,true);let ag=de;
    const anda=()=>{if(!o.tocando)return;const S=fonte.S(),spb=60/o.bpm,b=o.pos(),ad=b+.14/spb,D=fonte.dur(),lp=fonte.loop(),l=fonte.lista();let fim=ate||(lp?Infinity:D);while(ag<Math.min(ad,fim)){const u=Math.min(ad,fim,ag+.5);if(lp&&D){const v=Math.floor(ag/D+1e-9),r0=ag-v*D,r1=Math.min(D,u-v*D);for(const n of l)if(n.b>=r0-1e-9&&n.b<r1-1e-9)nota(n,v*D+n.b);ag=v*D+r1}else{for(const n of l)if(n.b>=ag-1e-9&&n.b<u-1e-9)nota(n,n.b);ag=u}s.por(ag,o.t0+(ag-o.b0)*spb)}if(!lp&&b>=fim+.6||ate&&b>=ate){o.parar();return}rel=setTimeout(anda,25)};
    const nota=(n,b)=>{const S=fonte.S();if(!audivel(S,n.k))return;const f=fonte.bufs.get(n.k);if(!f)return;const x=soltarNota(ctx,s,f,n,o.t0+(b-o.b0)*60/o.bpm+n.ms/1000);o.fontes.add(x);x.onended=()=>o.fontes.delete(x)};anda();avisa();const q=()=>{if(!o.tocando)return;avisa();requestAnimationFrame(q)};requestAnimationFrame(q)};
  o.parar=()=>{clearTimeout(rel);if(!o.tocando)return;const p=o.dentro();o.tocando=false;o.b0=p;const v=s;v.fim.gain.setTargetAtTime(0,ctx.currentTime,.01);const l=[...o.fontes];o.fontes.clear();setTimeout(()=>{for(const x of l)try{x.stop()}catch(_){}v.fim.disconnect()},90);avisa()};
  o.uma=(buf,g=1)=>{o.ctx();o.calar();const x=ctx.createBufferSource(),v=ctx.createGain();x.buffer=buf;v.gain.value=g;x.connect(v).connect(med);x.start();o.solo=x;return x};o.calar=()=>{try{o.solo?.stop()}catch(_){}o.solo=null};
  o.nivel=()=>{if(!med)return -100;const b=new Float32Array(1024);med.getFloatTimeDomainData(b);let p=0;for(const v of b)p=Math.max(p,Math.abs(v));return p?20*Math.log10(p):-100};return o;
}
async function misturar(S,bufs,lista,durB,arranjo){const spb=60/S.bpm,n=Math.ceil((durB*spb+1.6)*SR),ctx=new OfflineAudioContext(2,n,SR),s=saida(ctx,ctx.destination,S,arranjo);s.por(0,0,true);if(arranjo)for(let b=.5;b<=durB;b+=.5)s.por(b,b*spb);for(const x of lista)if(audivel(S,x.k)&&bufs.get(x.k))soltarNota(ctx,s,bufs.get(x.k),x,x.b*spb+x.ms/1000);return ctx.startRendering()}
/* kit de exemplo: quatro sons de boca imitados por conta, para experimentar sem microfone */
function exemplo(){const T=4,b=new AudioBuffer({length:T*SR,numberOfChannels:1,sampleRate:SR}),x=b.getChannelData(0);let s=7;const r=()=>(s=(s*16807)%2147483647)/1073741823.5-1;
  const por=(t,d,f)=>{let m=0;const i=Math.round(t*SR),n=Math.round(d*SR),y=new Float32Array(n);for(let k=0;k<n;k++){y[k]=f(k/SR);m=Math.max(m,Math.abs(y[k]))}for(let k=0;k<n;k++)x[i+k]+=y[k]/m*.72*Math.min(1,(n-k)/900)};let p=0,q1=0,q2=0,ph=0,u=0;
  por(.2,.42,t=>{ph+=(58+130*Math.exp(-t*38))/SR;return Math.sin(2*Math.PI*ph)*Math.exp(-t*9)+(t<.012?r()*.5*(1-t/.012):0)});por(1.24,.24,t=>{const n=r(),h=n-p;p=n;return h*Math.exp(-t*24)*Math.min(1,t*900)});por(2.12,.4,t=>{const n=r(),w=2*Math.PI*1150/SR;q1+=w*(n-q1-.9*q2);q2+=w*q1;return (q1*1.1+n*.18)*Math.exp(-t*13)+Math.sin(2*Math.PI*205*t)*Math.exp(-t*24)*.5});ph=0;por(3.2,.62,t=>{ph+=(47+5*Math.sin(t*9))/SR;u=Math.sin(2*Math.PI*ph);return Math.tanh(u*3.2+Math.sin(4*Math.PI*ph)*.6)*(.6+.4*Math.abs(Math.sin(2*Math.PI*23*t)))*Math.min(1,t*60)*Math.exp(-Math.max(0,t-.28)*8)});for(let i=0;i<x.length;i++)x[i]+=r()*.0006;return b}
window.OFBeatSom={SR,TIPOS,AUTO,mono,fft,espectro,detectar,aparar,fazer,batidasDe,batidasArranjo,durPadrao,totalBlocos,criar,misturar,exemplo,emCurva,lim,audivel};
})();
