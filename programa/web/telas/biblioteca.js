/* Biblioteca: telas 01 a 11 e 40 do guia. Só trabalhos criados pelo ORFEU, vozes e instrumentos clonados. */
(()=>{'use strict';
const {h,ico,icoCoracao,tempo,pedir,outro,onda,capa,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra,botaoTocar}=window.OF;
const TIPOS={'Música':'nota','Propaganda':'mega','Set de DJ':'fone','ASMR':'ondas','Beatbox':'mic','Locução':'mic','Voz':'mic','Vídeo':'tela','Áudio':'ondas','Projeto':'pasta'};
const ONDE={'Set de DJ':['dj','DJ'],'ASMR':['smr','ASMR'],'Beatbox':['beatbox','Beatbox'],'Locução':['roteiro','Áudios'],'Propaganda':['roteiro','Áudios']};
const LETRA='.txt,.lrc,.srt,.md,.docx';
let raiz,vista='todos',dados=null,busca='',filtro='',alvo=null,mina=null,escolhida=null,relogio=null,imagemSel=null,idioma=null,opcoes={analisar:true,aprender:true,clonar:false,autorizado:false,idioma:'pt',artista:''};
const acharId=id=>[...dados.trabalhos,...dados.vozes,...dados.instrumentos,...dados.imagens].find(x=>x.id===id);
const combina=x=>(x.nome||x.name||'').toLocaleLowerCase('pt').includes(busca.toLocaleLowerCase('pt'));
const carregar=async()=>{dados=await pedir('biblioteca');for(const i of dados.imagens){i.nome=i.name;i.capa=i.url}
  const o=window.OFPref.tudo.geral?.ordenar,por=k=>dados.trabalhos.sort((a,b)=>String(a[k]||'\uffff').localeCompare(String(b[k]||'\uffff'),'pt',{numeric:true}));if(o==='nome'||o==='artista'){por('nome');if(o==='artista')por('artista')}};
const nomeTipo=x=>x.origem?(x.tipo==='voz'?'Voz':'Instrumento'):x.name?'Imagem':x.tipo;

async function ir(v,x){
  clearInterval(relogio);relogio=null;if(v!==vista){busca='';filtro=''}vista=v;alvo=x||null;
  if(!raiz?.isConnected)return;
  try{if(!['inserir','mineracao','revisao'].includes(v))await carregar();await TELAS[v]()}
  catch(e){raiz.replaceChildren(h('div.bib',null,h('div.of-nada',{role:'alert'},'Não consegui abrir a biblioteca. ',String(e.message),' ',h('button.of-b2',{onclick:()=>ir(v,x)},'Tentar de novo'))))}
}
const refazer=()=>ir(vista,alvo&&dados?.[alvo.tipo==='voz'?'vozes':'instrumentos']?.find(p=>p.id===alvo.id)||alvo);

/* ---------- ações dos itens */
const favoritar=tentar(async x=>{await outro('/api/r5/catalogo/editar',{id:x.id,kind:'favorite',value:!x.favorito});x.favorito=!x.favorito;window.OF.pintarPlayer();if(document.querySelector('#scr-telaBiblioteca.active')&&['todos','faixas','vozes','instrumentos','imagens','favoritos','voz','instrumento'].includes(vista))refazer()});
window.OF.favoritar=favoritar;
const renomear=x=>{const c=h('input',{type:'text',value:x.nome,maxLength:120,'aria-label':'Nome'});const d=dialogo('Renomear',h('label.of-linha',null,'Nome',c),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{await outro('/api/r5/catalogo/editar',{id:x.id,kind:'alias',value:c.value});d.close();refazer()})},'Salvar')));c.select()};
const apagar=tentar(async x=>{if(!await perguntar('Apagar "'+x.nome+'"?','Vai para a lixeira do ORFEU e você pode restaurar quando quiser.','Apagar',{perigo:true}))return;await pedir('apagar',{id:x.id});avisar('"'+x.nome+'" foi para a lixeira.');if(['voz','instrumento'].includes(vista))ir(vista==='voz'?'vozes':'instrumentos');else refazer()});
const baixar=(url,nome)=>{const a=h('a',{href:url,download:nome||''});document.body.append(a);a.click();a.remove()};
const extensao=u=>(u.match(/\.[a-z0-9]+$/i)||[''])[0];
async function letra(x){
  const r=await pedir('letra?url='+encodeURIComponent(x.url));let salvo=r.letra;
  const t=h('textarea',{value:r.letra,placeholder:'Escreva, cole ou importe a letra de um arquivo.','aria-label':'Letra'});
  const salvar=async()=>{await pedir('letra',{url:x.url,letra:t.value});salvo=t.value;x.tem_letra=!!t.value.trim()};
  const d=dialogo('Letra de '+x.nome,h('label.of-linha',null,t),h('div.of-acoes',null,
    h('button.of-b2',{onclick:()=>escolherArquivos(LETRA,false,tentar(async([f])=>{const c=new FormData();c.append('arquivo',f);t.value=(await pedir('letra/ler-arquivo',c)).letra}))},ico('texto'),'Importar letra'),
    h('button.of-b2',{onclick:tentar(async()=>{if(!t.value.trim())throw Error('Esta música ainda não tem letra.');if(t.value!==salvo)await salvar();baixar('/api/r53/letra.txt?url='+encodeURIComponent(x.url),x.nome+'.txt')})},ico('baixar'),'Exportar TXT'),
    h('button.of-b1',{onclick:tentar(async()=>{await salvar();d.close();avisar('Letra guardada.');})},'Salvar')));
}
function abrirPara(x){if(x.projeto){window.OFTelas.tecnica('inicio');return}const o=ONDE[x.tipo];if(o){window.ORFEUFlow.top(o[0]);return}if(x.video){window.OFTelas.tecnica('video');return}window.OFMusica.editar(x)}
const onde=x=>x.projeto?'Projetos':x.video?'Vídeo':(ONDE[x.tipo]||[0,'Músicas'])[1];
function menuTrabalho(b,x){menu(b,[{nome:'Editar em '+onde(x),icone:'lapis',acao:()=>abrirPara(x)},x.url&&{nome:x.tem_letra?'Ver ou exportar a letra':'Importar a letra',icone:'texto',acao:tentar(()=>letra(x))},x.url&&{nome:'Baixar o áudio',icone:'baixar',acao:()=>baixar(x.url,x.nome+extensao(x.url))},{nome:'Trocar a capa',icone:'imagem',acao:()=>ir('capa',{item:x})},{nome:x.favorito?'Tirar dos favoritos':'Favoritar',icone:'coracao',acao:()=>favoritar(x)},{nome:'Renomear',icone:'texto',acao:()=>renomear(x)},x.url&&'-',x.url&&{nome:'Apagar',icone:'lixo',perigo:true,acao:()=>apagar(x)}])}
function menuPerfil(b,x){menu(b,[{nome:'Ver detalhes',icone:x.tipo==='voz'?'mic':'violao',acao:()=>ir(x.tipo==='voz'?'voz':'instrumento',x)},{nome:'Trocar a imagem',icone:'imagem',acao:()=>ir('capa',{item:x})},{nome:'Renomear',icone:'texto',acao:()=>renomear(x)},'-',{nome:'Apagar',icone:'lixo',perigo:true,acao:()=>apagar(x)}])}
const botaoMenu=(fn,nome)=>h('button.m',{'aria-label':'Mais ações de '+nome,'aria-haspopup':'menu',onclick:e=>{e.stopPropagation();fn(e.currentTarget)}},ico('pontos',29));
const botaoFav=(x,t)=>h('button.f',{'aria-label':(x.favorito?'Tirar dos favoritos: ':'Favoritar ')+x.nome,'aria-pressed':!!x.favorito,onclick:e=>{e.stopPropagation();favoritar(x)}},icoCoracao(x.favorito,t));

async function lixeira(){
  const r=await pedir('lixeira');const area=h('div',{style:'max-height:460px;overflow:auto'});
  const d=dialogo('Lixeira',h('p',null,'O que está aqui não aparece em nenhuma tela. "Apagar de vez" libera o espaço em disco e não tem volta. Seus arquivos originais, fora do ORFEU, nunca são tocados.'),area,h('div.of-acoes',null,h('button.of-b1',{onclick:()=>{d.close();refazer()}},'Fechar')));
  const pinta=itens=>area.replaceChildren(...(itens.length?itens.map(x=>h('div.lx',null,h('b.of-corta',null,x.nome||'Sem nome'),h('span',null,x.tipo),h('button',{onclick:tentar(async()=>{await pedir('restaurar',{id:x.id});pinta((await pedir('lixeira')).itens)})},'Restaurar'),h('button.perigo',{onclick:tentar(async()=>{if(!await perguntar('Apagar de vez?','"'+x.nome+'" sai do computador e não tem volta.','Apagar de vez',{perigo:true}))return;await pedir('apagar-de-vez',{id:x.id});pinta((await pedir('lixeira')).itens)})},'Apagar de vez'))):[h('p',null,'A lixeira está vazia.')]));
  pinta(r.itens);
}

