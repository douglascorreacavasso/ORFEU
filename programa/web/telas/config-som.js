/* Preferências que valem no programa inteiro: som (entrada, saída, volume, buffer), atalhos e dicas. Carrega antes das telas. */
(()=>{'use strict';
const ler=()=>{try{return JSON.parse(localStorage.getItem('of_config'))||{}}catch(_){return {}}};let G=ler();
const som=()=>({entrada:'',ganho:0,saida:'',volume:100,taxa:48000,buffer:256,...G.audio}),fator=()=>(som().volume/100)**2;
/* ---------- saída: todo motor de som do programa passa por aqui */
const AC=window.AudioContext,vivos=new Set(),midias=new Set(),alto=(o,id)=>o.setSinkId?.(id).catch(()=>{/* aparelho desligado: fica na saída padrão */});
if(AC){class Contexto extends AC{
  constructor(o={}){const s=som();super({sampleRate:s.taxa,...o,latencyHint:o.latencyHint==='playback'?Math.max(.12,s.buffer/s.taxa*2):s.buffer/s.taxa});const real=super.destination,g=super.createGain();g.gain.value=fator();g.connect(real);Object.defineProperty(this,'saidaGeral',{value:g});
    /* parece a saída de verdade para quem pergunta quantos canais existem */Object.defineProperty(g,'maxChannelCount',{get:()=>real.maxChannelCount});vivos.add(this);if(s.saida)alto(this,s.saida);this.addEventListener('statechange',()=>{if(this.state==='closed')vivos.delete(this)})}
  get destination(){return this.saidaGeral||super.destination}
  createMediaElementSource(e){e.semVolumeGeral=true;e.volume=e.volume;return super.createMediaElementSource(e)}}
  window.AudioContext=window.webkitAudioContext=Contexto}
const V=Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype,'volume'),pedido=new WeakMap();
const porVolume=e=>V.set.call(e,(pedido.get(e)??1)*(e.semVolumeGeral?1:fator()));
Object.defineProperty(HTMLMediaElement.prototype,'volume',{configurable:true,get(){return pedido.get(this)??V.get.call(this)},set(v){if(!(v>=0&&v<=1)){V.set.call(this,v);return}pedido.set(this,+v);porVolume(this)}});
const tocar=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){if(!this.srcObject&&!this.semVolumeGeral){midias.add(new WeakRef(this));porVolume(this);const s=som().saida;if((this.sinkId||'')!==s)alto(this,s)}return tocar.call(this)};
/* ---------- entrada: microfone e ganho escolhidos */
const M=navigator.mediaDevices,G0=M?.getUserMedia?.bind(M);
if(G0)M.getUserMedia=async c=>{const s=som();if(!c?.audio||c.semAjuste)return G0(c?{audio:c.audio,video:c.video}:c);
  const a=typeof c.audio==='object'?{...c.audio}:{};if(!a.deviceId&&s.entrada)a.deviceId={ideal:s.entrada};const f=await G0({...c,audio:a});if(!s.ganho)return f;
  const x=new AC(),e=x.createMediaStreamSource(f),g=x.createGain(),d=x.createMediaStreamDestination();g.gain.value=10**(s.ganho/20);e.connect(g).connect(d);const t=d.stream.getAudioTracks()[0],parar=t.stop.bind(t);t.stop=()=>{parar();f.getTracks().forEach(q=>q.stop());x.close().catch(()=>{})};for(const v of f.getVideoTracks())d.stream.addTrack(v);return d.stream};
