/* Estúdio: som das pistas ao vivo. Cada trecho toca do próprio arquivo, sem carregar a música inteira na memória.
   O resultado final sai do motor do programa (arranjo.py); aqui é a escuta, com os mesmos valores. */
(()=>{'use strict';
const ganho=db=>db<=-60?0:10**(db/20);
/* mesmas reflexões do motor (efeitos_arranjo.py) */
const REFLEXOS=[[19,.42,0],[31,.29,1],[47,.21,0],[73,.16,1],[109,.10,0],[151,.07,1],[211,.04,0]];
const EM_ESCUTA=['eq','compressor','reverb','delay','limiter'];
/* valor de uma curva no instante t (ms), reta entre os pontos, como no motor */
function valorEm(curva,ms,padrao){
  if(!curva?.length)return padrao;if(ms<=curva[0].ms)return curva[0].valor;
  for(let i=1;i<curva.length;i++)if(ms<=curva[i].ms){const a=curva[i-1],b=curva[i];return a.valor+(b.valor-a.valor)*(ms-a.ms)/(b.ms-a.ms)}
  return curva.at(-1).valor;
}
function criarSom(){
  let ctx=null,E=null,t0=0,base=0,tocando=false,vigia=0,nos=new Map(),mestre=null,laco=null,extra=null;const sons=new Map(),ouvintes=new Set();
  const fim=()=>Math.max(1,...E.clips.map(c=>c.inicio_ms+c.duracao_ms))/1000;
  const agora=()=>tocando?Math.min(fim(),base+Math.max(0,ctx.currentTime-t0)*vel()):base;
  /* karaokê: volume por grupo, velocidade e arquivos em outro tom, sem mexer na mixagem */
  const vel=()=>extra?.vel||1,fator=p=>extra?.fator?.[p.id]??1;
  const audivel=p=>!p.mudo&&(!E.pistas.some(x=>x.solo)||p.solo);
  function efeito(f){
    const p=f.params,ent=ctx.createGain(),sai=ctx.createGain(),n={ent,sai};
    if(f.tipo==='eq'){const b=ctx.createBiquadFilter();b.type='peaking';ent.connect(b).connect(sai);n.por=q=>{b.frequency.value=q.hz;b.gain.value=q.db;b.Q.value=q.q}}
    else if(f.tipo==='compressor'){const c=ctx.createDynamicsCompressor();c.knee.value=0;ent.connect(c).connect(sai);
      /* o compressor do navegador soma um ganho automático; desfaz para bater com o motor */
      n.por=q=>{c.threshold.value=q.threshold_db;c.ratio.value=q.ratio;c.attack.value=Math.min(1,q.attack_ms/1000);c.release.value=Math.min(1,q.release_ms/1000);const cheio=10**((q.threshold_db-q.threshold_db/q.ratio)/20);sai.gain.value=ganho(q.makeup_db)*Math.pow(cheio,.6)}}
    else if(f.tipo==='limiter'){const c=ctx.createDynamicsCompressor();c.knee.value=0;c.ratio.value=20;c.attack.value=.001;c.release.value=.05;ent.connect(c).connect(sai);n.por=q=>{c.threshold.value=q.ceiling_db;sai.gain.value=Math.pow(10**(-(q.ceiling_db-q.ceiling_db/20)/20),-.6)}}
    else{
      const seco=ctx.createGain(),molhado=ctx.createGain();ent.connect(seco).connect(sai);molhado.connect(sai);n.mistura=m=>{seco.gain.setTargetAtTime(1-m,ctx.currentTime,.02);molhado.gain.setTargetAtTime(m,ctx.currentTime,.02)};
      if(f.tipo==='delay'){const d=ctx.createDelay(1.1),r=ctx.createGain();ent.connect(d).connect(molhado);d.connect(r).connect(d);n.por=q=>{d.delayTime.value=q.ms/1000;r.gain.value=q.feedback;n.mistura(q.mix)}}
      else{const s=ctx.createChannelSplitter(2),tr=ctx.createChannelMerger(2);ent.connect(s);s.connect(tr,0,1);s.connect(tr,1,0);const ds=REFLEXOS.map(([ms,g,troca])=>{const d=ctx.createDelay(.3),v=ctx.createGain();v.gain.value=g;(troca?tr:ent).connect(d);d.connect(v).connect(molhado);return [d,ms]});n.por=q=>{for(const [d,ms] of ds)d.delayTime.value=ms*q.room/1000;n.mistura(q.mix)}}
    }
    n.por(p);return n;
  }
  function medidor(no){const s=ctx.createChannelSplitter(2),a=[0,1].map(i=>{const x=ctx.createAnalyser();x.fftSize=1024;s.connect(x,i);return x});no.connect(s);const b=new Float32Array(1024);return ()=>a.map(x=>{x.getFloatTimeDomainData(b);let m=0;for(const v of b){const w=Math.abs(v);if(w>m)m=w}return m>0?20*Math.log10(m):-100})}
  const ativos=x=>x.fx.filter(f=>f.ativo&&EM_ESCUTA.includes(f.tipo));
  const assinatura=x=>ativos(x).map(f=>f.tipo).join();
  function ligar(x,no){for(const e of no.fx||[]){e.ent.disconnect();e.sai.disconnect()}no.entrada.disconnect();no.fx=ativos(x).map(efeito);let u=no.entrada;for(const e of no.fx){u.connect(e.ent);u=e.sai}u.connect(no.vol);no.ass=assinatura(x)}
  /* arquivo mono sai nos dois lados com o mesmo volume, como no motor */
  const estereo=n=>{for(const k of ['entrada','vol']){n[k].channelCount=2;n[k].channelCountMode='explicit'}return n};
  function montar(){
    ctx??=new (window.AudioContext||window.webkitAudioContext)({latencyHint:'playback'});
    if(!mestre){mestre=estereo({entrada:ctx.createGain(),vol:ctx.createGain(),pan:ctx.createStereoPanner()});mestre.vol.connect(mestre.pan).connect(ctx.destination);mestre.nivel=medidor(mestre.pan);ligar(E.master,mestre)}
    for(const p of E.pistas)if(!nos.has(p.id)){const n=estereo({entrada:ctx.createGain(),vol:ctx.createGain(),pan:ctx.createStereoPanner()});n.vol.connect(n.pan).connect(mestre.entrada);n.nivel=medidor(n.pan);ligar(p,n);nos.set(p.id,n)}
    for(const [id,n] of nos)if(!E.pistas.some(p=>p.id===id)){n.pan.disconnect();nos.delete(id)}
  }
  function acertar(){
    const ms=agora()*1000,T=ctx.currentTime;
    for(const p of [...E.pistas,E.master]){const n=p===E.master?mestre:nos.get(p.id);if(!n)continue;if(n.ass!==assinatura(p))ligar(p,n);
      n.vol.gain.setTargetAtTime(p===E.master||audivel(p)?ganho(valorEm(p.automacao?.ganho_db,ms,p.ganho_db))*fator(p):0,T,.015);n.pan.pan.setTargetAtTime(valorEm(p.automacao?.balanco,ms,p.balanco),T,.015);
      ativos(p).forEach((f,i)=>{const e=n.fx[i],j=JSON.stringify(f.params);if(e.j!==j){e.por(f.params);e.j=j}if(f.tipo==='reverb'&&p.automacao?.reverb?.length)e.mistura(valorEm(p.automacao.reverb,ms,0))})}
  }
  /* trechos vizinhos do mesmo arquivo, sem mudança, tocam como um só: dividir não abre buraco na escuta */
  function blocos(){
    const r=[];for(const c of [...E.clips].sort((a,b)=>a.inicio_ms-b.inicio_ms)){const u=r.findLast(x=>x.pista===c.pista);
      if(u&&u.url===c.url&&Math.abs(u.fim-c.inicio_ms)<2&&Math.abs(u.recorte+u.fim-u.ini-c.recorte_ms)<2&&u.db===c.ganho_db){u.fim=c.inicio_ms+c.duracao_ms;continue}
      r.push({k:c.id,pista:c.pista,url:c.url,ini:c.inicio_ms,fim:c.inicio_ms+c.duracao_ms,recorte:c.recorte_ms,db:c.ganho_db})}
    return r;
  }
  function som(b){
    b={...b,url:extra?.mapa?.[b.url]||b.url};
    let s=sons.get(b.k);if(s&&(s.url!==b.url||s.pista!==b.pista)){s.a.pause();s.no.disconnect();sons.delete(b.k);s=null}
    if(!s){const a=new Audio(b.url);a.preload='auto';const no=ctx.createMediaElementSource(a),g=ctx.createGain();no.connect(g).connect(nos.get(b.pista).entrada);s={a,no:g,url:b.url,pista:b.pista};sons.set(b.k,s)}
    s.no.gain.value=ganho(b.db);return s;
  }
  function passo(){
    if(!tocando)return;let t=agora();
    if(laco&&t>=laco[1]){ir(laco[0]);return}
    if(t>=fim()){parar();base=0;avisa();return}
    acertar();const bs=blocos(),ms=t*1000,vivos=new Set();
    for(const b of bs){if(ms<b.ini-1500||ms>=b.fim)continue;vivos.add(b.k);const s=som(b),pos=(b.recorte+ms-b.ini)/1000;
      if(ms<b.ini){if(s.a.paused&&Math.abs(s.a.currentTime-b.recorte/1000)>.02)s.a.currentTime=b.recorte/1000;continue}
      if(s.a.paused){if(Math.abs(s.a.currentTime-pos)>.03)s.a.currentTime=pos;s.a.playbackRate=vel();s.a.play().catch(()=>{});s.visto=ctx.currentTime}
      else if(ctx.currentTime-(s.visto||0)>.6&&s.a.readyState>2){const d=s.a.currentTime-pos;s.a.playbackRate=vel()*(Math.abs(d)<.008?1:Math.abs(d)<.25?1-Math.sign(d)*Math.min(.02,Math.abs(d)):1);if(Math.abs(d)>=.25){s.a.currentTime=pos;s.visto=ctx.currentTime}}}
    for(const [k,s] of sons)if(!vivos.has(k)){s.a.pause();if(!bs.some(b=>b.k===k)){s.no.disconnect();s.a.removeAttribute('src');sons.delete(k)}}
    avisa();
  }
  const avisa=()=>{for(const f of ouvintes)f();dispatchEvent(new Event('orfeu:player-position'))};
  function parar(){if(tocando)base=agora();tocando=false;clearInterval(vigia);for(const s of sons.values())s.a.pause();avisa()}
  async function tocar(){if(!E?.clips.length||tocando)return;if(base>=fim()-.05)base=0;montar();await ctx.resume();t0=ctx.currentTime+.06;tocando=true;vigia=setInterval(passo,40);passo()}
  function ir(t){const on=tocando;t=Math.max(0,Math.min(fim(),t));for(const s of sons.values())s.a.pause();base=t;if(on)t0=ctx.currentTime+.03;avisa()}
  return {usar(e){if(E!==e){parar();for(const s of sons.values()){s.no.disconnect();s.a.removeAttribute('src')}sons.clear();for(const n of nos.values())n.pan.disconnect();nos.clear();if(mestre){mestre.pan.disconnect();mestre=null}base=0;laco=null;extra=null}E=e},
    tocar,parar,alternar:()=>tocando?parar():tocar(),ir,agora,fim:()=>E?.clips.length?fim():0,get tocando(){return tocando},
    niveis(){if(!tocando)return null;const r={master:mestre.nivel()};for(const [id,n] of nos)r[id]=n.nivel();return r},
    acertar(){if(ctx&&mestre){montar();acertar()}},ouvir:f=>{ouvintes.add(f);return ()=>ouvintes.delete(f)},ajustar(x){const t=agora();extra=x;base=t;if(tocando)t0=ctx.currentTime},repetir:x=>{laco=x},get laco(){return laco},soltar(){this.usar(null)}};
}
window.OFSom={criarSom,valorEm,EM_ESCUTA};
})();