/* ---------- 01, 01a, 01b */
const FILTROS=[['todos','Todos','camadas'],['faixas','Faixas','nota'],['vozes','Vozes','mic'],['instrumentos','Instrumentos','violao'],['imagens','Imagens','imagem'],['favoritos','Favoritos','coracao']];
function pilulas(larga){
  let f=FILTROS;if(vista==='faixas')f=[['faixas','Faixas de música','nota'],...f.filter(x=>x[0]!=='faixas')];
  if(larga)f=f.map(x=>x[0]==='todos'?['todos','Todos','nota']:x[0]==='faixas'?['faixas','Faixas','ondas']:x);
  return h('div.pilulas',{class:larga?'larga':'',role:'group','aria-label':'Filtros da biblioteca'},f.map(([id,n,i])=>h('button',{class:id===vista?'on':'','aria-pressed':id===vista,onclick:()=>ir(id)},ico(i,larga?34:29,larga?1.9:1.7),n)));
}
const topo=(nome,fn,g)=>h('div.topo',{class:g?'g':''},h('h1.of-h1',null,'Minha biblioteca'),h('button.of-b1',{id:'of-acao',onclick:fn},ico('mais',24,2),nome));
const campoBusca=(dica,aoMudar)=>{const i=h('input',{type:'search',placeholder:dica,'aria-label':dica,value:busca,oninput:()=>{busca=i.value;aoMudar()}});return h('label.of-busca',null,ico('busca',25,2),i)};
function cartao(x){return h('div.of-cartao',{onclick:()=>x.url?window.OF.tocarItem(x,dados.trabalhos):abrirPara(x)},capa(x),h('div.txt',null,h('b.of-corta',null,x.nome),h('span',null,ico(TIPOS[x.tipo],24),x.tipo)),h('span.dica',null,'Editar em '+onde(x)),h('button.editar',{'aria-label':'Editar '+x.nome+' em '+onde(x),onclick:e=>{e.stopPropagation();abrirPara(x)}},ico('lapis',24)))}
function linha(x,so,todos){
  const d=h('span.d',null,'–');
  return h('div.trab',{class:so?'so':''},capa(x),botaoTocar(x,35,()=>todos),h('b.of-corta',{title:x.nome},x.nome),!so&&h('span.tipo',null,ico(TIPOS[x.tipo],28),x.tipo),h('div.o',null,onda(x.url,{n:96,grosso:.5,aoLer:s=>d.textContent=tempo(s)})),d,botaoMenu(b=>menuTrabalho(b,x),x.nome));
}
function telaLista(){
  const so=vista==='faixas',base=so?dados.trabalhos.filter(x=>x.tipo==='Música'):dados.trabalhos,area=h('div.lista',{id:'of-lista'});
  const pinta=()=>{const v=base.filter(combina);area.replaceChildren(...(v.length?v.slice(0,400).map(x=>linha(x,so,v)):[h('div.of-nada',null,busca?'Nada encontrado para "'+busca+'".':'Aqui ficam as músicas e os áudios que você criar no ORFEU. As músicas importadas servem só para análise e aparecem na mineração.')]))};
  pinta();
  raiz.replaceChildren(h('div.bib',null,topo('Inserir músicas',()=>ir('inserir')),pilulas(),
    h('div.titulo',null,h('span.bola',null,ico('tocar',28)),h('h2.of-h2',null,'Continuar criando')),
    h('div.cartoes',{id:'of-cartoes'},base.length?base.slice(0,4).map(cartao):h('div.of-nada',{style:'grid-column:1/-1;height:228px;display:grid;place-items:center;text-align:center'},'Seu primeiro trabalho vai aparecer aqui.')),
    h('div.linhaTitulo',null,h('span',{style:'color:#00fae1'},ico('notaCheia',39,0)),h('h2.of-h2',null,so?'Faixas de música':'Todos os trabalhos'),campoBusca(so?'Buscar músicas na biblioteca':'Buscar na biblioteca',pinta)),
    area,h('div.rodape',null,h('button',{onclick:()=>ir('mineracao')},'Mineração de músicas'),h('button',{onclick:tentar(lixeira)},'Lixeira'))));
}
/* ---------- 05 e 07 */
function telaPerfis(){
  const voz=vista==='vozes',base=dados[vista],area=h('div.perfis');
  const etiquetas=[...new Set(base.flatMap(x=>x.etiquetas))].filter(t=>!/^(Perfil|Aguardando|Amostras)/.test(t)).sort();
  const pinta=()=>{const v=base.filter(x=>combina(x)&&(!filtro||x.etiquetas.includes(filtro)));area.replaceChildren(...(v.length?v.map(x=>perfil(x,v)):[h('div.of-nada',{style:'grid-column:1/-1;margin:0 9px'},base.length?'Nada encontrado.':voz?'Nenhuma voz ainda. Crie uma em "Nova voz" ou importe músicas para o ORFEU separar as vozes.':'Nenhum instrumento ainda. Importe músicas e guarde os instrumentos na revisão da mineração.')]))};
  pinta();const s=h('select.of-pilula',{'aria-label':voz?'Tipo de voz':'Família',onchange:()=>{filtro=s.value;pinta()}},h('option',{value:''},voz?'Tipo de voz':'Família'),etiquetas.map(t=>h('option',{value:t},t)));s.value=filtro;
  raiz.replaceChildren(h('div.bib',null,topo(voz?'Nova voz':'Adicionar amostra',()=>voz?novaVoz():amostraInstrumento(),true),pilulas(true),h('div.linha2',null,h('h2.of-h1',null,voz?'Vozes':'Instrumentos'),campoBusca(voz?'Buscar voz':'Buscar instrumento',pinta),s),area,h('div.rodape',null,h('button',{onclick:tentar(lixeira)},'Lixeira'))));
}
const etiqueta=x=>x.etiquetas.slice(0,2).join(' • ')||(x.tipo==='voz'?'Voz':'Instrumento');
const som=x=>x.amostras[0]&&{url:x.amostras[0].url,nome:x.nome,capa:x.capa,id:x.id,favorito:x.favorito};
function perfil(x,todos){const s=som(x);return h('div.perfil',{oncontextmenu:e=>{e.preventDefault();menuPerfil(e.currentTarget,x)},onclick:()=>ir(x.tipo==='voz'?'voz':'instrumento',x)},capa(x),h('b.of-corta.of-curto',{title:x.nome},x.nome),h('span.et.of-corta',null,etiqueta(x)),botaoFav(x,36),botaoTocar(s,52,()=>todos.map(som).filter(Boolean),x.nome),h('div.o',null,onda(s?.url,{n:40,grosso:.52})),h('span.r'),h('button.of-b1.v',{onclick:e=>{e.stopPropagation();ir(x.tipo==='voz'?'voz':'instrumento',x)}},'Ver detalhes'))}

