(()=>{'use strict';if(window.ORFEUNativeWrapper!==true)return;
const send=x=>window.chrome?.webview?.postMessage('orfeu:'+x),h=document.querySelector('#sysmini');if(!h||h.querySelector('.window-controls'))return;
const box=document.createElement('div');box.className='window-controls';
for(const [id,text,label] of [['min','−','Minimizar'],['max','□','Maximizar ou restaurar'],['close','×','Fechar']]){const b=document.createElement('button');b.type='button';b.dataset.win=id;b.textContent=text;b.title=label;b.setAttribute('aria-label',label);b.onclick=()=>send(id);box.append(b)}h.append(box);
const brand=document.querySelector('.brand');brand?.addEventListener('pointerdown',e=>{if(e.button===0)send('drag')});
const resize=document.createElement('span');resize.id='win-resize';resize.setAttribute('aria-hidden','true');document.body.append(resize);resize.addEventListener('pointerdown',e=>{if(e.button!==0)return;resize.setPointerCapture(e.pointerId);const x=e.screenX,y=e.screenY,w=outerWidth,h=outerHeight;const move=k=>send('resize:'+Math.round(w+k.screenX-x)+':'+Math.round(h+k.screenY-y));resize.addEventListener('pointermove',move);resize.addEventListener('pointerup',()=>resize.removeEventListener('pointermove',move),{once:true})});
})();
