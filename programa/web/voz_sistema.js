'use strict';
const $=id=>document.getElementById(id);
let current='',pending,ready=false;
function show(text,failed=false){$('status').textContent=text;$('status').dataset.failed=String(failed)}
function discard(){const audio=$('sound');audio.pause();audio.removeAttribute('src');audio.load();$('download').removeAttribute('href');if(current)URL.revokeObjectURL(current);current='';$('preview').hidden=true}
async function start(){
 try{
  const r=await fetch('/api/voz_sistema/catalogo',{cache:'no-store'});const d=await r.json();
  if(!r.ok||!d.voz_sistema){$('voice').options[0].textContent='Sem voz compatível';show(d.erro||'Instale uma voz PT-BR do Windows para continuar.',true);return}
  $('voice').replaceChildren(...d.vozes.map(v=>new Option(v.nome+' — '+v.idioma,v.id)));
  $('voice').disabled=false;ready=true;$('generate').disabled=false;show('Pronto. Selecione uma voz e confirme a síntese.');
 }catch{show('A conexão com o ORFEU local não está disponível.',true)}
}
$('voice-form').onsubmit=async e=>{
 e.preventDefault();if(!ready||pending||!$('consent').checked)return;discard();$('generate').disabled=true;show('Gerando no Windows…');
 const controller=new AbortController();pending=controller;
 const selection=$('voice').value,text=$('line').value;
 try{
  const r=await fetch('/api/voz_sistema/sintetizar',{method:'POST',headers:{'Content-Type':'application/json','X-Orfeu-Voz-Sistema':'1'},body:JSON.stringify({voz:selection,texto:text,confirmado:true}),signal:controller.signal,cache:'no-store'});
  if(!r.ok){const j=await r.json();throw new Error(j.erro||'Não foi possível sintetizar.')};
  if(!r.headers.get('content-type')?.startsWith('audio/wav'))throw new Error('O ORFEU não retornou um arquivo WAV.');
  current=URL.createObjectURL(await r.blob());$('sound').src=current;$('download').href=current;$('download').download='orfeu-'+selection+'.wav';$('preview').hidden=false;
  show('Fala sintética pronta. Ouça a prévia ou baixe o WAV.');
 }catch(err){if(!controller.signal.aborted)show(err.message||'Não foi possível sintetizar.',true)}
 finally{pending=null;$('consent').checked=false;$('generate').disabled=!ready}
};
$('clear').onclick=()=>{discard();show('Prévia local removida.')};
addEventListener('pagehide',()=>{pending?.abort();discard()});
start();