/* ---------- voz nova e pasta de voz por idioma */
const seletorIdioma=v=>{const s=h('select',{'aria-label':'Idioma'},Object.entries(dados?.idiomas||{pt:'português',en:'inglês'}).map(([k,n])=>h('option',{value:k},n[0].toUpperCase()+n.slice(1))));s.value=v||'pt';return s};
function novaVoz(){
  const nome=h('input',{type:'text',maxLength:80,placeholder:'Ex.: Lia'}),tipo=h('select',null,['Canto','Locução','Sussurro','Beatbox','Fala'].map(t=>h('option',null,t))),timbre=h('input',{type:'text',maxLength:30,placeholder:'Ex.: Suave'}),lingua=seletorIdioma(),ok=marcar('Tenho autorização para usar esta voz.');
  const d=dialogo('Nova voz',h('p',null,'Cada voz tem a sua pasta, com uma versão para cada idioma. Os arquivos que você importar nela servem só para ela.'),h('label.of-linha',null,'Nome da voz',nome),h('div',{style:'display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px'},h('label.of-linha',null,'Tipo',tipo),h('label.of-linha',null,'Timbre',timbre),h('label.of-linha',null,'Primeiro idioma',lingua)),ok,
    h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{const r=await pedir('vozes',{nome:nome.value,tipo:tipo.value,timbre:timbre.value,idioma:lingua.value,autorizado:ok.valor});d.close();idioma=lingua.value;await carregar();ir('voz',acharId(r.id))})},'Criar voz')));nome.focus();
}
function importarVoz(v,ver){
  const so=marcar('Estes arquivos já têm só a voz, sem música.'),ok=marcar('Tenho autorização para usar esta voz.'),estado=h('p',{role:'status'},'');
  const d=dialogo('Importar para '+v.nome+' em '+ver.nome,h('p',null,'Áudio ou vídeo, qualquer formato, um ou vários. O ORFEU ignora os instrumentos e analisa só para '+v.nome+' em '+ver.nome+'.'),so,ok,estado,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{if(!ok.valor)throw Error('Confirme a autorização de uso da voz.');escolherArquivos('audio/*,video/*,*',true,tentar(async fs=>{let n=0;const falhas=[];for(const f of fs){estado.textContent=`Copiando ${++n} de ${fs.length}: ${f.name}`;const c=new FormData();c.append('arquivo',f);c.append('id',v.id);c.append('idioma',ver.idioma);c.append('autorizado','true');c.append('so_voz',String(so.valor));try{await pedir('vozes/importar',c)}catch(e){falhas.push(f.name+': '+e.message)}}d.close();if(falhas.length)avisar(falhas.join(' '),true);refazer()}))})},ico('mais',22,2.2),'Escolher arquivos')));
}
const ESTADOS={'na fila':'Na fila','convertendo':'Preparando','retirando instrumentos':'Retirando instrumentos','analisando a voz':'Analisando a voz'};
let ab=0,igualar=true;
async function telaVoz(){
  const x=alvo&&dados.vozes.find(v=>v.id===alvo.id)||alvo;let pasta=null,ver=null;
  if(x.area){const r=await pedir('vozes');pasta=r.vozes.find(v=>v.id===x.id);if(!pasta){ir('vozes');return}ver=pasta.versoes.find(v=>v.idioma===idioma)||pasta.versoes[0];idioma=ver.idioma;pasta.separador=r.separador}
  else dados.idiomas=dados.idiomas||{};
  detalhe(x,{voz:true,pasta,ver,amostras:pasta?ver.amostras.map((u,i)=>{const a=ver.arquivos.find(a=>a.trechos.some(t=>t.url===u));return {url:u,nome:a?semExt(a.nome):x.nome,sub:ver.nome[0].toUpperCase()+ver.nome.slice(1)}}):x.amostras.map(a=>({url:a.url,nome:a.nome,sub:''}))});
  if(ver?.arquivos.some(a=>ESTADOS[a.estado])&&!relogio)relogio=setInterval(async()=>{if(vista!=='voz'||!raiz.isConnected)return;const r=await pedir('vozes').catch(()=>null);const n=r?.vozes.find(v=>v.id===x.id)?.versoes.find(v=>v.idioma===idioma);if(n&&JSON.stringify(n.arquivos.map(a=>a.estado))!==JSON.stringify(ver.arquivos.map(a=>a.estado))){clearInterval(relogio);relogio=null;refazer()}},2500);
}
const medida=new Map();
async function volumeDe(url){if(!medida.has(url)){const c=new (window.OfflineAudioContext)(1,1,44100),b=await c.decodeAudioData(await (await fetch(url)).arrayBuffer()),y=b.getChannelData(0);let s=0;for(let i=0;i<y.length;i+=7)s+=y[i]*y[i];medida.set(url,Math.sqrt(s/(y.length/7))||1e-4)}return medida.get(url)}
async function alternar(am){
  if(am.length<2){avisar('É preciso ter duas amostras para comparar.');return}
  ab=1-ab;const a=document.querySelector('#audio');
  if(igualar){const [u,v]=await Promise.all(am.map(x=>volumeDe(x.url)));a.volume=Math.min(1,.8*Math.min(u,v)/(ab?v:u))}
  const st=window.__ORFEU.mediaState();if(st.url!==am[ab].url||st.paused)window.OF.tocarItem(am[ab],am);
  raiz.querySelectorAll('.amostra').forEach((e,i)=>e.classList.toggle('on',i===ab));
}
function detalhe(x,{voz,pasta,ver,amostras}){
  const par=amostras.slice(0,2);ab=1;
  const amostra=a=>{const sub=h('span',null,a.sub);return h('div.amostra',null,capa({nome:a.nome+a.url,capa:a.capa}),h('i'),h('div.t',null,h('b.of-corta',null,a.nome),sub),botaoTocar(a,55,()=>amostras),h('div.o',null,onda(a.url,{n:36,grosso:.46,aoLer:s=>sub.textContent=[a.sub,tempo(s,true)].filter(Boolean).join(' • ')})))};
  const linhas=pasta?ver.arquivos.map(a=>{const anda=ESTADOS[a.estado],t=a.trechos[0];return h('div.ref',null,h('b.of-corta',{title:a.nome},a.nome.replace(/\.[^.]+$/,'')),h('i'),h('span.q.of-corta',{title:a.erro||''},a.estado==='erro'?a.erro:t?`Trecho de origem: ${tempo(t.inicio_s,true)} – ${tempo(t.fim_s,true)}`+(a.trechos.length>1?` e mais ${a.trechos.length-1}`:''):'Aguarde a análise'),h('span.confirmada',{class:a.estado==='erro'?'erro':anda?'anda':''},h('span',null,ico(a.estado==='erro'?'x':anda?'relogio':'certo',22,2.8)),a.estado==='erro'?'Não serviu':anda||'Confirmada'),h('i'),botaoMenu(b=>menu(b,[...a.trechos.slice(0,6).map((t,i)=>({nome:'Ouvir trecho '+(i+1),icone:'tocar',acao:()=>window.OF.tocarItem({url:t.url,nome:a.nome})})),{nome:'Apagar este arquivo',icone:'lixo',perigo:true,acao:tentar(async()=>{if(!await perguntar('Apagar este arquivo?','A cópia guardada na pasta desta voz sai do computador e o perfil é refeito sem ela. O seu original continua onde está.','Apagar',{perigo:true}))return;await pedir('vozes/apagar-arquivo',{id:x.id,idioma:ver.idioma,arquivo:a.id});refazer()})}]),a.nome))})
    :x.amostras.map(a=>h('div.ref',null,h('b.of-corta',null,a.nome),h('i'),h('span.q',null,Number.isFinite(a.duracao)?'Duração: '+tempo(a.duracao,true):'Referência guardada'),h('span'),h('i'),botaoMenu(b=>menu(b,[{nome:'Ouvir',icone:'tocar',acao:()=>window.OF.tocarItem(a)}]),a.nome)));
  const semSeparar=pasta&&ver.arquivos.some(a=>a.estado==='pronto'&&!a.separado);
  const ig=h('span.of-check',{role:'checkbox',tabIndex:0,class:igualar?'on':'','aria-checked':igualar,'aria-label':'Igualar volume',onclick:()=>{igualar=!igualar;ig.classList.toggle('on',igualar);ig.setAttribute('aria-checked',igualar)}},ico('certo',26,3));
  const etq=x.etiquetas.slice(0,2);
  const usar=voz?[['Áudios','roteiro'],['Estúdio de voz','voz'],['Músicas','compositor']]:[['Músicas','compositor'],['Estúdio multipistas','mixer'],['DJ','dj']];
  raiz.replaceChildren(h('div.det',null,h('div.topo',null,h('button.of-voltar',{onclick:()=>ir(voz?'vozes':'instrumentos')},ico('seta',36,1.8),voz?'Voltar às vozes':'Voltar aos instrumentos'),h('h1.of-h1',{style:'font-size:46px'},voz?'Detalhes da voz':'Detalhes do instrumento'),h('button.of-b1',{onclick:()=>pasta?importarVoz(pasta,ver):amostraPerfil(x)},ico('mais',26,2),'Adicionar amostra')),
   h('div.corpo',null,h('section.of-painel.ficha',null,capa(x,''),h('div.nome',null,h('span.of-corta',{title:x.nome},x.nome),h('span',{style:'display:flex;gap:18px;align-items:center'},botaoFav(x,48))),
      h('div.etqs',null,(etq.length?etq:[voz?'Voz':'Instrumento']).map((t,i)=>h('button',{title:pasta?'Mudar tipo e timbre':'',onclick:()=>pasta&&editarVoz(pasta)},ico(i?'suave':'nota',32),h('span.of-corta',null,t)))),
      voz&&h('div.auto',null,h('span',null,ico('certo',24,3)),pasta?'Uso autorizado':'Referência local'),
      h('button.of-b1.usar',{'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget,[...usar.map(([n,id])=>({nome:n,icone:'setaD',acao:()=>window.irPara(id)})),'-',{nome:'Trocar a imagem',icone:'imagem',acao:()=>ir('capa',{item:x})},{nome:'Renomear',icone:'texto',acao:()=>renomear(x)},{nome:voz?'Apagar esta voz':'Apagar este instrumento',icone:'lixo',perigo:true,acao:()=>apagar(x)}])},voz?'Usar voz em…':'Usar em…',ico('baixo',27,3))),
     h('section.of-painel.dir',null,h('div.cab',null,h('h2.of-h2',null,voz?'Comparar amostras':'Ritmos e timbres'),pasta&&h('div.idiomas',{role:'group','aria-label':'Idioma desta voz'},pasta.versoes.map(v=>h('button',{class:v===ver?'on':'','aria-pressed':v===ver,onclick:()=>{idioma=v.idioma;refazer()}},v.nome)),h('button',{onclick:()=>novoIdioma(pasta)},'+ Idioma'))),
      par.length?par.map(amostra):h('div.of-nada',{style:'margin-bottom:17px'},pasta?'Importe áudios ou vídeos em '+ver.nome+' para criar o perfil desta voz.':'Sem amostras guardadas.'),
      h('div.ab',null,h('button.of-b2',{disabled:par.length<2,onclick:tentar(()=>alternar(par))},ico('troca',36,1.7),'Alternar A/B'),h('span.of-risco'),h('span.ig',null,ig,'Igualar volume')),
      h('h2.of-h2',{style:'font-size:36px'},voz?'Referências vinculadas':'Trechos de origem'),h('div.refs',null,linhas),
      ver?.perfil&&h('p.nota',null,`Perfil próprio de ${pasta.nome} em ${ver.nome}: ${ver.perfil.trechos} ${ver.perfil.trechos===1?'trecho':'trechos'}, ${Math.round(ver.perfil.segundos)} s de voz limpa. O clonador usa os melhores.`),
      semSeparar&&h('p.nota',null,'O separador de voz não está ligado neste computador, então os instrumentos não foram retirados destes arquivos.')))));
}
function novoIdioma(v){const s=h('select',null,Object.entries(dados.idiomas).filter(([k])=>!v.versoes.some(x=>x.idioma===k)).map(([k,n])=>h('option',{value:k},n)));const d=dialogo('Nova versão de '+v.nome,h('p',null,'A versão nova começa vazia e tem os seus próprios arquivos.'),h('label.of-linha',null,'Idioma',s),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{await pedir('vozes/versao',{id:v.id,idioma:s.value});idioma=s.value;d.close();refazer()})},'Criar versão')))}
function editarVoz(v){const a=h('input',{type:'text',value:v.tipo,maxLength:30}),b=h('input',{type:'text',value:v.timbre,maxLength:30});const d=dialogo('Tipo e timbre',h('label.of-linha',null,'Tipo de voz',a),h('label.of-linha',null,'Timbre',b),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{await pedir('vozes/editar',{id:v.id,tipo:a.value,timbre:b.value});d.close();refazer()})},'Salvar')))}
/* amostra num perfil que veio da mineração: usa a rota que já existia */
function amostraPerfil(x){
  const ok=marcar('Tenho autorização para usar esta amostra.'),limpa=marcar(x.tipo==='voz'?'A amostra tem só a voz, sem música ao fundo.':'A amostra tem só este instrumento.');
  const d=dialogo('Adicionar amostra a '+x.nome,h('p',null,'Um trecho de 1 segundo a 3 minutos em WAV, FLAC, OGG ou MP3.'),ok,limpa,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{if(!ok.valor||!limpa.valor)throw Error('Confirme as duas opções.');const s=await outro('/api/r32/profiles/'+x.id);escolherArquivos('.wav,.flac,.ogg,.mp3',false,tentar(async([f])=>{const c=new FormData();c.append('audio',f);c.append('authorized','true');c.append('speech_exclusive','true');const r=await fetch('/api/r32/profiles/'+x.id+'/sample',{method:'POST',headers:{'X-ORFEU-PROFILE-CSRF':s.csrf},body:c});const j=await r.json();if(!r.ok)throw Error(j.error||'Não consegui guardar a amostra.');d.close();avisar('Amostra guardada em '+x.nome+'.');refazer()}))})},'Escolher arquivo')));
}
function amostraInstrumento(){if(!dados.instrumentos.length){avisar('Os instrumentos nascem na revisão da mineração. Comece importando uma música.');ir('inserir');return}const s=h('select',null,dados.instrumentos.map(x=>h('option',{value:x.id},x.nome)));const d=dialogo('Adicionar amostra',h('label.of-linha',null,'Instrumento',s),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:()=>{d.close();amostraPerfil(acharId(s.value))}},'Continuar')))}