/* cópia de cada gravação na pasta que a pessoa escolheu */
const NOMES={telaEstudio:'Estúdio',telaAudios:'Locução',telaDJ:'Set de DJ',telaBeat:'Beatbox',telaAsmr:'ASMR'};
async function gravacao(blob,nome){if(!G.pastas?.gravacoes||!blob.size)return;try{const c=new FormData();c.append('arquivo',blob,'gravacao.'+(/wav/.test(blob.type)?'wav':'webm'));c.append('nome',nome||'Gravação '+(NOMES[document.body.dataset.of]||''));await window.OF.pedir('config/gravacao',c)}catch(_){window.OF.avisar('A gravação ficou no projeto, mas não consegui copiar para a pasta de gravações.',true)}}
const MR=window.MediaRecorder;if(MR)window.MediaRecorder=class extends MR{constructor(...a){super(...a);const p=[];this.addEventListener('dataavailable',e=>e.data.size&&p.push(e.data));this.addEventListener('stop',()=>gravacao(new Blob(p,{type:this.mimeType||'audio/webm'})))}};

/* ---------- atalhos: a combinação nova vira a original que cada tela já entende */
const TODAS=['telaEstudio','telaAudios','telaDJ','telaBeat','telaAsmr'],bot=t=>[...document.querySelectorAll('.of-tela button')].find(b=>!b.disabled&&b.offsetParent&&t.test(b.textContent.trim()))?.click();
const CMD=[
 {id:'tocar',nome:'Reproduzir ou pausar',icone:'tocarPausar',onde:'Todas',telas:null,combo:'espaco'},
 {id:'salvar',nome:'Salvar',icone:'disquete',onde:'Todas',telas:TODAS,combo:'ctrl+s'},
 {id:'dividir',nome:'Dividir trecho',icone:'tesoura',onde:'Editor',telas:['telaEstudio','telaBeat','telaAsmr','telaDJ'],combo:'ctrl+d',faz:()=>document.body.dataset.of==='telaEstudio'?tecla('ctrl+x'):bot(/^Dividir/)},
 {id:'gravar-gesto',nome:'Gravar gesto',icone:'mic',onde:'ASMR',telas:['telaAsmr'],combo:'g',faz:()=>bot(/^(Gravar gesto|Gravar|Parar)/)},
 {id:'desfazer',nome:'Desfazer',icone:'desfaz',onde:'Todas',telas:null,combo:'ctrl+z'},
 {id:'refazer',nome:'Refazer',icone:'refaz',onde:'Todas',telas:null,combo:'ctrl+y'},
 {id:'apagar',nome:'Apagar o que está escolhido',icone:'lixo',onde:'Editor',telas:TODAS,combo:'delete'},
 {id:'copiar',nome:'Copiar trecho',icone:'duplicar',onde:'Estúdio',telas:['telaEstudio'],combo:'ctrl+c'},
 {id:'colar',nome:'Colar trecho',icone:'colar',onde:'Estúdio',telas:['telaEstudio'],combo:'ctrl+v'},
 {id:'pads',nome:'Pads da mesa ao vivo',icone:'botoes',onde:'DJ',telas:['telaDJ'],combo:'q',fixo:'Q W E R A S D F'},
 {id:'pontos',nome:'Ir a um ponto da música',icone:'botoes',onde:'DJ',telas:['telaDJ'],combo:'1',fixo:'1 a 8'},
 {id:'kit',nome:'Tocar um som do kit',icone:'botoes',onde:'Beatbox',telas:['telaBeat'],combo:'1',fixo:'1 a 9'}];
