/* =====================================================================
   ORFEU · EDITOR DE NÓS DO ORQUESTRADOR (01/12/2026)
   Substitui o "Fluxo visual" de enfeite (4 caixas fixas e um "+ nó" que não fazia nada).
   Cada nó é uma ação REAL do ORFEU (as mesmas rotas das telas): pegar música, gerar, limpar,
   masterizar, editar, separar faixas, MIDI, baixar. Liga-se a saída de um nó na entrada de outro;
   "Rodar fluxo" executa na ordem das ligações e mostra o resultado de cada nó com ▶.
   Escrito por conta (sem biblioteca de fora). O fluxo é guardado em JSON no formato nós + arestas,
   o mesmo jeito do grafo: {nos:[{id,tipo,params,x,y}], arestas:[{de,para}]}.
   ===================================================================== */
(function(){
'use strict';
const ACAB=['Masterizar (alto e limpo)','Vinil / analogico (quente)','Natural / caloroso','Digital / brilhante','Limpar ruido','Voz de radio (clara)'];
const TIPOS={
  biblioteca:{nome:'🎵 Música da Biblioteca',entra:false,campos:[['url','musica','']]},
  gerar:{nome:'✨ Gerar música',entra:false,campos:[['estilo','texto','pop animado, violão'],['letra','texto',''],['duracao','numero',60]]},
  limpar:{nome:'🧽 Limpar ruído',campos:[]},
  master:{nome:'🎚 Acabamento',campos:[['tipo','lista','Masterizar (alto e limpo)',ACAB]]},
  final_suave:{nome:'🌅 Final suave',campos:[['seg','numero',4]]},
  fade_out:{nome:'🔉 Fade out',campos:[['seg','numero',4]]},
  fade_in:{nome:'🔈 Fade in',campos:[['seg','numero',3]]},
  cortar:{nome:'✂ Cortar',campos:[['ini','numero',0],['fim','numero',30]]},
  velocidade:{nome:'⏩ Velocidade',campos:[['fator','numero',1.1]]},
  faixa:{nome:'🎚 Separar e pegar faixa',campos:[['faixa','lista','vocals',['vocals','drums','bass','guitar','piano','other']]]},
  midi:{nome:'🎼 MIDI da faixa',campos:[['tipo_faixa','lista','vocals',['vocals','bass','drums','other']]],sai:false},
  baixar:{nome:'⬇ Baixar o resultado',campos:[],sai:false},
};
const NOME_FAIXA={vocals:'voz',drums:'bateria',bass:'baixo',guitar:'guitarra',piano:'piano',other:'outros'};

function montar(raiz,{API,toast,tocar}){
  const CHAVE='orfeu_fluxo_nos';
  let F; try{ F=JSON.parse(localStorage.getItem(CHAVE)||'null'); }catch(_){ F=null; }
  if(!F||!F.nos) F={nos:[{id:'n1',tipo:'biblioteca',params:{url:''},x:20,y:30},{id:'n2',tipo:'limpar',params:{},x:250,y:30},
    {id:'n3',tipo:'master',params:{tipo:ACAB[0]},x:460,y:30},{id:'n4',tipo:'final_suave',params:{seg:4},x:670,y:30},{id:'n5',tipo:'baixar',params:{},x:880,y:30}],
    arestas:[{de:'n1',para:'n2'},{de:'n2',para:'n3'},{de:'n3',para:'n4'},{de:'n4',para:'n5'}]};
  let musicas=[], ligando=null, resultado={};
  const salvar=()=>{ try{ localStorage.setItem(CHAVE,JSON.stringify(F)); }catch(_){} };
  raiz.innerHTML=`
   <div class="row" style="gap:6px;flex-wrap:wrap;margin-bottom:8px">
     <select class="field" id="fx-tipo">${Object.entries(TIPOS).map(([k,t])=>`<option value="${k}">${t.nome}</option>`).join('')}</select>
     <button class="btn sm" id="fx-add">＋ nó</button><button class="btn pri sm" id="fx-rodar">▶ Rodar fluxo</button>
     <button class="btn sm" id="fx-json" title="baixa o fluxo em JSON (nós e ligações)">📤 JSON</button>
     <button class="btn sm" id="fx-limpar">🗑 Limpar tudo</button>
     <span class="lbl" id="fx-status">Arraste os nós. Para ligar: clique na bolinha da direita de um nó e depois na bolinha da esquerda de outro. Clique numa ligação para apagar.</span></div>
   <div id="fx-area" style="position:relative;height:330px;overflow:auto;border:1px solid var(--line);border-radius:10px;background:var(--bg2)">
     <svg id="fx-svg" style="position:absolute;left:0;top:0;width:1400px;height:600px"></svg><div id="fx-nos" style="position:relative;width:1400px;height:600px"></div></div>`;
  const area=raiz.querySelector('#fx-area'), svg=raiz.querySelector('#fx-svg'), boxNos=raiz.querySelector('#fx-nos'), st=raiz.querySelector('#fx-status');
  const porId=id=>F.nos.find(n=>n.id===id);
  function campoHTML(n,[k,tipo,pad,ops]){ const v=n.params[k]!=null?n.params[k]:pad;
    if(tipo==='musica') return `<select class="field" data-k="${k}" style="width:100%;font-size:11px"><option value="">(escolha)</option>${musicas.map(m=>`<option value="${m.url}" ${m.url===v?'selected':''}>${(m.nome||m.url).replace(/^Musica: /,'').slice(0,40)}</option>`).join('')}</select>`;
    if(tipo==='lista') return `<select class="field" data-k="${k}" style="width:100%;font-size:11px">${ops.map(o=>`<option value="${o}" ${o===v?'selected':''}>${NOME_FAIXA[o]||o}</option>`).join('')}</select>`;
    if(tipo==='numero') return `<label class="lbl" style="font-size:10px">${k} <input class="field" data-k="${k}" type="number" step="0.1" value="${v}" style="width:70px;font-size:11px"></label>`;
    return `<input class="field" data-k="${k}" placeholder="${k}" value="${String(v).replace(/"/g,'&quot;')}" style="width:100%;font-size:11px">`; }
  function desenhar(){
    boxNos.innerHTML=F.nos.map(n=>{ const t=TIPOS[n.tipo]; const r=resultado[n.id]||{};
      return `<div class="fx-no" data-id="${n.id}" style="position:absolute;left:${n.x}px;top:${n.y}px;width:190px;background:var(--panel);border:1px solid ${r.estado==='erro'?'var(--red)':(r.estado==='ok'?'var(--green)':'var(--line2)')};border-radius:9px;padding:7px 9px 9px;font-size:12px">
        <div data-arrasta style="cursor:move;font-weight:700;display:flex;gap:4px;align-items:center">${t.nome}<span style="margin-left:auto;cursor:pointer;color:var(--dim2)" data-del>✕</span></div>
        <div class="stack" style="gap:4px;margin-top:5px">${t.campos.map(c=>campoHTML(n,c)).join('')}</div>
        <div class="lbl" style="margin-top:5px;font-size:10.5px">${r.estado==='rodando'?'⏳ rodando…':(r.estado==='ok'?'✓ pronto':(r.estado==='erro'?'✗ '+(r.msg||'erro'):''))}
          ${r.url?`<span class="play" data-play="${r.url}" data-nm="${t.nome}" style="display:inline-flex;width:22px;height:22px;font-size:10px;margin-left:4px">▶</span>`:''}</div>
        ${t.entra===false?'':'<span data-porta="in" style="position:absolute;left:-7px;top:12px;width:13px;height:13px;border-radius:50%;background:var(--blue);cursor:pointer"></span>'}
        ${t.sai===false?'':'<span data-porta="out" style="position:absolute;right:-7px;top:12px;width:13px;height:13px;border-radius:50%;background:var(--cyan);cursor:pointer"></span>'}
      </div>`; }).join('');
    boxNos.querySelectorAll('.fx-no').forEach(d=>{ const n=porId(d.dataset.id);
      d.querySelector('[data-del]').onclick=()=>{ F.nos=F.nos.filter(x=>x!==n); F.arestas=F.arestas.filter(a=>a.de!==n.id&&a.para!==n.id); salvar(); desenhar(); };
      d.querySelectorAll('[data-k]').forEach(c=>c.onchange=()=>{ n.params[c.dataset.k]=c.type==='number'?+c.value:c.value; salvar(); });
      const out=d.querySelector('[data-porta="out"]'), inp=d.querySelector('[data-porta="in"]');
      if(out) out.onclick=e=>{ e.stopPropagation(); ligando=n.id; st.textContent='Agora clique na bolinha da ESQUERDA do nó que vai receber.'; };
      if(inp) inp.onclick=e=>{ e.stopPropagation(); if(!ligando||ligando===n.id) return;
        F.arestas=F.arestas.filter(a=>a.para!==n.id); F.arestas.push({de:ligando,para:n.id}); ligando=null; salvar(); desenhar(); st.textContent='Ligado.'; };
      const al=d.querySelector('[data-arrasta]'); al.onpointerdown=e=>{ if(e.target.dataset.del!==undefined) return; e.preventDefault();
        const x0=e.clientX, y0=e.clientY, nx=n.x, ny=n.y; al.setPointerCapture(e.pointerId);
        al.onpointermove=ev=>{ n.x=Math.max(0,nx+ev.clientX-x0); n.y=Math.max(0,ny+ev.clientY-y0); d.style.left=n.x+'px'; d.style.top=n.y+'px'; linhas(); };
        al.onpointerup=()=>{ al.onpointermove=null; salvar(); }; };
    });
    if(window.__ORFEU&&window.initPlayButtons) try{ window.initPlayButtons(boxNos); }catch(_){}
    boxNos.querySelectorAll('[data-play]').forEach(p=>p.onclick=()=>tocar(p.dataset.play,p.dataset.nm));
    linhas();
  }
  function linhas(){
    svg.innerHTML=F.arestas.map((a,i)=>{ const A=porId(a.de), B=porId(a.para); if(!A||!B) return '';
      const x1=A.x+190, y1=A.y+18, x2=B.x, y2=B.y+18, m=Math.max(40,(x2-x1)/2);
      return `<path data-ar="${i}" d="M${x1},${y1} C${x1+m},${y1} ${x2-m},${y2} ${x2},${y2}" stroke="var(--dim)" stroke-width="2.5" fill="none" style="cursor:pointer;pointer-events:stroke"/>`; }).join('');
    svg.querySelectorAll('[data-ar]').forEach(p=>p.onclick=()=>{ F.arestas.splice(+p.dataset.ar,1); salvar(); linhas(); });
  }
  raiz.querySelector('#fx-add').onclick=()=>{ const t=raiz.querySelector('#fx-tipo').value; const id='n'+Date.now().toString(36);
    const params={}; TIPOS[t].campos.forEach(([k,,pad])=>params[k]=pad);
    F.nos.push({id,tipo:t,params,x:20+area.scrollLeft+(F.nos.length%5)*40,y:180+area.scrollTop}); salvar(); desenhar(); };
  raiz.querySelector('#fx-limpar').onclick=async()=>{ if(!await window.ORFEUDialog.confirm('Apagar todos os nós deste fluxo?')) return; F={nos:[],arestas:[]}; resultado={}; salvar(); desenhar(); };
  raiz.querySelector('#fx-json').onclick=()=>{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([JSON.stringify(F,null,1)],{type:'application/json'}));
    a.download='orfeu_fluxo.json'; document.body.appendChild(a); a.click(); a.remove(); };

  async function executar(n,entrada){
    const p=n.params||{};
    const editar=async(op,params)=>(await API.post('/api/editar_musica',{url:entrada,op,params})).url;
    switch(n.tipo){
      case 'biblioteca': if(!p.url) throw new Error('escolha a música'); return p.url;
      case 'gerar': { const r=await API.post('/api/musica',{estilo:p.estilo||'pop',letra:p.letra||'',duracao:+p.duracao||60,versoes:1,instrumental:!p.letra});
        const u=(r.urls&&r.urls[0])||r.url; if(!u) throw new Error(r.erro||'o motor não devolveu áudio'); return u; }
      case 'limpar': return (await API.post('/api/melhorar',{url:entrada,tipo:'Limpar ruido'})).url;
      case 'master': return (await API.post('/api/melhorar',{url:entrada,tipo:p.tipo||ACAB[0]})).url;
      case 'final_suave': case 'fade_out': case 'fade_in': return editar(n.tipo,{seg:p.seg});
      case 'cortar': return editar('cortar',{ini:p.ini,fim:p.fim});
      case 'velocidade': return editar('velocidade',{fator:p.fator});
      case 'faixa': { const r=await API.post('/api/extrair_url',{url:entrada}); const f=(r.faixas||[]).find(x=>x.nome===p.faixa);
        if(!f) throw new Error('faixa '+(NOME_FAIXA[p.faixa]||p.faixa)+' não saiu'); return f.url; }
      case 'midi': { const r=await API.post('/api/midi_faixa',{url:entrada,nome:p.tipo_faixa}); const a=document.createElement('a'); a.href=r.url; a.download=r.url.split('/').pop();
        document.body.appendChild(a); a.click(); a.remove(); n.__msg=r.notas+' notas'; return null; }
      case 'baixar': { const a=document.createElement('a'); a.href=entrada; a.download=(entrada||'').split('/').pop(); document.body.appendChild(a); a.click(); a.remove(); return entrada; }
    }
    throw new Error('nó desconhecido');
  }
  raiz.querySelector('#fx-rodar').onclick=async()=>{
    // ordem das ligações (cada nó espera o que entra nele)
    const entra={}; F.arestas.forEach(a=>entra[a.para]=a.de);
    const feito=new Set(), ordem=[]; let mudou=true;
    while(mudou){ mudou=false; F.nos.forEach(n=>{ if(feito.has(n.id)) return; const de=entra[n.id];
      if(TIPOS[n.tipo].entra===false||(de&&feito.has(de))){ feito.add(n.id); ordem.push(n); mudou=true; } }); }
    const soltos=F.nos.filter(n=>!feito.has(n.id));
    resultado={}; soltos.forEach(n=>resultado[n.id]={estado:'erro',msg:'sem entrada ligada'}); desenhar();
    if(!ordem.length) return toast('Ponha um nó de começo (Biblioteca ou Gerar) e ligue os outros nele','err');
    const saida={};
    for(const n of ordem){ const de=entra[n.id];
      if(de&&(!saida[de])){ resultado[n.id]={estado:'erro',msg:'o nó de antes falhou'}; desenhar(); continue; }
      resultado[n.id]={estado:'rodando'}; desenhar(); st.textContent='Rodando: '+TIPOS[n.tipo].nome;
      try{ const u=await executar(n,de?saida[de]:null); saida[n.id]=u||saida[de]; resultado[n.id]={estado:'ok',url:u||null,msg:n.__msg}; }
      catch(e){ resultado[n.id]={estado:'erro',msg:(e.message||'erro').slice(0,60)}; }
      desenhar(); }
    const ok=Object.values(resultado).filter(r=>r.estado==='ok').length;
    st.textContent=`Fluxo terminado: ${ok} de ${F.nos.length} nós prontos. Cada passo também foi gravado no grafo do ORFEU.`;
    toast('Fluxo terminado: '+ok+' de '+F.nos.length+' nós','ok');
  };
  API.get('/api/biblioteca').then(b=>{ musicas=(b.sons||[]).filter(s=>s.url&&/musi|master/i.test(s.tipo||'')).slice(0,120); desenhar(); }).catch(()=>desenhar());
  desenhar();
}
window.FLUXO_NOS={montar,TIPOS};
})();