/* ---------- 09 imagens */
function telaImagens(){
  const area=h('div.grade'),lado=h('aside.lado');imagemSel=dados.imagens.find(i=>i.id===imagemSel?.id)||dados.imagens[0]||null;
  const pinta=()=>{const v=dados.imagens.filter(x=>combina(x)&&(!filtro||x.favorito));area.replaceChildren(...(v.length?v.map(x=>h('div',{class:x===imagemSel?'on':'',tabIndex:0,role:'button','aria-label':x.nome,onclick:()=>{imagemSel=x;pinta();pintaLado()},onkeydown:e=>{if(e.key==='Enter'){imagemSel=x;pinta();pintaLado()}}},capa(x),x===imagemSel?h('span.ok',null,ico('certo',24,3)):botaoFav(x,34))):[h('div.of-nada',{style:'grid-column:1/-1;height:auto;overflow:visible'},'Nenhuma imagem ainda. Importe fotos ou desenhos para usar como capa.')]))};
  const pintaLado=()=>{if(!imagemSel){lado.replaceChildren(h('p',{style:'font-size:25px;color:#c3d0d6'},'Escolha uma imagem para usar como capa.'));return}
    const alvos=[...dados.trabalhos,...dados.vozes,...dados.instrumentos],s=h('select.of-pilula',{'aria-label':'Aplicar em'},alvos.map(x=>h('option',{value:x.id},x.nome)));
    lado.replaceChildren(capa(imagemSel),h('div.n',null,h('span.of-corta',{title:imagemSel.nome},imagemSel.nome),h('span',{style:'display:flex;gap:16px'},botaoFav(imagemSel,34),botaoMenu(b=>menu(b,[{nome:'Apagar imagem',icone:'lixo',perigo:true,acao:()=>apagar(imagemSel)}]),imagemSel.nome))),h('label',null,'Aplicar em'),s,h('button.of-b1',{disabled:!alvos.length,onclick:()=>ir('capa',{item:acharId(s.value),imagem:imagemSel})},'Usar como capa'))};
  pinta();pintaLado();const s=h('select.of-pilula',{'aria-label':'Quais imagens',onchange:()=>{filtro=s.value;pinta()}},h('option',{value:''},'Todas'),h('option',{value:'fav'},'Favoritas'));s.value=filtro;
  raiz.replaceChildren(h('div.bib',null,topo('Importar imagens',()=>importarImagens(refazer),true),pilulas(true),h('div.imagens',null,h('div',null,h('div.linha2',null,h('h2.of-h1',null,'Imagens'),campoBusca('Buscar imagem',pinta),s),area),lado)));
}
const importarImagens=(fim,varias=true)=>escolherArquivos('image/png,image/jpeg,image/webp',varias,tentar(async fs=>{let u;for(const f of fs){const c=new FormData();c.append('image',f);const r=await fetch('/api/r5/catalogo/imagem',{method:'POST',body:c});const j=await r.json();if(!r.ok)throw Error('Não consegui ler '+f.name+'. Use PNG, JPG ou WEBP de até 20 MB.');u=j}await carregar();fim(dados.imagens.find(i=>i.id===u.id))}));

/* ---------- 10 editar capa */
function telaCapa(){
  const x=acharId(alvo.item.id)||alvo.item;let img=alvo.imagem||dados.imagens.find(i=>i.url===x.capa)||null;const de=x.capa_ajuste||{};let t={zoom:alvo.imagem?1:de.zoom||1,rotation:alvo.imagem?0:de.rotation||0,x:alvo.imagem?50:de.x??50,y:alvo.imagem?50:de.y??50};
  const volta=alvo.volta||(x.origem?(x.tipo==='voz'?'voz':'instrumento'):alvo.imagem?'imagens':'todos'),quadro=h('div.quadro'),lat=h('div'),mini=h('div.mlista');
  const z=barra((t.zoom-1)/2,v=>{t.zoom=1+v*2;pinta()},'Zoom');
  const pinta=()=>{const c={nome:x.nome,capa:img?.url,capa_ajuste:t};quadro.replaceChildren(capa(c),h('span.g'),...[[0,0],[50,0],[100,0],[0,50],[100,50],[0,100],[50,100],[100,100]].map(([a,b])=>h('i',{style:`left:${a}%;top:${b}%`})));lat.replaceChildren(h('div.of-cartao',null,capa(c),h('div.txt',null,h('b.of-corta',null,x.nome),h('span',null,ico(TIPOS[x.tipo]||'nota',24),nomeTipo(x)))));mini.replaceChildren(capa(c),h('span.of-corta',null,x.nome),ico('tocar',30))};
  quadro.onpointerdown=e=>{quadro.setPointerCapture(e.pointerId);const r=quadro.getBoundingClientRect(),a=[e.clientX,e.clientY,t.x,t.y];quadro.onpointermove=m=>{t.x=Math.max(0,Math.min(100,a[2]-(m.clientX-a[0])/r.width*100));t.y=Math.max(0,Math.min(100,a[3]-(m.clientY-a[1])/r.height*100));const i=quadro.querySelector('img');if(i)i.style.objectPosition=`${t.x}% ${t.y}%`}};quadro.onpointerup=()=>{quadro.onpointermove=null;pinta()};
  const gira=n=>{t.rotation=(t.rotation+n+360)%360;pinta()};
  const daBiblioteca=()=>{if(!dados.imagens.length){avisar('A biblioteca ainda não tem imagens.');return}const d=dialogo('Escolher da biblioteca',h('div.arte',null,dados.imagens.map(i=>h('button',{'aria-label':i.nome,onclick:()=>{img=i;d.close();pinta()}},capa(i)))),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))};
  pinta();
  raiz.replaceChildren(h('div.capaed',null,h('div.topo',null,h('button.of-b2',{onclick:()=>ir(volta,x)},ico('seta',28),volta==='imagens'?'Voltar às imagens':'Voltar'),h('h1.of-h1.of-corta',null,'Editar capa • '+x.nome),h('button.of-b1',{onclick:tentar(async()=>{if(!img)throw Error('Escolha uma imagem primeiro.');await outro('/api/r5/catalogo/capa',{item_id:x.id,image_id:img.id,zoom:t.zoom,rotation:t.rotation,x:t.x,y:t.y});avisar('Capa salva.');ir(volta,x)})},ico('certo',30,2.6),'Salvar capa')),
    h('div.duas',null,h('div.mesa',null,quadro,h('div.ctl',null,'Zoom',z,h('span.of-risco'),'Girar',h('button.q',{'aria-label':'Girar para a esquerda',onclick:()=>gira(-90)},ico('girarE',28)),h('button.q',{'aria-label':'Girar para a direita',onclick:()=>gira(90)},ico('girarD',28)),h('span.of-risco'),h('button.of-b2',{onclick:()=>{t={zoom:1,rotation:0,x:50,y:50};z.valor(0);pinta()}},'Restaurar original'))),
    h('div.lateral',null,h('h2',null,'Escolher imagem'),h('div.par',null,h('button.of-b1',{onclick:()=>importarImagens(i=>{img=i;pinta()})},ico('tela',34),'Do computador'),h('button.of-b2',{onclick:daBiblioteca},ico('imagem',34),'Da biblioteca')),h('h2',{style:'margin-bottom:9px'},'Prévia'),h('h3',null,'Cartão do projeto'),lat,h('h3',null,'Lista e player'),mini))));
}
/* ---------- 11 favoritos */
function telaFavoritos(){
  const base=[...dados.trabalhos,...dados.vozes,...dados.instrumentos,...dados.imagens].filter(x=>x.favorito),area=h('div.favs'),tipos=[...new Set(base.map(nomeTipo))];
  const pinta=()=>{const v=base.filter(x=>combina(x)&&(!filtro||nomeTipo(x)===filtro));area.replaceChildren(...(v.length?v.map(x=>{const s=x.origem?som(x):x;return h('div.fav',null,capa(x),h('b.of-corta',{title:x.nome},x.nome),h('i'),h('span.of-selo',null,nomeTipo(x)),x.name?h('button.of-b1.usar',{onclick:()=>{imagemSel=x;ir('imagens')}},'Usar como capa'):[botaoTocar(s,53,()=>v.map(y=>y.origem?som(y):y).filter(y=>y?.url),x.nome),h('div.o',null,onda(s?.url,{n:44}))],h('span.c',null,botaoFav(x,38)),h('i.r'),botaoMenu(b=>x.name?menu(b,[{nome:'Apagar imagem',icone:'lixo',perigo:true,acao:()=>apagar(x)}]):x.origem?menuPerfil(b,x):menuTrabalho(b,x),x.nome))}):[h('div.of-nada',null,base.length?'Nada encontrado.':'Toque no coração de uma música, voz, instrumento ou imagem para guardar aqui.')]))};
  pinta();const s=h('select.of-pilula',{style:'width:318px','aria-label':'Tipo',onchange:()=>{filtro=s.value;pinta()}},h('option',{value:''},'Todos os tipos'),tipos.map(t=>h('option',null,t)));
  const b=campoBusca('Buscar nos favoritos',pinta);b.style.width='538px';
  raiz.replaceChildren(h('div.bib',null,topo('Inserir músicas',()=>ir('inserir'),true),pilulas(true),h('div.linha2',null,h('h2.of-h1',null,'Favoritos'),b,s),area));raiz.querySelector('#of-acao').style.visibility='hidden';
}

