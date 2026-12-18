/* =====================================================================
   ORFEU · PASSO A PASSO EM BALÕES (01/12/2026, padrão do doug para todos os programas):
   em cada tela, balõezinhos numerados que APONTAM o controle certo e dizem "primeiro faça assim, depois assim".
   - Botão ❔ na barra de cima: mostra o passo a passo da tela aberta.
   - Na 1ª vez que cada tela abre, o passo a passo começa sozinho (dá para desligar no balão).
   - ◀ Voltar · Próximo ▶ · ✕ Fechar · setas do teclado e Esc também funcionam.
   - Se um controle não estiver visível naquela hora (ex.: aba fechada), o balão aparece no meio, sem seta.
   - O manual completo em texto: botão 📖 Manual no último balão (MANUAL_ORFEU.md).
   ===================================================================== */
(function(){
'use strict';
const T={
 inicio:[
  ['.navbtn[data-scr="inicio"]','Bem-vindo ao ORFEU','Este é o seu estúdio de música e voz. Cada botão desta barra abre uma tela. O ❔ lá em cima mostra este passo a passo em qualquer tela.'],
  ['[data-go="compositor"]','1º · Criar música','Comece por aqui: descreva a música e o ORFEU cria as versões, com capa.'],
  ['[data-go="voz"]','2º · Criar voz','Ler um texto em voz alta, clonar uma voz ou misturar vozes do catálogo.'],
  ['[data-go="lab"]','3º · Laboratório','Arrumar um áudio: efeitos, EQ, compressor, limpar ruído, afinar, trocar um trecho.'],
  ['#continuar','Continuar de onde parou','O último projeto aparece aqui para abrir direto.'],
  ['#btn-visual','Conforto para os olhos','No 🎨 você escolhe o visual suave (padrão), o neon ou texto maior.'],
 ],
 compositor:[
  ['#cmp-desc','1º · Diga o que quer','Escreva a música em palavras: estilo, clima, instrumentos. Ex.: "samba alegre com cavaquinho".'],
  ['#cmp-modo','2º · Simples ou Avançado','Em Simples, só a descrição. Clique em Avançado para colar a LETRA e mexer em duração, BPM, tom, idioma, versões, ousadia e fidelidade.'],
  ['#cmp-add-audio','Referência (opcional)','Mande um áudio para o ORFEU seguir o jeito dele.'],
  ['#cmp-gerar','3º · Criar','Clique aqui. A 1ª música do dia demora uns 2 minutos (o motor liga); as próximas são mais rápidas.'],
  ['#cmp-geradas','4º · Ouvir e ensinar','As versões aparecem aqui com capa. ▲/▼ ensinam o seu gosto ao ORFEU; ⋯ abre as ferramentas de edição.'],
  ['#cmp-grade','Comparar versões','▦ Grade de versões: cada pedido vira uma coluna, as versões lado a lado. Marque ⭐ na melhor.'],
 ],
 mixer:[
  ['#st-musica','1º · Escolha a música','Escolha uma música da Biblioteca.'],
  ['#st-separar','2º · Separe as faixas','O ORFEU separa voz, bateria, baixo, guitarra, piano e outros (10 s a 1 min).'],
  ['#st-faixas','3º · Misture','Em cada faixa: volume, pan, M (mudo), S (solo) e 🎼 MIDI (baixa as notas daquela faixa).'],
  ['#st-play','4º · Ouça','Toca todas as faixas juntas, do jeito que você misturou.'],
  ['#st-export','5º · Exporte','Salva a mistura como um arquivo novo.'],
 ],
 codigo:[
  ['[data-bcaba="cod"]','Duas bancadas','💻 Código: música escrita em código (estilo Strudel). 🎧 DJ: dois decks para mixar.'],
  ['#bc-licoes','1º · Comece pelas lições','Clique numa lição: o código aparece e já toca. Cada uma ensina uma coisa nova.'],
  ['#bc-texto','2º · Mude o código','Troque um som ou um número e aperte Ctrl+Enter para ouvir na hora. Ctrl+. para.'],
  ['#bc-tocar','Tocar / atualizar','O mesmo que Ctrl+Enter. 🎲 Surpresa monta uma música ao acaso; 🎼 MIDI baixa as notas.'],
  ['#bc-roll','O desenho','Cada som aparece no tempo; a linha amarela é o agora.'],
  ['.bc-sons','Sons disponíveis','Clique para ouvir cada som. Use os nomes no código: s("bd sd").'],
  ['[data-bcaba="dj"]','3º · Bancada DJ','Carregue uma música em cada deck, aperte SYNC, passe o crossfader. Tem pads (teclas 1 a 8) e sequenciador de 16 passos.'],
  ['#bc-gravar','Gravar','Grava tudo o que está tocando e salva em Downloads.'],
 ],
 lab:[
  ['#lab-drop','1º · Abra um áudio','Arraste o arquivo aqui, ou use 📚 Da Biblioteca.'],
  ['#lab-fx','2º · Efeitos rápidos','Marque os efeitos que quiser (reverb, eco, rádio...).'],
  ['[data-eqstage]','EQ visual','Arraste as bolinhas para cima (mais) ou para baixo (menos) em cada faixa de frequência.'],
  ['#lab-comp-on','Compressor','Ligue aqui e ajuste limiar, razão, ataque e soltura; o texto embaixo mostra os valores reais.'],
  ['#lab-limpa','Limpar','Tira ruído, chiado, estalos e eco da sala.'],
  ['#lab-processar','3º · Processar','Aplica tudo o que você marcou, na ordem: efeitos → limpeza → afinação → harmonia. O resultado toca sozinho.'],
  ['#lab-rp-ir','Trocar só um trecho','Escolha início e fim (segundos), diga o que entra e só aquele pedaço muda.'],
 ],
 voz:[
  ['#voz-tabs','Três jeitos','📝 Ler um texto · 🧬 Clonar uma voz · 🎙 Estúdio de Vozes (catálogo e misturas).'],
  ['#voz-texto','1º · Escreva o texto','O que a voz vai falar.'],
  ['#voz-vozes','2º · Escolha a voz','Clique numa voz; ajuste velocidade, tom, energia e volume embaixo.'],
  ['#voz-gerar','3º · Gerar','Cria o áudio falado e toca.'],
  ['[data-voztab="estudio"]','Estúdio de Vozes','Nesta aba: marque 1 voz do catálogo para falar, ou 2 a 3 para MISTURAR numa voz nova; depois 🗣 Falar.'],
 ],
 video:[
  ['#vid-fonte','1º · Escolha o áudio','A música ou fala que vira vídeo.'],
  ['#vid-modo','2º · Estilo do vídeo','Capa com onda, letra cantada etc.'],
  ['#vid-gerar','3º · Gerar','O vídeo vai para a fila; acompanhe no Orquestrador.'],
 ],
 biblioteca:[
  ['#lib-grade','Tudo o que você criou','Músicas, vozes e masters ficam aqui. Clique numa delas para abrir os detalhes: tocar, baixar, abrir no Estúdio e "🧠 Aprender deste áudio".'],
 ],
 motores:[
  ['#mot-lista','Motores','Quais motores estão instalados e funcionando.'],
  ['#mot-gpu','Seu computador','Placa de vídeo, memória e o que cabe rodar.'],
 ],
 orquestrador:[
  ['#orq-pedido','1º · Peça em português','Ex.: "faz um jingle de rádio masculino animado". O ORFEU monta o plano.'],
  ['#orq-montar','Montar plano','Mostra os passos que ele vai fazer.'],
  ['#orq-lote-sel','Lote','Ponha várias músicas e aplique limpar/acabamento em todas de uma vez.'],
  ['#orq-fluxo','2º · Fluxo de nós','Encadeie ações: escolha o tipo, ＋ nó, ligue a bolinha da direita de um na da esquerda do outro e ▶ Rodar fluxo.'],
  ['#orq-agendar','3º · Agendar','Roda o fluxo sozinho: agora, ao abrir o ORFEU, num horário ou todo dia. O resultado vai para Downloads\\ORFEU_AGENDA.'],
 ],
};
const CSS=`
#tr-fundo{position:fixed;inset:0;z-index:99990;background:rgba(10,12,16,.35);pointer-events:auto}
#tr-luz{position:fixed;z-index:99991;border:3px solid var(--amber,#e0c891);border-radius:10px;pointer-events:none;transition:all .25s}
#tr-balao{position:fixed;z-index:99992;max-width:330px;background:var(--panel,#252c34);color:var(--ink,#e4e8ee);border:1px solid var(--line2,#3f4956);
 border-radius:12px;padding:12px 14px;font:14px/1.45 Inter,system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.35)}
#tr-balao h4{margin:0 0 6px;font-size:15px} #tr-balao .tr-n{font-size:11px;color:var(--dim,#a6afbb);margin-bottom:4px}
#tr-balao .tr-b{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap;align-items:center}
#tr-balao button{font:inherit;font-size:13px;border:1px solid var(--line2,#3f4956);background:var(--panel2,#2a323b);color:var(--ink,#e4e8ee);border-radius:8px;padding:5px 10px;cursor:pointer}
#tr-balao button.pri{background:var(--blue,#8fb3d9);color:var(--bg,#1c2127);border-color:var(--blue,#8fb3d9)}
#tr-balao label{font-size:12px;color:var(--dim,#a6afbb);margin-left:auto}
#tr-seta{position:fixed;z-index:99993;width:0;height:0;border:9px solid transparent}
`;
let passos=[], i=0, tela='';
function visivel(el){ if(!el) return false; const r=el.getBoundingClientRect(); return r.width>0&&r.height>0&&getComputedStyle(el).visibility!=='hidden'; }
function fechar(){ ['tr-fundo','tr-luz','tr-balao','tr-seta'].forEach(id=>{ const e=document.getElementById(id); if(e) e.remove(); }); document.removeEventListener('keydown',tecla,true); }
function tecla(e){ if(e.key==='Escape'){ e.preventDefault(); fechar(); } else if(e.key==='ArrowRight'){ e.preventDefault(); ir(i+1); } else if(e.key==='ArrowLeft'){ e.preventDefault(); ir(i-1); } }
function ir(n){
  if(n<0) return; if(n>=passos.length){ fechar(); return; }
  i=n; const [sel,tit,txt]=passos[i];
  const raiz=document.getElementById('scr-'+tela)||document;
  let alvo=raiz.querySelector(sel)||document.querySelector(sel);
  if(alvo&&!visivel(alvo)) alvo=null;
  if(alvo) alvo.scrollIntoView({block:'center',behavior:'instant'});
  const luz=document.getElementById('tr-luz'), b=document.getElementById('tr-balao'), seta=document.getElementById('tr-seta');
  const ultimo=i===passos.length-1;
  b.innerHTML=`<div class="tr-n">Passo ${i+1} de ${passos.length}</div><h4>${tit}</h4><div>${txt}</div>
    <div class="tr-b"><button data-tr="v" ${i?'':'disabled'}>◀ Voltar</button><button class="pri" data-tr="p">${ultimo?'Pronto ✓':'Próximo ▶'}</button>
    ${ultimo?'<button data-tr="m">📖 Manual</button>':''}<button data-tr="f">✕</button>
    <label><input type="checkbox" data-tr="nao" ${window.ORFEUSessao.getVisual('orfeu_tour_off')==='1'?'checked':''}> não abrir sozinho</label></div>`;
  b.querySelector('[data-tr=v]').onclick=()=>ir(i-1); b.querySelector('[data-tr=p]').onclick=()=>ir(i+1); b.querySelector('[data-tr=f]').onclick=fechar;
  const m=b.querySelector('[data-tr=m]'); if(m) m.onclick=()=>{ fechar(); manual(); };
  b.querySelector('[data-tr=nao]').onchange=e=>{ window.ORFEUSessao.setVisual({orfeu_tour_off:e.target.checked?'1':'0'}); };
  const W=innerWidth, H=innerHeight, bw=Math.min(330,W-24);
  b.style.maxWidth=bw+'px';
  if(!alvo){ luz.style.display='none'; seta.style.display='none'; b.style.left=Math.max(12,(W-bw)/2)+'px'; b.style.top=Math.max(12,H/2-80)+'px'; return; }
  const r=alvo.getBoundingClientRect(); luz.style.display='block';
  Object.assign(luz.style,{left:(r.left-5)+'px',top:(r.top-5)+'px',width:(r.width+10)+'px',height:(r.height+10)+'px'});
  const bh=b.offsetHeight||140; let top, emBaixo;
  if(r.bottom+14+bh<H){ top=r.bottom+14; emBaixo=true; } else { top=Math.max(8,r.top-14-bh); emBaixo=false; }
  const left=Math.max(12,Math.min(W-bw-12,r.left+r.width/2-bw/2));
  b.style.left=left+'px'; b.style.top=top+'px';
  const cor=getComputedStyle(b).backgroundColor; const sx=Math.max(left+14,Math.min(left+bw-24,r.left+r.width/2-9));
  Object.assign(seta.style,{display:'block',left:sx+'px',top:(emBaixo?top-18:top+bh)+'px',borderBottomColor:emBaixo?cor:'transparent',borderTopColor:emBaixo?'transparent':cor});
}
function abrir(id){
  tela=id||window.telaAtualOrfeu||'inicio'; passos=T[tela]||[]; if(!passos.length) return;
  fechar();
  if(!document.getElementById('tr-css')){ const s=document.createElement('style'); s.id='tr-css'; s.textContent=CSS; document.head.appendChild(s); }
  ['tr-fundo','tr-luz','tr-balao','tr-seta'].forEach(idd=>{ const e=document.createElement('div'); e.id=idd; document.body.appendChild(e); });
  document.getElementById('tr-fundo').onclick=fechar;
  document.addEventListener('keydown',tecla,true);
  ir(0);
}
async function primeiraVez(id){ await window.ORFEUSessao.visualReady;
  if(window.telaAtualOrfeu!==id||window.ORFEUSessao.getVisual('orfeu_tour_off')==='1'||!T[id]?.length)return;
  const k='orfeu_tour_visto_'+id;if(window.ORFEUSessao.getVisual(k))return;
  setTimeout(()=>{if(window.telaAtualOrfeu!==id||window.ORFEUSessao.getVisual('orfeu_tour_off')==='1'||window.ORFEUSessao.getVisual(k))return;
   window.ORFEUSessao.setVisual({[k]:'1'});abrir(id)},700); }
function manual(){ window.open('/web/manual.html','_blank'); }
window.TOUR_ORFEU={abrir,primeiraVez,passos:T,manual};
})();
