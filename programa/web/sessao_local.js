/* Persistência entre portas da janela desktop. O estado salvo em disco vence somente
   após leitura bem-sucedida; nenhum conflito é sobrescrito silenciosamente. */
window.ORFEUSessao=(()=>{
'use strict';
const copy=x=>JSON.parse(JSON.stringify(x));
async function req(name,body){
 const options=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
 const r=await fetch('/api/sessao/'+name,options),d=await r.json();
 if(!r.ok){const e=Error(d.erro||('HTTP '+r.status));e.status=r.status;throw e}
 return d;
}
function draft(name,status){
 let revision=null,queue=Promise.resolve(),blocked=false,sequence=0;
 async function load(legacy){
  try{
   const doc=await req(name);revision=doc.revisao;
   if(doc.dados!==null){status('Rascunho recuperado do disco · revisão '+revision);return doc.dados}
   if(legacy!==null){save(legacy);return legacy}
   status('Rascunho novo · salvamento automático em disco');return null;
  }catch(e){status('Disco indisponível: '+e.message+'. Exporte seu trabalho antes de fechar.');return legacy}
 }
 function save(data){
  const snap=copy(data),serial=++sequence;
  if(revision===null||blocked){status('Não salvo em disco. Exporte antes de fechar e reabra para resolver o conflito.');return queue}
  status('Salvando em disco…');
  queue=queue.then(async()=>{
   if(blocked)return;
   try{const doc=await req(name,{revisao:revision,dados:snap});revision=doc.revisao;if(serial===sequence)status('Salvo em disco · revisão '+revision)}
   catch(e){if(e.status===409)blocked=true;status('Não salvo em disco: '+e.message+'. Exporte antes de fechar.')}
  });
  return queue;
 }
 return {load,save};
}
const prefix='orfeu_tour_visto_', keys=['orfeu_tema','orfeu_grande','orfeu_tour_off'];
let prefs={},prefsQueue=Promise.resolve(),prefsLoaded=false;
try{for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(keys.includes(k)||k.startsWith(prefix))prefs[k]=localStorage.getItem(k)}}catch(_){}
const visualReady=(async()=>{
 try{
  const doc=await req('visual'),legacy={...prefs};
  prefs={...legacy,...(doc.dados||{})};prefsLoaded=true;
  const missing=Object.fromEntries(Object.entries(legacy).filter(([k])=>!(k in (doc.dados||{}))));
  if(Object.keys(missing).length)await setVisual(missing);
 }catch(e){console.warn('ORFEU: preferências em disco indisponíveis',e)}
 return prefs;
})();
function setVisual(partial){
 Object.assign(prefs,partial);try{for(const [k,v] of Object.entries(partial))localStorage.setItem(k,v)}catch(_){}
 if(!prefsLoaded)return Promise.resolve(false);
 prefsQueue=prefsQueue.then(async()=>{
  try{await req('visual',{dados:partial});return true}
  catch(e){console.warn('ORFEU: preferência não salva em disco',e);return false}
 });
 return prefsQueue;
}
return {draft,visualReady,getVisual:key=>prefs[key],setVisual};
})();