/* ---------- 02 inserir músicas */
const nativo=()=>window.pywebview?.api?.select_lazy_import_sources;
async function telaInserir(){
  if(!dados)await carregar();
  let r=await pedir('entrada');const arqs=h('div.arqs'),iniciar=h('button.of-b1',{id:'of-iniciar'},'Iniciar mineração'),extra=h('div.extra');
  const pinta=()=>{iniciar.disabled=!r.itens.length;arqs.replaceChildren(...(r.itens.length?r.itens.map(x=>{const d=h('span.d',null,'–');return h('div.arq',null,capa(x),botaoTocar(x,42,()=>r.itens),h('b.of-corta',{title:x.nome},x.nome),h('div.o',null,onda(x.url,{n:50,aoLer:s=>d.textContent=tempo(s)})),d,h('button.m',{'aria-label':'Tirar '+x.nome,onclick:tentar(async()=>{await pedir('entrada/retirar',{id:x.id});r=await pedir('entrada');pinta()})},ico('x',29,1.9)))}):[h('div.of-nada',null,'Nenhum arquivo escolhido. Pode ser uma música, um disco inteiro ou vídeos, em qualquer formato de som ou imagem.')]))};
  const receber=tentar(async fs=>{const falhas=[];let n=0;for(const f of fs){avisar(`Preparando ${++n} de ${fs.length}: ${f.name}`);const c=new FormData();c.append('arquivo',f);try{await pedir('entrada',c)}catch(e){falhas.push(f.name+': '+e.message)}}document.querySelector('.of-aviso')?.remove();if(falhas.length)avisar(falhas.slice(0,4).join(' '),true);r=await pedir('entrada');pinta()});
  const escolher=tentar(async()=>{if(!nativo()){escolherArquivos('audio/*,video/*,*',true,receber);return}const v=await window.pywebview.api.select_lazy_import_sources('');if(!v.ok){if(v.reason!=='Seleção cancelada.')avisar(v.reason,true);return}if(v.recusados?.length)avisar(v.recusados.map(x=>x.nome+': '+x.motivo).slice(0,4).join(' '),true);r=await pedir('entrada');pinta()});
  const solta=h('div.solta');solta.innerHTML='<svg class="borda" aria-hidden="true"><rect x="1.500" y="1.500" width="calc(100% - 3px)" height="calc(100% - 3px)" rx="26" fill="none" stroke="#19f0df" stroke-width="2.600" stroke-dasharray="15 9"/></svg>';
  const pastaIco=ico('pasta',118,1);pastaIco.style.cssText='color:#3ff0e2;margin-top:-20px';solta.append(pastaIco,h('b',null,'Arraste músicas para cá'),h('button.of-b1',{id:'of-escolher',onclick:escolher},'Escolher arquivos'));
  solta.ondragover=e=>{e.preventDefault();solta.classList.add('em')};solta.ondragleave=()=>solta.classList.remove('em');solta.ondrop=e=>{e.preventDefault();solta.classList.remove('em');receber([...e.dataTransfer.files])};
  const artista=h('input.of-campo',{type:'text',id:'of-artista',maxLength:80,value:opcoes.artista,placeholder:'Mesmo artista ou banda (opcional)','aria-label':'Artista ou banda destas músicas',list:'of-artistas',oninput:()=>opcoes.artista=artista.value});artista.setAttribute('list','of-artistas');
  const lista=h('datalist',{id:'of-artistas'},(dados.artistas||[]).map(a=>h('option',{value:a})));
  const lingua=seletorIdioma(opcoes.idioma);lingua.onchange=()=>opcoes.idioma=lingua.value;
  const opc=(k,t,s)=>{const c=h('span.of-check',null,ico('certo',28,2.8)),b=h('button.opc',{role:'checkbox',onclick:async()=>{if(k==='clonar'&&!opcoes.clonar&&!opcoes.autorizado){if(!await perguntar('Clonar vozes','Você confirma que tem autorização para usar a voz de quem canta nestas músicas?','Sim, tenho autorização'))return;opcoes.autorizado=true}opcoes[k]=!opcoes[k];ver()}},c,h('span',null,h('b',null,t),h('small',null,s)));const ver=()=>{b.classList.toggle('on',opcoes[k]);c.classList.toggle('on',opcoes[k]);b.setAttribute('aria-checked',opcoes[k]);if(k==='clonar'){extra.replaceChildren(artista,lista,...(opcoes.clonar?[lingua]:[]));artista.placeholder=opcoes.clonar?'De quem é a voz?':'Mesmo artista ou banda (opcional)'}};ver();return b};
  iniciar.onclick=tentar(async()=>{await pedir('entrada/iniciar',opcoes);escolhida=null;ir('mineracao')});
  pinta();
  raiz.replaceChildren(h('div.inserir',null,h('button.of-voltar',{onclick:()=>ir('todos')},ico('seta',26,2.2),'Voltar à biblioteca'),h('h1.of-h1',null,'Inserir músicas'),h('div.duas',null,h('section.of-painel.esq',null,solta,h('h2.of-h2',null,'Arquivos selecionados'),arqs),
    h('section.of-painel.dirr',null,h('h2',null,'Como usar estas músicas?'),h('p',null,'Servem só para análise. Não entram na biblioteca.'),opc('analisar','Analisar músicas','Separar voz e instrumentos e sugerir estilos.'),opc('aprender','Usar para aprendizado','Ensinar o ORFEU com novos exemplos.'),opc('clonar','Clonar vozes','Apenas com autorização de uso da voz.'),extra,h('div.fim',null,h('button.of-b2',{onclick:()=>ir('todos')},'Cancelar'),iniciar)))));
}
/* ---------- 03 mineração */
const ESTADO={fila:['Na fila','relogio'],pausada:['Pausada','pausar'],analise:['Em análise','ondas'],pronta:['A revisar','relogio'],revisada:['Revisada','certo'],erro:['Não concluída','x'],guardada:['Sem análise','relogio']};
const semExt=n=>String(n).replace(/\.(?=[^.]*$)[a-z0-9]{2,4}$/i,'');
const bar=p=>h('div.bar',{role:'progressbar','aria-valuenow':p,'aria-valuemin':0,'aria-valuemax':100},h('i',{style:`width:${p}%`}));
function porArtista(xs){const d=h('input',{type:'text',maxLength:80,value:xs.length===1?xs[0].artista||'':'','aria-label':'Artista ou banda'});d.setAttribute('list','of-art2');
  const outras=mina.itens.filter(x=>x.url&&!xs.includes(x)),marc=new Set(xs.map(x=>x.url)),area=h('div',{style:'max-height:260px;overflow:auto'},outras.map(x=>marcar(x.nome+(x.artista?' • '+x.artista:''),false,v=>v?marc.add(x.url):marc.delete(x.url))));
  const j=dialogo('Mesmo artista',h('p',null,'Diga quem é o artista ou a banda e marque as outras músicas que são da mesma pessoa.'),h('label.of-linha',null,'Artista ou banda',d),h('datalist',{id:'of-art2'},mina.artistas.map(a=>h('option',{value:a}))),area,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>j.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{await pedir('artista',{urls:[...marc],artista:d.value});j.close();avisar(d.value?marc.size+(marc.size===1?' música marcada':' músicas marcadas')+' como '+d.value+'.':'Marca retirada.');ir(vista)})},'Salvar')))}