const comboDe=e=>{if(['Control','Shift','Alt','Meta','AltGraph','Dead'].includes(e.key))return '';let k=e.key.toLowerCase();if(k===' ')k='espaco';if(/\s/.test(k))return '';const letra=k.length===1&&k.toUpperCase()===k.toLowerCase();return (e.ctrlKey||e.metaKey?'ctrl+':'')+(e.altKey?'alt+':'')+(e.shiftKey&&!letra?'shift+':'')+k};
const combo=(c,A=G.atalhos)=>A?.[c.id]||c.combo,cruza=(a,b)=>!a.telas||!b.telas||a.telas.some(t=>b.telas.includes(t));
const conflito=(id,k,A)=>{const c=CMD.find(x=>x.id===id);return CMD.find(x=>x!==c&&cruza(x,c)&&(x.fixo?x.fixo.includes(' a ')?/^[1-9]$/.test(k)&&+k<=+x.fixo.at(-1):x.fixo.toLowerCase().split(' ').includes(k):combo(x,A)===k))};
function tecla(k,tipo='keydown',alvo=document.activeElement||document.body){const p=k.split('+');let t=p.pop();if(!t)t='+';const e=new KeyboardEvent(tipo,{key:t==='espaco'?' ':t==='delete'?'Delete':t,code:t==='espaco'?'Space':'',ctrlKey:p.includes('ctrl'),altKey:p.includes('alt'),shiftKey:p.includes('shift'),bubbles:true,cancelable:true});e.doOrfeu=true;return !alvo.dispatchEvent(e)}
for(const tipo of ['keydown','keyup'])addEventListener(tipo,e=>{
  if(e.doOrfeu||document.querySelector('dialog[open]'))return;const k=comboDe(e);if(!k)return;const t=document.body.dataset.of,vale=c=>!c.telas||c.telas.includes(t),texto=/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||e.target.isContentEditable;
  if(texto&&!/^(ctrl|alt)\+/.test(k))return;const c=CMD.find(c=>!c.fixo&&vale(c)&&combo(c)===k);
  if(c&&(c.faz||combo(c)!==c.combo)){if(texto&&['copiar','colar','desfazer','refazer','dividir'].includes(c.id))return;e.preventDefault();e.stopImmediatePropagation();if(e.repeat&&c.id!=='desfazer'&&c.id!=='refazer')return;if(c.faz){if(tipo==='keydown')c.faz()}else{if(c.id==='tocar')document.activeElement?.blur?.();tecla(c.combo,tipo,e.target.isConnected&&e.target.tagName!=='BUTTON'?e.target:document.body)}return}
  /* a combinação antiga de um comando que mudou deixa de valer */
  if(!c&&!texto&&CMD.some(c=>!c.fixo&&vale(c)&&c.combo===k&&combo(c)!==k)&&!CMD.some(c=>c.fixo&&vale(c)&&conflitoFixo(c,k))){e.preventDefault();e.stopImmediatePropagation()}
},true);
const conflitoFixo=(x,k)=>x.fixo.includes(' a ')?/^[1-9]$/.test(k)&&+k<=+x.fixo.at(-1):x.fixo.toLowerCase().split(' ').includes(k);
/* ---------- dicas ao passar o mouse e lápis */
addEventListener('pointerover',e=>{if(G.geral?.dicas!==false)return;for(let n=e.target;n?.getAttribute;n=n.parentElement)if(n.hasAttribute('title')){if(!n.hasAttribute('aria-label')&&!n.textContent.trim())n.setAttribute('aria-label',n.title);n.removeAttribute('title')}},true);
function valer(d){G=d;try{localStorage.setItem('of_config',JSON.stringify(d))}catch(_){}
  document.documentElement.classList.toggle('sem-lapis',d.geral?.lapis===false);document.documentElement.dataset.escala=(d.geral?.escala||100)/100;dispatchEvent(new Event('resize'));
  for(const c of vivos){c.saidaGeral.gain.setTargetAtTime(fator(),c.currentTime,.02);if((c.sinkId||'')!==som().saida)alto(c,som().saida)}
  for(const r of midias){const m=r.deref();if(!m){midias.delete(r);continue}porVolume(m);if((m.sinkId||'')!==som().saida)alto(m,som().saida)}}
document.documentElement.classList.toggle('sem-lapis',G.geral?.lapis===false);document.documentElement.dataset.escala=(G.geral?.escala||100)/100;
window.OFPref={get tudo(){return G},valer,som,fator,CMD,combo,comboDe,conflito,gravacao,Contexto:AC};
})();
