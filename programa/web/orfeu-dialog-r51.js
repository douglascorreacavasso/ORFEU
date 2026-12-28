(()=>{'use strict';
let active=null;const locks=new Set();
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e};
function focusable(d){return [...d.querySelectorAll('button:not([disabled]),input:not([disabled]),[tabindex="0"]')].filter(x=>x.getClientRects().length)}
function restoreFocus(old){if(old?.isConnected&&typeof old.focus==='function'){old.focus({preventScroll:true});return}const alt=document.querySelector('.screen.active button:not([disabled]),.screen.active input:not([disabled]),.navbtn.active');alt?.focus({preventScroll:true})}
function open(kind,message,opts={}){
 const refusal=kind==='prompt'?null:false;
 if(active||!document.body)return Promise.resolve(refusal);
 return new Promise(resolve=>{
  const prior=document.activeElement,d=node('dialog',undefined,'r51-dialog');d.id='orfeu-dialog-r51';
  d.setAttribute('aria-modal','true');d.setAttribute('aria-labelledby','r51-dialog-heading');d.setAttribute('aria-describedby','r51-dialog-message');
  d.dataset.tone=['error','success','warning'].includes(opts.tone)?opts.tone:'info';
  const head=node('header',undefined,'r51-dialog-head'),icon=node('span',d.dataset.tone==='error'?'!':d.dataset.tone==='success'?'✓':'i','r51-dialog-icon');icon.setAttribute('aria-hidden','true');
  const heading=node('h2',opts.title||(kind==='confirm'?'Confirmar ação':kind==='prompt'?'Informe o valor':'Aviso ORFEU'));heading.id='r51-dialog-heading';head.append(icon,heading);
  const body=node('div',undefined,'r51-dialog-body'),text=node('p',message);text.id='r51-dialog-message';body.append(text);
  let field=null;
  if(kind==='prompt'){const label=node('label',opts.label||'Valor','r51-dialog-label');label.htmlFor='r51-dialog-value';field=node('input');field.id='r51-dialog-value';field.type='text';field.maxLength=Number.isInteger(opts.maxLength)?Math.max(1,Math.min(500,opts.maxLength)):200;field.value=String(opts.value??'');label.append(field);body.append(label)}
  const foot=node('footer',undefined,'r51-dialog-actions'),back=node('button',kind==='notice'?'Fechar':(opts.cancelLabel||'Voltar'),'btn outline r51-dialog-back');back.type='button';foot.append(back);
  const ok=node('button',opts.confirmLabel||(kind==='notice'?'Entendi':'Confirmar'),'btn mint r51-dialog-ok');ok.type='button';foot.append(ok);d.append(head,body,foot);
  let settled=false,manual=false,scrim=null;const inerted=[];
  const finish=result=>{
   if(settled)return;settled=true;active=null;window.removeEventListener('popstate',onBack);window.removeEventListener('pagehide',onBack);
   try{if(d.open&&typeof d.close==='function')d.close()}catch(_){}
   d.remove();scrim?.remove();for(const el of inerted)if(el.isConnected)el.inert=false;
   restoreFocus(prior);resolve(result)
  };
  const onBack=()=>finish(refusal);
  active={kind,dialog:d,finish};document.body.append(d);
  d.addEventListener('cancel',e=>{e.preventDefault();finish(refusal)});
  d.addEventListener('close',()=>{if(!settled)finish(refusal)});
  d.addEventListener('keydown',e=>{
   if(e.key==='Escape'||(e.altKey&&e.key==='ArrowLeft')){e.preventDefault();finish(refusal);return}
   if(e.key==='Tab'){const f=focusable(d);if(!f.length){e.preventDefault();return}const i=f.indexOf(document.activeElement);if(e.shiftKey&&(i<=0)){e.preventDefault();f[f.length-1].focus()}else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}}
   if(e.key==='Enter'&&field&&document.activeElement===field){e.preventDefault();finish(field.value)}
  });
  back.onclick=()=>finish(kind==='notice'?true:refusal);ok.onclick=()=>finish(kind==='prompt'?field.value:true);
  d.addEventListener('pointerdown',e=>{if(e.target===d){const r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)finish(refusal)}});
  window.addEventListener('popstate',onBack);window.addEventListener('pagehide',onBack);
  try{if(typeof d.showModal!=='function')throw Error('dialog');d.showModal()}
  catch(_){
   manual=true;scrim=node('div',undefined,'r51-dialog-scrim');document.body.append(scrim);
   for(const el of [...document.body.children])if(el!==d&&el!==scrim&&el instanceof HTMLElement&&!el.inert){el.inert=true;inerted.push(el)}
   d.classList.add('r51-dialog-fallback');d.setAttribute('open','');scrim.onclick=()=>finish(refusal)
  }
  (field||back).focus({preventScroll:true});field?.select();
 });
}
function confirm(message,opts={}){return open('confirm',message,opts)}
function prompt(message,value='',opts={}){return open('prompt',message,{...opts,value})}
function notice(message,opts={}){return open('notice',message,opts)}
async function locked(key,fn){
 if(locks.has(key))return false;locks.add(key);try{return await fn()}finally{locks.delete(key)}
}
function isLocked(key){return locks.has(key)}
function cancel(){if(active)active.finish(active.kind==='prompt'?null:false)}
window.ORFEUDialog={confirm,prompt,notice,locked,isLocked,cancel,isOpen:()=>Boolean(active)};
})();