async function opiniao(x,p){
  const s=await outro('/api/r49/track-feedback/status?source_sha='+x.sha),prod=p.sha256||mina.shas?.[p.url];
  const motivo=h('select',null,[['other','Outro motivo'],['silence_noise','Tem chiado ou está muda'],['leakage','Tem outro som misturado'],['wrong_voice_instrument','Não é esta voz ou instrumento'],['timbre_energy','O som ficou estranho'],['missing_segment','Falta um pedaço'],['rhythm_timing','Está fora do tempo']].map(([v,n])=>h('option',{value:v},n)));let bom=true;
  const a=h('button.of-b1',{onclick:()=>{bom=true;ver()}},'Ficou bom'),b=h('button.of-b2',{onclick:()=>{bom=false;ver()}},'Não ficou bom'),linhaM=h('label.of-linha',{style:'margin-top:18px'},'O que você ouviu?',motivo),ver=()=>{a.className=bom?'of-b1':'of-b2';b.className=bom?'of-b2':'of-b1';linhaM.hidden=bom;linhaM.style.display=bom?'none':''};ver();
  const d=dialogo('Sua opinião sobre '+p.nome.toLowerCase(),h('p',null,'É opcional. O ORFEU guarda como uma pista e confere com as próprias medidas; a sua opinião sozinha não muda o que ele aprendeu.'),h('div',{style:'display:flex;gap:14px'},a,b),linhaM,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Agora não'),h('button.of-b1',{onclick:tentar(async()=>{await outro('/api/r49/track-feedback/command',{action:'feedback',source_sha256:x.sha,product_sha256:prod,product_label:p.rotulo,decision:bom?'positive':'negative',reason:bom?'accepted_technical':motivo.value,note:'',confirmed:true},{'X-ORFEU-FEEDBACK-CSRF':s.csrf});d.close();avisar('Opinião guardada. Obrigado.')})},'Enviar')));
}
const menuPista=(b,x,p)=>menu(b,[{nome:'Ouvir',icone:'tocar',acao:()=>window.OF.tocarItem(p)},p.corrige&&{nome:'Corrigir o instrumento',icone:'lapis',acao:()=>corrigirInstrumento(x,p)},p.voz&&{nome:'Quantas vozes tem?',icone:'pessoas',acao:()=>quantasVozes(x,p)},p.voz&&{nome:'Dar nome a esta voz',icone:'lapis',acao:()=>nomearVoz(x,p)},{nome:'Dar opinião (opcional)',icone:'opiniao',acao:tentar(()=>opiniao(x,p))}]);
function quantasVozes(x,p){
  let n=p.vozes||1;const op=[1,2,3,4].map(k=>h('button.of-b2',{'aria-pressed':'false',onclick:()=>{n=k;ver()}},k===1?'Uma só':k+' vozes')),ver=()=>op.forEach((b,i)=>{b.className=i+1===n?'of-b1':'of-b2';b.setAttribute('aria-pressed',i+1===n)});ver();
  const d=dialogo('Quantas pessoas cantam?',h('p',null,'O ORFEU ouviu '+(p.vozes>1?p.vozes+' vozes':'uma voz só')+'. Se ele errou, diga o número certo e ele separa de novo. Vale para vozes que se revezam; quando duas pessoas cantam juntas, o trecho fica em uma faixa só.'),h('div',{style:'display:flex;gap:12px;flex-wrap:wrap'},op),
    h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{await pedir('instrumentos/vozes',{sha:x.sha,quantas:n});ouvidos.delete(x.sha);d.close();avisar(n===1?'Anotado: uma voz só.':'Separando em '+n+' vozes…');ir(vista)})},'Salvar')))}
function nomearVoz(x,p){
  const i=h('input',{type:'text',maxLength:40,value:/^Voz( \d)?$/.test(p.nome)?'':p.nome,'aria-label':'Nome da voz'});
  const d=dialogo('De quem é esta voz?',h('label.of-linha',null,'Nome',i),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{const r=await pedir('instrumentos/vozes',{sha:x.sha,classe:p.classe||'',nome:i.value});ouvidos.set(x.sha,r);d.close();avisar('Nome guardado.');ir(vista)})},'Salvar')))}
