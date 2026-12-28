(()=>{'use strict';
let mounted=false;
function install(wrapper){
 if(mounted)return;const api=window.pywebview?.api,h=document.querySelector('#sysmini');if(!h||h.querySelector('.window-controls'))return;
 mounted=true;document.documentElement.classList.add('orfeu-native-chrome');const send=x=>wrapper?window.chrome?.webview?.postMessage('orfeu:'+x):api.chrome_action(x);
 document.querySelectorAll('.brand img').forEach(img=>img.draggable=false);
 const box=document.createElement('div');box.className='window-controls';box.setAttribute('aria-label','Controles da janela nativa');
 for(const [id,text,label] of [['min','−','Minimizar'],['max','□','Maximizar ou restaurar'],['close','×','Fechar']]){const b=document.createElement('button');b.type='button';b.dataset.win=id;b.textContent=text;b.title=label;b.setAttribute('aria-label',label);b.onclick=()=>send(id);box.append(b)}h.append(box);
 const interactive='button,a,input,select,textarea,label,summary,details,progress,[role=button],[role=checkbox],[contenteditable=true],[aria-disabled=true],[data-no-window-drag],.nav,.window-controls,.r49-track-review,.r50-actions,#win-resize,dialog';
 function safeRegion(t){
  if(!(t instanceof Element)||t.closest(interactive)||document.querySelector('dialog[open],.r50-confirm'))return null;
  const region=t.closest('.topbar,.r5-libheader,.r5-mining-sticky');
  if(!region)return null;
  if(region.classList.contains('topbar')||t===region||t.closest('h1,h2,.r5-spacer'))return region;
  return null
 }
 document.addEventListener('pointerdown',e=>{
  if(e.button!==0||!e.isPrimary)return;
  const region=safeRegion(e.target);if(!region)return;e.preventDefault();
  if(wrapper){send('drag');return}
  const x=e.screenX,y=e.screenY,id=e.pointerId;let ended=false,start=null,last=null,busy=false,dragged=false;
  try{region.setPointerCapture(id)}catch(_){}
  const pump=async()=>{if(ended||busy||!start?.ok||start.maximized||!last)return;const d=last;last=null;
   if(!dragged&&Math.hypot(d.x-x,d.y-y)<4)return;dragged=true;busy=true;document.documentElement.classList.add('r52-window-moving');
   try{await api.chrome_move(Math.round(start.x+d.x-x),Math.round(start.y+d.y-y))}catch(_){}finally{busy=false;if(last&&!ended)pump()}
  };
  const move=k=>{if(k.pointerId!==id)return;last={x:k.screenX,y:k.screenY};pump()};
  const stop=k=>{if(k.pointerId!==id)return;ended=true;document.removeEventListener('pointermove',move);document.removeEventListener('pointerup',stop);document.removeEventListener('pointercancel',stop);document.documentElement.classList.remove('r52-window-moving');try{if(region.hasPointerCapture(id))region.releasePointerCapture(id)}catch(_){}};
  document.addEventListener('pointermove',move);document.addEventListener('pointerup',stop);document.addEventListener('pointercancel',stop);
  Promise.resolve(api.chrome_bounds()).then(v=>{start=v;pump()}).catch(()=>stop(e))
 });
 const resize=document.createElement('span');resize.id='win-resize';resize.setAttribute('aria-hidden','true');document.body.append(resize);resize.addEventListener('pointerdown',async e=>{if(e.button!==0)return;resize.setPointerCapture(e.pointerId);const x=e.screenX,y=e.screenY;let ended=false;const end=()=>{ended=true};resize.addEventListener('pointerup',end,{once:true});resize.addEventListener('pointercancel',end,{once:true});const r=wrapper?{ok:true,width:outerWidth,height:outerHeight}:await api.chrome_bounds();if(ended||!r.ok||r.maximized)return;let busy=false;const move=async k=>{if(ended||busy)return;const w=Math.max(940,Math.min(4096,Math.round(r.width+k.screenX-x))),h=Math.max(640,Math.min(2160,Math.round(r.height+k.screenY-y)));if(wrapper){send('resize:'+w+':'+h);return}busy=true;try{await api.chrome_resize(w,h)}finally{busy=false}};resize.addEventListener('pointermove',move);const stop=()=>resize.removeEventListener('pointermove',move);resize.addEventListener('pointerup',stop,{once:true});resize.addEventListener('pointercancel',stop,{once:true})});
}
if(window.ORFEUNativeWrapper===true){install(true);return}
async function ready(){try{const api=window.pywebview?.api;if(!api?.chrome_capabilities)return;const c=await api.chrome_capabilities();if(c.native&&c.frameless)install(false)}catch(_){}}
window.addEventListener('pywebviewready',ready);if(window.pywebview?.api)ready();
})();