function corrigirInstrumento(x,p){
  const n=ouvidos.get(x.sha)?.nomes||{},s=h('select',{'aria-label':'Instrumento'},Object.entries(n).sort((a,b)=>a[1].localeCompare(b[1])).map(([k,v])=>h('option',{value:k},v)));s.value=Object.keys(n).find(k=>n[k]===p.nome)||'violao';
  const d=dialogo('Que instrumento é este?',h('p',null,'O nome muda nesta música e o ORFEU guarda o timbre como exemplo para reconhecer nas próximas.'),h('label.of-linha',null,'Instrumento',s),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar'),h('button.of-b1',{onclick:tentar(async()=>{const r=await pedir('instrumentos/corrigir',{sha:x.sha,rotulo:p.rotulo,classe:p.classe||'',nova:s.value});ouvidos.set(x.sha,r);d.close();avisar('Anotado: '+n[s.value]+'.');ir(vista)})},'Salvar')))}
const tirarMusica=tentar(async x=>{if(!await perguntar('Apagar "'+semExt(x.nome)+'"?',x.estado==='fila'?'Ela sai da fila. O seu arquivo original continua onde está.':'A cópia importada vai para a lixeira do ORFEU. O seu arquivo original continua onde está.','Apagar',{perigo:true}))return;if(x.estado==='fila'||x.estado==='pausada')await pedir('entrada/retirar',{id:x.id});else if(x.url)await pedir('apagar',{id:x.url});escolhida=null;ir(vista)});
const menuMusica=(b,x)=>menu(b,[x.url&&{nome:'Marcar o artista',icone:'pessoas',acao:()=>porArtista([x])},x.estado!=='analise'&&{nome:'Apagar',icone:'lixo',perigo:true,acao:()=>tirarMusica(x)}]);
const detalhes=new Map(),ouvidos=new Map();
/* pistas da música: a original, para comparar, e os instrumentos que o ORFEU ouviu em cada pista separada */
function pistasDe(x){
  const o=ouvidos.get(x.sha),v=o?.estado==='pronto'?o.pistas:x.pistas.map(p=>({...p,de:p.url}));
  return [x.url&&{url:x.url,nome:'Original',rotulo:'original'},...v].filter(Boolean).map(p=>({...p,capa:x.capa,junto:x.sha||x.url,musica:x.nome}));
}
function ouvirInstrumentos(x,pronto){
  if(!x.sha||!x.pistas.length||['pronto','erro','ouvindo'].includes(ouvidos.get(x.sha)?.estado))return;
  ouvidos.set(x.sha,{estado:'ouvindo'});
  const ver=async()=>{const r=await pedir('instrumentos/'+x.sha).catch(()=>({estado:'erro',pistas:[]}));if(r.estado==='ouvindo'){if(raiz?.isConnected&&escolhida===x.id)setTimeout(ver,1500);else ouvidos.delete(x.sha);return}ouvidos.set(x.sha,r);pronto()};ver();
}
/* capa trocada na própria música, sem sair da tela */
const porCapa=tentar(async(x,img,fim)=>{await outro('/api/r5/catalogo/capa',{item_id:x.ficha,image_id:img.id,zoom:1,rotation:0,x:50,y:50});x.capa=img.url;x.capa_ajuste=null;dados=null;await carregar();avisar('Capa trocada.');fim()});
function trocarCapa(b,x,fim){
  menu(b,[{nome:'Escolher imagem do computador',icone:'tela',acao:()=>importarImagens(i=>porCapa(x,i,fim),false)},
    {nome:'Escolher da biblioteca',icone:'imagem',acao:()=>{if(!dados.imagens.length){avisar('A biblioteca ainda não tem imagens. Escolha uma do computador.');return}const d=dialogo('Escolher a capa',h('div.arte',null,dados.imagens.map(i=>h('button',{'aria-label':i.nome,onclick:()=>{d.close();porCapa(x,i,fim)}},capa(i)))),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>d.close()},'Cancelar')))}},
    x.capa&&{nome:'Ajustar enquadramento',icone:'lapis',acao:()=>ir('capa',{item:{...x,id:x.ficha,tipo:'Música'},volta:vista})}]);
}
const capaTroca=(x,fim)=>h('div.troca',null,capa(x),x.ficha&&h('button.gira',{'aria-haspopup':'menu','aria-label':'Trocar a capa',title:'Trocar a capa',onclick:e=>{e.stopPropagation();trocarCapa(e.currentTarget,x,fim)}},ico('sincro',24,2.3)));
async function telaMineracao(){
  mina=await pedir('mineracao');const area=h('div.min');raiz.replaceChildren(area);pintarMina(area);
  relogio=setInterval(async()=>{if(!raiz.isConnected||vista!=='mineracao'||!document.querySelector('#scr-telaBiblioteca.active'))return;const m=await pedir('mineracao').catch(()=>null);if(m&&JSON.stringify(m.itens.concat(m.geral,m.modo,m.medindo))!==JSON.stringify(mina.itens.concat(mina.geral,mina.modo,mina.medindo))){mina=m;const s=area.querySelector('.itens')?.scrollTop;pintarMina(area);const n=area.querySelector('.itens');if(n)n.scrollTop=s}},3000);
}
/* linhas da fila que não mudaram são reaproveitadas: a fila real passa de 900 itens e muda a cada poucos segundos */
const linhasMina=new Map();
function linhaPronta(i,area,marcada,fazer){const k=JSON.stringify([i,marcada]),v=linhasMina.get(i.id);if(v?.k===k&&v.area===area)return v.n;const n=fazer(i);linhasMina.set(i.id,{k,n,area});return n}
/* a que está em análise, depois as prontas, depois a espera: com centenas na fila, as prontas ficavam fora da lista */
const VEZ={analise:0,pausada:0,fila:2,erro:3},naVez=v=>[...v].sort((a,b)=>(VEZ[a.estado]??1)-(VEZ[b.estado]??1));
function pintarMina(area){
  const x=mina.itens.find(i=>i.id===escolhida)||mina.itens[0];escolhida=x?.id;const anda=['running','resource_wait'].includes(mina.modo),temFila=!!mina.medindo||mina.itens.some(i=>['fila','pausada','analise'].includes(i.estado));
  const item=i=>{const [n,ic]=ESTADO[i.estado];const b=h('button.item',{class:i===x?'on':'','aria-pressed':i===x,onclick:()=>{escolhida=i.id;pintarMina(area)},oncontextmenu:e=>{e.preventDefault();menuMusica(e.currentTarget,i)}},capa(i),h('span',{style:'min-width:0'},h('b.of-corta',{title:i.nome},i.nome),h('span.e',null,h('span',{style:i===x?'color:#00fae1':''},ico(ic,30)),h('em',null,n),['fila','analise','pausada'].includes(i.estado)&&h('u',null,i.pct+'%')),['fila','analise','pausada'].includes(i.estado)&&bar(i.pct)));return h('div.posto',null,b,h('button.m',{'aria-label':'Ações de '+i.nome,onclick:e=>menuMusica(e.currentTarget,i)},ico('pontos',24)))};
  const det=h('section.of-painel.detalhe');if(x)pintarDetalhe(det,x);else det.append(h('div.of-nada',null,'Nenhuma música em análise. Use "Adicionar músicas" para começar.'));
  area.replaceChildren(h('div.cabeca',null,h('div',null,h('button.of-voltar',{onclick:()=>ir('todos')},ico('seta',26,2.2),'Voltar à biblioteca'),h('h1.of-h1',null,'Mineração de músicas')),h('div.geral',null,'Progresso geral',h('b',{style:'font-weight:500'},mina.geral+'%'),bar(mina.geral)),
     h('button.of-b1',{disabled:!temFila,onclick:tentar(async()=>{await pedir('mineracao/comando',{acao:anda?'pausar':'continuar'});avisar(anda?'A análise para depois do trecho atual.':'A análise continua.');mina=await pedir('mineracao');pintarMina(area)})},ico(anda?'pausar':'tocar',29),anda?'Pausar análise':'Continuar análise')),
   h('div.duas',null,h('section.of-painel.fila',null,h('h2.of-h2',null,'Fila de músicas'),h('div.itens',null,mina.itens.length?naVez(mina.itens).map(i=>linhaPronta(i,area,i===x,item)):h('div.of-nada',null,'A fila está vazia.')),h('div.seg',null,!mina.separador&&temFila?'O separador de voz não está ligado neste computador.':mina.medindo?'Tudo separado. Terminando as medidas de '+semExt(mina.medindo.nome)+'.':mina.modo==='resource_wait'?'Esperando o computador ficar mais livre.':'A análise continua em segundo plano.'),h('button.of-b1',{onclick:()=>ir('inserir')},ico('mais',27,2),'Adicionar músicas')),det));
  for(const [id,v] of linhasMina)if(!v.n.isConnected)linhasMina.delete(id);
}
const SIT={defer:'A revisar',new_profile:'Guardado',link_profile:'Já cadastrado'};
function pintarDetalhe(det,x){
  const pronta=['pronta','revisada'].includes(x.estado),dt=detalhes.get(x.sha);
  if(pronta&&!dt){detalhes.set(x.sha,{pistas:[]});pedir('mineracao/'+x.sha).then(d=>{detalhes.set(x.sha,d);if(det.isConnected&&escolhida===x.id)pintarDetalhe(det,x)}).catch(()=>{})}
  const q=h('span',null,tempo(x.duracao));if(!x.duracao&&x.url)pedir('onda?url='+encodeURIComponent(x.url)).then(d=>q.textContent=tempo(d.duracao)).catch(()=>{});
  const sit=p=>{if(!pronta)return 'Em análise';if(p.rotulo==='vocals'&&dt?.parecida)return 'Possível correspondência';const t=dt?.pistas.find(t=>t.url===p.url);return SIT[t?.decision]||'A revisar'};
  const voz=x.pistas.some(p=>p.rotulo==='vocals');
  const rol=det.querySelector('.pistas')?.scrollTop||0,todas=pistasDe(x),ouv=ouvidos.get(x.sha);if(pronta)ouvirInstrumentos(x,()=>{if(det.isConnected&&escolhida===x.id)pintarDetalhe(det,x)});
  const selo=p=>p.rotulo==='original'?'Para comparar':p.vazia?'Quase sem som':sit({...p,url:p.de});
  det.replaceChildren(h('div.capa1',null,capaTroca(x,()=>pintarMina(det.closest('.min'))),h('div',null,h('h2.of-h1.of-corta',null,semExt(x.nome)),h('div.q',null,q),h('div.p',null,bar(x.pct),h('span',null,x.pct+'%')),h('em',null,x.erro||x.etapa||(x.estado==='fila'?'Esperando a vez…':x.estado==='guardada'?'Importada antes, ainda sem análise.':pronta?'Análise concluída.':'Preparando…')))),
   h('div.fichas',null,h('div',null,h('span.of-check',{class:voz?'on':''},ico('certo',22,3)),voz?'Voz separada':'Voz a separar'),h('button',{disabled:!x.url,title:'Marcar quem é o artista e quais músicas são dele',onclick:()=>porArtista([x])},ico('nota',32),h('span.of-corta',null,x.artista?'Artista · '+x.artista:'Marcar o artista')),h('div',null,ico('ondas',38),dt?.bpm?'Ritmo · '+dt.bpm+' BPM':'Ritmo a medir')),
   h('h2.of-h2',null,'Prévia das pistas',ouv?.estado==='ouvindo'&&h('small',null,'Ouvindo quais vozes e instrumentos aparecem…')),h('div.pistas',null,x.pistas.length||x.url?todas.map(p=>h('div.pista',{class:p.rotulo==='original'?'ori':p.vazia?'vazia':''},botaoTocar(p,41,()=>todas),h('b.of-corta',{title:p.dividida?p.nome+(p.voz?': só os trechos em que é esta voz que canta':': só os trechos em que é este instrumento que mais aparece')+(p.padroes?.length?'\nO que muda entre as partes: '+p.padroes.join('; ')+'.':''):p.nome},p.nome),h('div.o',null,onda(p.vazia?null:p.url,{n:76,cor:p.rotulo==='original'?'#d7e6ea':undefined})),h('span.s',null,h('span.of-selo',null,selo(p))),p.rotulo!=='original'&&botaoMenu(b=>menuPista(b,x,{...p,sha256:p.sha256||dt?.shas?.[p.de]}),p.nome))):null,!x.pistas.length&&h('div.of-nada',null,'As pistas aparecem aqui quando a separação terminar.')),
   h('button.of-b1',{disabled:!pronta||!x.pistas.length,onclick:()=>ir('revisao')},'Revisar resultados'));
}
/* ---------- 04 revisar */
async function telaRevisao(){
  mina=await pedir('mineracao');if(!dados)await carregar();const prontas=mina.itens.filter(i=>['pronta','revisada'].includes(i.estado)&&i.pistas.length);
  const x=prontas.find(i=>i.id===escolhida)||prontas[0];
  const cab=salvar=>h('div.cabeca',null,h('div',null,h('button.of-voltar',{onclick:()=>ir('mineracao')},ico('seta',26,2.2),'Voltar à mineração'),h('h1.of-h1',null,'Revisar resultados')),h('button.of-b1',{style:'margin-left:auto;padding:0 42px',disabled:!salvar,onclick:salvar||null},'Salvar revisão'));
  if(!x){raiz.replaceChildren(h('div.min.rev',null,cab(),h('div.of-nada',null,'Nenhuma música terminada para revisar ainda.')));return}
  escolhida=x.id;const d=await pedir('mineracao/'+x.sha),voz=d.pistas.find(p=>p.kind==='voz'),inst=d.pistas.filter(p=>p.kind!=='voz'),par=d.parecida;
  const vozes=dados.vozes.filter(v=>v.area||/^(native_voice_profile|native_graph|native_profile_r33)$/.test(v.origem)),dono=par&&vozes.find(v=>v.id===par.id)||vozes.find(v=>x.artista&&v.nome.toLowerCase()===x.artista.toLowerCase())||vozes[0];
  let ligar=dono,esc='depois';const decisao=new Map(inst.map(p=>[p,p.decision&&p.decision!=='defer'?'manter':'depois']));
  const lidos=await pedir('instrumentos/'+x.sha).catch(()=>({pistas:[]})),ouvi=l=>[...new Set(lidos.pistas.filter(p=>p.rotulo===l&&!p.vazia).map(p=>p.nome))].join(' e ');
  const cantam=lidos.pistas.filter(p=>p.voz&&p.dividida);let qualVoz=cantam[0]||voz;
  const nomes={drums:'Bateria',bass:'Baixo',guitar:ouvi('guitar')||'Violão ou guitarra',piano:ouvi('piano')||'Teclas',other:ouvi('other')||'Outros sons'};
  const opcoesV=h('div.escv',{role:'radiogroup','aria-label':'O que fazer com a voz'}),pintaE=()=>opcoesV.replaceChildren(...[['ligar',ligar?'Vincular a '+ligar.nome:'Vincular a uma voz'],['nova','Criar nova voz'],['depois','Decidir depois']].map(([k,t])=>h('button',{role:'radio',class:esc===k?'on':'','aria-checked':esc===k,disabled:k==='ligar'&&!ligar,onclick:e=>{esc=k;pintaE();if(k==='ligar'&&vozes.length>1)menu(opcoesV.firstChild,vozes.slice(0,14).map(v=>({nome:v.nome,icone:'mic',acao:()=>{ligar=v;pintaE()}})))}},h('span.r'),h('span.of-corta',null,t))));pintaE();
  const salvar=tentar(async()=>{
    const quer=esc!=='depois'||[...decisao.values()].some(v=>v!=='depois'&&v!=='manter');if(!quer){avisar('Nada mudou. Você pode decidir depois.');return}
    const destino=await confirmarRevisao(esc,ligar,x.artista||semExt(x.nome));if(!destino)return;
    const dec=[];
    if(qualVoz&&esc!=='depois'){
      let id=esc==='ligar'?ligar.id:null;
      if(esc==='nova')id=(await pedir('vozes',{nome:destino.nome,tipo:'Canto',timbre:'',idioma:destino.idioma,autorizado:true})).id;
      if(esc==='nova'||ligar.area)await pedir('vozes/vincular',{id,idioma:destino.idioma,url:qualVoz.url,nome:x.nome+(cantam.length?' • '+qualVoz.nome:''),autorizado:true});
      else if(cantam.length)throw Error('Esta música tem '+cantam.length+' vozes. Escolha uma voz criada na área de vozes ou crie uma nova, para não misturar as pessoas.');
      else dec.push({asset_id:voz.asset_id,action:'link_profile',profile_id:id,authorized:true});
    }
    for(const [p,v] of decisao)if(v==='nova')dec.push({asset_id:p.asset_id,action:'new_profile',label:(nomes[p.label]||p.label)+' • '+(x.artista||semExt(x.nome)),authorized:true});else if(v!=='depois'&&v!=='manter')dec.push({asset_id:p.asset_id,action:'link_profile',profile_id:v,authorized:true});
    if(dec.length){const s=await outro('/api/r33/review');await outro('/api/r33/review',{source_sha:x.sha,decisions:dec},{'X-ORFEU-PROFILE-CSRF':s.csrf})}detalhes.delete(x.sha);dados=null;avisar('Revisão salva.');ir('revisao')});
  const linhaI=p=>{const n=nomes[p.label]||p.label,iguais=dados.instrumentos,feito=p.decision&&p.decision!=='defer';const s=h('select.of-pilula',{'aria-label':'O que fazer com '+n,onchange:()=>decisao.set(p,s.value)},feito&&h('option',{value:'manter'},'Manter cadastro'),h('option',{value:'depois'},'Decidir depois'),h('option',{value:'nova'},'Adicionar exemplo'),iguais.map(i=>h('option',{value:i.id},'Juntar a '+i.nome)));s.value=decisao.get(p);const a={url:p.url,nome:n,capa:x.capa};return h('div.inst',null,botaoTocar(a,44,null,n),h('b.of-corta',null,n),h('span.s',null,h('span.of-selo',null,feito?'Já cadastrado':'Novo timbre')),s)};
  const caixaV=(a,t,s)=>h('div',null,botaoTocar(a,44,null,t),h('span',{style:'min-width:0'},h('b.of-corta',null,t),h('em.of-corta',null,s)),h('div.o',null,onda(a?.url,{n:32})));
  const lugarVoz=h('div.qual'),pintaV=()=>{const c=caixaV(qualVoz&&{url:qualVoz.url,nome:cantam.length?qualVoz.nome:'Voz extraída',capa:x.capa},cantam.length?qualVoz.nome:'Voz extraída',voz||cantam.length?semExt(x.nome):'Sem voz nesta música');if(cantam.length){const q=h('select.of-pilula',{'aria-label':'Qual das vozes guardar',onchange:()=>{qualVoz=cantam[+q.value];pintaV()}},cantam.map((v,i)=>h('option',{value:i},v.nome)));q.value=cantam.indexOf(qualVoz);c.querySelector('b').replaceWith(q)}lugarVoz.replaceChildren(...c.childNodes)};pintaV();
  const daBib=par?{url:par.url,nome:par.nome}:ligar?.amostras[0]&&{url:ligar.amostras[0].url,nome:ligar.nome};
  raiz.replaceChildren(h('div.min.rev',null,cab(salvar),h('div.duas',null,h('section.of-painel.fila',null,h('h2.of-h2',null,'Músicas analisadas'),h('div.itens',null,prontas.map(i=>h('button.item',{class:i===x?'on':'',onclick:()=>{escolhida=i.id;ir('revisao')}},capa(i),h('span',{style:'min-width:0'},h('b.of-corta',{title:i.nome},i.nome),h('span.e',null,h('span',{style:i===x?'color:#00fae1':''},ico(i===x?'ondas':ESTADO[i.estado][1],32)),h('em',null,i===x?'Em revisão':ESTADO[i.estado][0]))))))),
    h('section.detalhe',null,h('div.bloco',null,h('div.cab1',null,capaTroca(x,()=>ir('revisao')),h('h2.of-h1.of-corta',null,semExt(x.nome)),x.artista&&h('span.of-selo',{title:x.artista},ico('pessoas',26),h('span.of-corta',null,x.artista)),d.bpm&&h('span.of-selo',null,ico('ondas',34),d.bpm+' BPM'),h('span.of-selo',null,ico('relogio',28),tempo(x.duracao||d.duracao))),
      h('div.voz',null,h('h2.of-h2',null,par?'Possível correspondência vocal':'Voz encontrada'),h('div.par',null,lugarVoz,caixaV(daBib,'Voz da biblioteca',par?par.nome+' • '+par.idioma:daBib?daBib.nome:'Nenhuma parecida ainda')),opcoesV)),
     h('div.bloco',null,h('h2.of-h2',null,'Instrumentos identificados'),inst.length?inst.map(linhaI):h('div.of-nada',null,'Nenhum instrumento encontrado.'))))));
}
const confirmarRevisao=(esc,ligar,sugestao)=>new Promise(ok=>{
  const nome=h('input',{type:'text',value:sugestao,maxLength:80}),lingua=seletorIdioma(opcoes.idioma),auto=marcar('Tenho autorização para usar as vozes e os instrumentos que estou guardando.');
  const d=dialogo('Salvar revisão',esc==='nova'&&h('label.of-linha',null,'Nome da nova voz',nome),(esc==='nova'||esc==='ligar'&&ligar.area)&&h('label.of-linha',null,'Idioma desta voz',lingua),auto,h('div.of-acoes',null,h('button.of-b2',{onclick:()=>{ok(null);d.close()}},'Cancelar'),
    h('button.of-b1',{onclick:tentar(async()=>{if(!auto.valor)throw Error('Confirme a autorização de uso.');if(esc==='nova'&&!nome.value.trim())throw Error('Dê um nome para a voz.');ok({nome:nome.value.trim(),idioma:lingua.value});d.close()})},'Salvar')));
  d.addEventListener('cancel',()=>ok(null));
});

const TELAS={todos:telaLista,faixas:telaLista,vozes:telaPerfis,instrumentos:telaPerfis,imagens:telaImagens,favoritos:telaFavoritos,capa:telaCapa,voz:telaVoz,instrumento:()=>{const x=dados.instrumentos.find(i=>i.id===alvo.id)||alvo;detalhe(x,{voz:false,amostras:x.amostras.map(a=>({url:a.url,nome:a.nome,sub:''}))})},inserir:telaInserir,mineracao:telaMineracao,revisao:telaRevisao};
const passos=[['#of-acao','Inserir músicas','Clique aqui para escolher músicas do computador. Depois, decida se quer analisar, ensinar o ORFEU ou clonar a voz.'],['.pilulas','Filtros','Veja só as faixas, as vozes, os instrumentos, as imagens ou os favoritos.'],['#of-cartoes','Continuar criando','Seus trabalhos mais recentes. O lápis abre o trabalho para editar.'],['.bib .of-busca','Buscar','Escreva parte do nome para encontrar um trabalho.'],['#of-lista','Todos os trabalhos','Toque, veja a duração e use os três pontos para letra, capa, baixar ou apagar.'],['#of-player','Tocador','Controle o que está tocando, o volume e os favoritos.']].map(([alvo,titulo,texto])=>({alvo,titulo,texto}));
window.OFTelas.nova('telaBiblioteca',{nome:'Minha biblioteca',abrir:r=>{raiz=r;ir(window.__ofBib||'todos');window.__ofBib=null}},{troca:['bibliotecaR5'],area:'bibliotecaR5',ajuda:async()=>{if(vista!=='todos')await ir('todos');window.OF.guia(passos)}});
const fluxo=window.ORFEUFlow,antes=fluxo.go;fluxo.go=(c,id)=>{const v={biblioteca:'todos',importar:'inserir',mineracao:'mineracao',revisao:'revisao'}[id];if(c==='biblioteca'&&v){window.__ofBib=v;window.irPara('bibliotecaR5')}else antes(c,id)};
window.OFBiblioteca={ir,letra,porArtista};
})();
