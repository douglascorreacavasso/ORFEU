/* Arranjador independente. Nenhuma edição altera a mídia-fonte. */
window.ORFEUArranjo=(()=>{
'use strict';
let root=null, p=null, pid=null, rev=0, hist=[], undo=[], redo=[], saved='', busy=false, selected=null, drag=null, px=40, autoTrack=null, autoParam='ganho_db', autoPoint=null;
const q=id=>root.querySelector('#ar-'+id), API=()=>window.__ORFEU.API;
let fxTarget=null,fxCatalog={};
const uid=()=>crypto.randomUUID().replaceAll('-','');
const clone=x=>JSON.parse(JSON.stringify(x));
const track=(nome='Pista')=>({id:uid(),nome,ganho_db:0,balanco:0,mudo:false,solo:false,automacao:{},bus:'',fx:[]});
const blank=()=>({titulo:'Novo arranjo',pistas:[track('Pista 1')],clips:[],buses:[],tail_ms:0});
const fmt=ms=>(ms/1000).toFixed(3).replace(/0+$/,'').replace(/\.$/,'')+' s';
const end=()=>Math.max(0,...p.clips.map(c=>c.inicio_ms+c.duracao_ms));
const clip=()=>p.clips.find(c=>c.id===selected);
const snap=()=>JSON.stringify(p);
const dirty=()=>snap()!==saved;
const autoBounds={ganho_db:[-60,12,.5,'dB'],balanco:[-1,1,.05,'L/R']};
const normalizeProject=d=>({...d,pistas:d.pistas.map(t=>({...t,automacao:t.automacao||{},bus:t.bus||'',fx:t.fx||[]})),clips:d.clips.map(c=>({...c,warp:c.warp||[]})),buses:d.buses||[],tail_ms:d.tail_ms||0});
function msg(s){q('status').textContent=s}
function stop(){if(!root)return;q('audio').pause();}
function invalidate(){stop();q('audio').removeAttribute('src');q('audio').load();q('download').hidden=true;}
function edit(fn){if(busy)return;const old=clone(p);try{fn(p);if(JSON.stringify(old)===snap())return;undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();draw();}catch(e){p=old;msg(e.message);draw();}}
function changeHistory(from,to){if(busy||!from.length)return;to.push(clone(p));p=from.pop();selected=null;invalidate();draw();}
function node(tag,txt,cls){const n=document.createElement(tag);if(txt!=null)n.textContent=txt;if(cls)n.className=cls;return n;}
function button(txt,fn){const b=node('button',txt,'btn sm');b.type='button';b.onclick=fn;return b;}
function opt(value,text){return new Option(text,value)}
function num(v,min,max){const n=Number(v);if(!Number.isFinite(n)||n<min||n>max)throw Error('Valor fora dos limites.');return n}
function ms(v,min,max){return Math.round(num(v,min/1000,max/1000)*1000)}
function field(value,lo,hi,step,fn,title){const e=node('input',null,'field');e.type='number';e.min=lo;e.max=hi;e.step=step;e.value=value;e.style.width='78px';e.setAttribute('aria-label',title);e.onchange=()=>{try{fn(num(e.value,lo,hi))}catch(x){msg(x.message);draw();}};return e;}
function draw(){
  if(!root)return;q('title').value=p.titulo;
  q('saved').textContent=(dirty()?'Alterações não salvas':'Salvo')+' · revisão '+rev;
  q('undo').disabled=!undo.length||busy;q('redo').disabled=!redo.length||busy;
  q('track-add').disabled=p.pistas.length>=16||busy;q('add').disabled=p.clips.length>=48||busy;
  q('render').disabled=!p.clips.length||busy;q('len').textContent=fmt(end());
  const previous=q('target').value;q('target').replaceChildren(...p.pistas.map(t=>opt(t.id,t.nome)));
  if(p.pistas.some(t=>t.id===previous))q('target').value=previous;
  const ruler=q('timeline');ruler.replaceChildren();
  const duration=Math.min(300,Math.max(10,Math.ceil(end()/1000)+5));
  const width=duration*px;
  const scale=node('div',null,'ar-lane');scale.style.width=width+'px';scale.style.height='26px';
  const interval=px<40?5:px<80?2:1;
  for(let i=0;i<=duration;i+=interval){const l=node('span',i+'s');l.style.cssText='position:absolute;left:'+i*px+'px;top:4px;font-size:11px;color:var(--dim)';scale.append(l);}
  const scaleRow=node('div',null,'ar-track'),scaleHead=node('div','Tempo / segundos','ar-head');scaleHead.style.fontSize='11px';scaleRow.append(scaleHead,scale);ruler.append(scaleRow);
  for(const t of p.pistas){
    const row=node('div',null,'ar-track'),head=node('div',null,'ar-head'),lane=node('div',null,'ar-lane');
    const name=node('input',null,'field');name.value=t.nome;name.maxLength=120;name.setAttribute('aria-label','Nome da pista');name.onchange=()=>edit(()=>{t.nome=name.value.trim()||'Pista'});
    const controls=node('div',null,'row');controls.style.flexWrap='wrap';
    const m=button(t.mudo?'M ✓':'M',()=>edit(()=>{t.mudo=!t.mudo})),s=button(t.solo?'S ✓':'S',()=>edit(()=>{t.solo=!t.solo}));
    m.classList.toggle('pri',t.mudo);s.classList.toggle('pri',t.solo);
    controls.append(m,s,button('×',async()=>{if(p.pistas.length===1){msg('Mantenha ao menos uma pista.');return}if(p.clips.some(c=>c.pista===t.id)&&!await window.ORFEUDialog.confirm('Excluir esta pista e seus clips do arranjo?'))return;edit(()=>{p.pistas=p.pistas.filter(x=>x.id!==t.id);p.clips=p.clips.filter(c=>c.pista!==t.id);for(const x of [...p.pistas,...p.buses])for(const e of x.fx||[])if(e.chave===t.id)e.chave='';selected=null;});}));
    const gain=node('label','dB '),pan=node('label',' L/R ');gain.append(field(t.ganho_db,-60,12,.5,n=>edit(()=>{t.ganho_db=n}),'Ganho da pista'));pan.append(field(t.balanco,-1,1,.05,n=>edit(()=>{t.balanco=n}),'Balanço da pista'));controls.append(gain,pan);
    const ab=button('Automação'+(Object.values(t.automacao||{}).some(a=>a.length)?' ✓':''),()=>{autoTrack=t.id;autoPoint=null;q('auto-box').open=true;drawAutomation();q('auto-box').scrollIntoView({block:'nearest'});});controls.append(ab);
    controls.append(button('FX'+(t.fx?.some(e=>e.ativo)?' ✓':''),()=>{fxTarget=t.id;q('fx-box').open=true;drawFx();q('fx-box').scrollIntoView({block:'nearest'});}));
    head.append(name,controls);lane.style.width=width+'px';lane.dataset.track=t.id;lane.style.backgroundSize=px+'px 100%';
    for(const c of p.clips.filter(c=>c.pista===t.id)){
      const block=node('button',c.nome+' · '+fmt(c.duracao_ms)+(c.warp?.length?' · WARP':''),'ar-clip');block.type='button';block.dataset.clip=c.id;
      block.classList.toggle('selected',selected===c.id);block.style.left=c.inicio_ms/1000*px+'px';block.style.width=Math.max(2,c.duracao_ms/1000*px)+'px';block.title=c.nome+' · '+fmt(c.inicio_ms)+' → '+fmt(c.inicio_ms+c.duracao_ms);
      // Stack overlaps vertically so both clips remain selectable.
      const layer=p.clips.filter(x=>x.pista===t.id&&x.id!==c.id&&p.clips.indexOf(x)<p.clips.indexOf(c)&&x.inicio_ms<c.inicio_ms+c.duracao_ms&&c.inicio_ms<x.inicio_ms+x.duracao_ms).length;
      block.style.top=(4+layer*27)+'px';lane.style.minHeight=Math.max(parseInt(lane.style.minHeight)||56,layer*27+35)+'px';
      block.onpointerdown=e=>{if(e.button!==0||busy)return;drag={id:c.id,x:e.clientX,original:c.inicio_ms};block.setPointerCapture(e.pointerId);};
      block.onpointermove=e=>{if(drag?.id!==c.id)return;const next=Math.max(0,Math.min(300000-c.duracao_ms,drag.original+Math.round((e.clientX-drag.x)/px*1000/10)*10));block.style.left=next/1000*px+'px';};
      block.onpointerup=e=>{if(drag?.id!==c.id)return;const delta=e.clientX-drag.x;const old=drag.original;drag=null;selected=c.id;if(Math.abs(delta)>3){edit(()=>{c.inicio_ms=Math.max(0,Math.min(300000-c.duracao_ms,old+Math.round(delta/px*1000/10)*10));});draw();}else draw();};
      block.onpointercancel=()=>{drag=null;draw();};block.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selected=c.id;draw();}};lane.append(block);
    }
    row.append(head,lane);ruler.append(row);
  }
  const c=clip();q('inspector').hidden=!c;if(c){
    q('clip-name').textContent=c.nome;q('clip-track').replaceChildren(...p.pistas.map(t=>opt(t.id,t.nome)));q('clip-track').value=c.pista;
    for(const [id,key] of [['start','inicio_ms'],['offset','recorte_ms'],['duration','duracao_ms'],['fadein','fade_in_ms'],['fadeout','fade_out_ms']])q(id).value=c[key]/1000;
    q('clipgain').value=c.ganho_db;q('split-at').value=(Math.floor(c.duracao_ms/2)/1000);q('duration').disabled=!!c.warp?.length;q('split').disabled=!!c.warp?.length;drawWarp(c);
  }
  drawAutomation();drawFx();
}
function lock(v){busy=v;q('fields').disabled=v;if(!v)draw();}
async function task(fn){if(busy)return;lock(true);try{await fn()}catch(e){msg('Falha: '+e.message)}finally{lock(false)}}
async function listProjects(){const old=q('projects').value;const r=await API().get('/api/arranjo/projetos');q('projects').replaceChildren(opt('','Projetos salvos…'),...(r.projetos||[]).map(x=>opt(x.id,x.titulo+' · r'+x.rev)));q('projects').value=pid||old;}
function loadDoc(d){p=normalizeProject(clone(d.projeto));autoTrack=null;autoPoint=null;pid=d.id;rev=d.rev;hist=d.historico||[];undo=[];redo=[];selected=null;saved=snap();invalidate();revisions();draw();}
function revisions(){q('revisions').replaceChildren(opt('','Revisões anteriores…'),...hist.slice().reverse().map(h=>opt(String(h.rev),'Revisão '+h.rev)));q('restore').disabled=!hist.length;}
async function listSources(){const old=q('source').value;const r=await API().get('/api/biblioteca');q('source').replaceChildren(opt('','Escolha áudio do acervo…'),...(r.sons||[]).filter(x=>typeof x.url==='string'&&x.url.startsWith('/gerados/')&&/\.(wav|flac|mp3|ogg|opus|aiff?|m4a|aac)$/i.test(x.url)).map(x=>opt(x.url,x.nome||x.url)));q('source').value=old;}
function makeClip(info,tid,start=0){const length=Math.min(info.duracao_ms,300000-start);if(length<20)throw Error('Não há espaço para este clip.');return {id:uid(),pista:tid,nome:info.nome.slice(0,120),url:info.url,identidade:info.identidade,inicio_ms:start,recorte_ms:0,duracao_ms:length,fade_in_ms:0,fade_out_ms:0,ganho_db:0,warp:[]};}
async function importStems(stems,message='Pistas separadas importadas desde zero.'){
  if(!root||busy||!Array.isArray(stems)||!stems.length)return {ok:false,reason:'Arranjador indisponível ou ocupado.'};
  let added=0;
  await task(async()=>{if(p.pistas.length+stems.length>16||p.clips.length+stems.length>48)throw Error('Limite de pistas/clips atingido.');
    const infos=[];for(const f of stems)infos.push(await API().post('/api/arranjo/fonte',{url:f.url}));
    const newTracks=[],newClips=[];for(let i=0;i<infos.length;i++){const f=stems[i],t=track(f.nome||infos[i].nome);t.ganho_db=f.db||0;t.balanco=f.pan||0;t.mudo=!!f.mudo;t.solo=!!f.solo;newTracks.push(t);newClips.push(makeClip(infos[i],t.id));}
    const old=clone(p);p.pistas.push(...newTracks);p.clips.push(...newClips);undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();added=newClips.length;msg(message);root.scrollIntoView({block:'start'});});
  return {ok:added===stems.length,count:added,reason:added===stems.length?null:'Fontes não adicionadas; veja o estado real no arranjador.'};
}
function automationTrack(){return p.pistas.find(t=>t.id===autoTrack)||p.pistas[0]}
function points(t=automationTrack()){return t.automacao?.[autoParam]||[]}
function putPoint(time,val,old=null){
  const t=automationTrack(), list=points(t), [lo,hi]=autoBounds[autoParam];
  if(!Number.isInteger(time)||time<0||time>300000||!Number.isFinite(val)||val<lo||val>hi)throw Error('Ponto fora dos limites.');
  const next=list.filter(a=>a.ms!==time&&a.ms!==old);
  if(next.length>=256)throw Error('Limite de 256 pontos.');
  next.push({ms:time,valor:val});next.sort((a,b)=>a.ms-b.ms);
  edit(()=>{t.automacao={...(t.automacao||{}),[autoParam]:next};autoPoint=time;});
}
const autoPeakCache=new Map();
let autoFocus=null;
function buildAutomationLayout(){
 const box=q('auto-box'), stack=box.querySelector('.stack'), toolbar=stack.children[0], svg=q('auto-svg'), inspector=stack.children[2], note=stack.children[3],add=q('auto-add'),update=q('auto-update'),remove=q('auto-remove'),clear=q('auto-clear');
 toolbar.classList.add('r40-auto-toolbar');inspector.classList.add('r40-auto-inspector');const grid=node('div',null,'r40-auto-grid'),graph=node('div',null,'r40-auto-graph'),side=node('div',null,'r40-auto-side');
 graph.append(svg,node('p','Picos das fontes na posição dos clips (não representam o mix processado).','lbl'));side.append(node('h3','Ponto selecionado'),inspector,node('p','Curva linear · volume e balanço. Efeitos com curvas suaves estão no editor avançado, se disponível.','lbl'));grid.append(graph,side);toolbar.append(add);add.textContent='+ Ponto';update.textContent='Aplicar ponto';remove.textContent='Excluir ponto';clear.textContent='Limpar curva';
 const title=node('div','Automação musical','r40-auto-title');title.id='ar-auto-title';const master=button('Ir para masterização →',()=>window.ORFEUFlow.go('musica','master'));master.classList.add('r40-master-next');title.append(master);
 box.querySelector('summary').textContent='Automação de pistas';stack.replaceChildren(title,toolbar,grid,note);svg.setAttribute('viewBox','0 0 800 342');svg.setAttribute('preserveAspectRatio','none');svg.removeAttribute('style');svg.classList.add('r40-auto-svg');
}
function focusAuto(enabled){
 if(!root||!q('auto-box'))return;
 const fields=q('fields'),box=q('auto-box'),toolbar=box.querySelector('.r40-auto-toolbar');
 if(enabled&&!autoFocus){const order=Array.from(fields.children),rest=node('details',null,'r40-auto-rest');rest.append(node('summary','Projeto, clips e demais ferramentas do arranjador'));let anchors=[];
  for(const id of ['undo','redo','render']){const item=q(id),mark=document.createComment('r40-'+id);item.before(mark);anchors.push([item,mark]);toolbar.append(item)}
  for(const x of order){if(x===box||x===q('audio')||x.contains(q('register'))||x===fields.lastElementChild)continue;rest.append(x)}
  fields.prepend(box);fields.append(rest);autoFocus={order,rest,anchors};box.open=true;drawAutomation();
 } else if(!enabled&&autoFocus){for(const [item,mark] of autoFocus.anchors)mark.replaceWith(item);for(const item of autoFocus.order)fields.append(item);autoFocus.rest.remove();autoFocus=null;}
}
async function getAutoPeaks(c){const key=c.url+'|'+c.identidade;if(autoPeakCache.has(key))return autoPeakCache.get(key);const request=(async()=>{try{const j=await API().get('/api/picos?n=300&url='+encodeURIComponent(c.url));if(!Array.isArray(j.picos)||!j.picos.length||!j.picos.every(v=>Number.isFinite(v)&&v>=0&&v<=1)||!Number.isFinite(j.duracao)||j.duracao<=0)return null;return j}catch(_){return null}})();autoPeakCache.set(key,request);return request;}
function drawAutomation(){
  if(!q('auto-box'))return;
  const t=automationTrack();autoTrack=t.id;
  q('auto-track').replaceChildren(...p.pistas.map(x=>opt(x.id,x.nome)));q('auto-track').value=t.id;q('auto-param').value=autoParam;
  const [lo,hi,step,unit]=autoBounds[autoParam],list=points(t),span=Math.max(10000,end(),...Object.values(t.automacao||{}).flat().map(x=>x.ms));
  const selectedPt=list.find(x=>x.ms===autoPoint);q('auto-value').min=lo;q('auto-value').max=hi;q('auto-value').step=step;
  q('auto-time').value=selectedPt?selectedPt.ms/1000:0;q('auto-value').value=selectedPt?selectedPt.valor:t[autoParam];
  q('auto-remove').disabled=!selectedPt;q('auto-update').disabled=!selectedPt;q('auto-clear').disabled=!list.length;
  q('auto-state').textContent=list.length?list.length+' pontos · curva ativa':'Sem pontos · usa fader fixo';
  const title=q('auto-title');if(title?.firstChild)title.firstChild.textContent=p.titulo+' · Automação';
  const svg=q('auto-svg');svg.replaceChildren();const ns='http://www.w3.org/2000/svg',X=ms=>68+ms/span*712;
  function shape(tag,attrs,text,parent=svg){const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(text!=null)el.textContent=text;if(tag!=='circle')el.setAttribute('pointer-events','none');parent.append(el);return el}
  function geometry(param){const i=param==='ganho_db'?0:1,[a,b,stp,un]=autoBounds[param],top=24+i*154,base=top+118;return {i,lo:a,hi:b,step:stp,unit:un,top,base,Y:v=>top+(b-v)/(b-a)*118,color:i?'#ce91e8':'#17e5d6',name:i?'Balanço L/R':'Volume (dB)'};}
  const waveGroups=[];
  for(const param of ['ganho_db','balanco']){const g=geometry(param),pts=t.automacao?.[param]||[],active=param===autoParam;
   shape('rect',{x:68,y:g.top-8,width:712,height:134,fill:active?'#082630':'#101b2b',stroke:g.color,'stroke-opacity':active?.7:.3,rx:5});
   shape('text',{x:7,y:g.top-6,fill:g.color,'font-size':12,'font-weight':'bold'},g.i?'PAN':'VOL');
   const waves=shape('g',{'data-source-peaks':param,opacity:.22});waveGroups.push([waves,g]);
   for(let i=0;i<=4;i++){const v=g.hi-(g.hi-g.lo)*i/4,y=g.Y(v);shape('line',{x1:68,x2:780,y1:y,y2:y,stroke:'#345360','stroke-opacity':.6});shape('text',{x:7,y:y+4,fill:'#b2cbd6','font-size':9},Number(v.toFixed(1))+' '+g.unit)}
   for(let i=0;i<=10;i++){const x=X(span*i/10);shape('line',{x1:x,x2:x,y1:g.top,y2:g.base,stroke:'#345360','stroke-opacity':.6});if(!g.i)shape('text',{x,y:13,fill:'#cfdee6','font-size':10,'text-anchor':i===10?'end':i===0?'start':'middle'},(span*i/10000).toFixed(1)+'s')}
   const curve=pts.length?[{ms:0,valor:pts[0].valor},...pts,{ms:span,valor:pts.at(-1).valor}]:[{ms:0,valor:t[param]},{ms:span,valor:t[param]}];
   const line=curve.map((pt,i)=>(i?'L':'M')+X(pt.ms)+' '+g.Y(pt.valor)).join(' ');
   shape('path',{d:line+' L '+X(span)+' '+g.base+' L '+X(0)+' '+g.base+' Z',fill:g.color,opacity:.09});
   shape('path',{d:line,fill:'none',stroke:g.color,'stroke-width':active?3:2,'stroke-dasharray':pts.length?'0':'5 4'});
   if(!pts.length)shape('text',{x:765,y:g.base-5,fill:'#adc5d0','font-size':10,'text-anchor':'end'},'Fader fixo · sem pontos');
   function coords(e){const m=svg.getScreenCTM();if(!m)throw Error('Gráfico indisponível.');const a=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.inverse());return {ms:Math.max(0,Math.min(span,Math.round((a.x-68)/712*span))),valor:Math.max(g.lo,Math.min(g.hi,Math.round((g.hi-(a.y-g.top)/118*(g.hi-g.lo))/g.step)*g.step))}}
   for(const pt of pts){const picked=active&&pt.ms===autoPoint,c=shape('circle',{cx:X(pt.ms),cy:g.Y(pt.valor),r:picked?8:6,fill:picked?'#fff':g.color,stroke:picked?g.color:'#071820','stroke-width':2,tabindex:0,role:'button','aria-label':g.name+' ponto '+fmt(pt.ms)+' '+pt.valor+' '+g.unit,'data-point':pt.ms,'data-param':param});let movement=null;c.style.cursor='grab';
    c.onpointerdown=e=>{if(busy)return;e.stopPropagation();if(param!==autoParam){autoParam=param;autoPoint=pt.ms;drawAutomation();return}movement={x:e.clientX,y:e.clientY};c.setPointerCapture(e.pointerId)};
    c.onpointermove=e=>{if(!movement)return;const a=coords(e);c.setAttribute('cx',X(a.ms));c.setAttribute('cy',g.Y(a.valor));};
    c.onpointerup=e=>{if(!movement)return;const moved=Math.abs(e.clientX-movement.x)+Math.abs(e.clientY-movement.y)>3;movement=null;if(!moved){autoPoint=pt.ms;drawAutomation();return;}try{const a=coords(e);putPoint(a.ms,Number(a.valor.toFixed(4)),pt.ms)}catch(err){msg(err.message);drawAutomation()}};
    c.onpointercancel=()=>{movement=null;drawAutomation()};c.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();autoParam=param;autoPoint=pt.ms;drawAutomation()}};
   }
  }
  svg.onpointerdown=e=>{if(busy||e.target!==svg)return;try{const a=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());if(a.x<68||a.x>780||a.y<24||a.y>296)return;const param=a.y<166?'ganho_db':'balanco',g=geometry(param);if(a.y<g.top||a.y>g.base)return;if(param!==autoParam){autoParam=param;autoPoint=null;drawAutomation();return}const at=Math.max(0,Math.min(span,Math.round((a.x-68)/712*span))),val=Math.max(g.lo,Math.min(g.hi,Math.round((g.hi-(a.y-g.top)/118*(g.hi-g.lo))/g.step)*g.step));putPoint(at,Number(val.toFixed(4)))}catch(err){msg(err.message)}};
  const clips=p.clips.filter(c=>c.pista===t.id&&!c.warp?.length);for(const c of clips){getAutoPeaks(c).then(j=>{if(!j||!waveGroups[0][0].isConnected)return;for(const [parent,g] of waveGroups){const mid=(g.top+g.base)/2;let d='';for(let i=0;i<j.picos.length;i++){const source=(i+.5)/j.picos.length*j.duracao*1000;if(source<c.recorte_ms||source>=c.recorte_ms+c.duracao_ms)continue;const x=X(c.inicio_ms+source-c.recorte_ms),height=j.picos[i]*50;d+='M'+x.toFixed(2)+' '+(mid-height).toFixed(2)+'V'+(mid+height).toFixed(2)+' ';}if(d)shape('path',{d,stroke:g.color,'stroke-width':1.5,fill:'none'},null,parent);}})}
}
function drawWarp(c, draft=null){
  const pts=draft||clone(c.warp?.length?c.warp:[{fonte_ms:0,destino_ms:0},{fonte_ms:c.duracao_ms,destino_ms:c.duracao_ms}]);
  q('warp-state').textContent=c.warp?.length?'Warp ativo · '+c.warp.length+' marcadores':'Sem warp · velocidade original';
  const box=q('warp-rows');box.replaceChildren();
  pts.forEach((pt,i)=>{
    const row=node('tr'),a=node('td'),b=node('td'),speed=node('td'),actions=node('td');
    const input=(key,label)=>{const e=node('input',null,'field');e.type='number';e.min=0;e.max=300;e.step='.001';e.style.width='90px';e.value=pt[key]/1000;e.disabled=i===0;e.dataset.warpKey=key;e.setAttribute('aria-label',label+' '+(i+1));e.oninput=()=>{updateWarpSpeeds();};return e;};
    a.append(input('fonte_ms','Origem relativa'));b.append(input('destino_ms','Destino relativo'));speed.dataset.warpSpeed='1';
    if(i!==0&&i!==pts.length-1)actions.append(button('Remover',()=>{try{const next=readWarp();next.splice(i,1);drawWarp(c,next);}catch(e){msg(e.message)}}));
    row.append(node('td',i===0?'Início':i===pts.length-1?'Fim':'M'+i),a,b,speed,actions);box.append(row);
  });
  updateWarpSpeeds();
}
function readWarp(){
  return [...q('warp-rows').rows].map(row=>{const val=k=>{const e=row.querySelector('[data-warp-key="'+k+'"]');if(e.value.trim()==='')throw Error('Preencha todos os tempos.');return ms(e.value,0,300000);};return {fonte_ms:val('fonte_ms'),destino_ms:val('destino_ms')};});
}
function updateWarpSpeeds(){
  try{const pts=readWarp();[...q('warp-rows').rows].forEach((row,i)=>{const s=row.querySelector('[data-warp-speed]');if(i===0){s.textContent='—';return;}const a=pts[i].fonte_ms-pts[i-1].fonte_ms,b=pts[i].destino_ms-pts[i-1].destino_ms;s.textContent=a>0&&b>0?(a/b).toFixed(2)+'×':'Inválido';});}catch(_){}
}
function checkWarp(pts,c,info){
  if(pts.length<2||pts.length>32||pts[0].fonte_ms!==0||pts[0].destino_ms!==0)throw Error('Warp exige início zero e 2–32 marcadores.');
  const last=pts.at(-1),len=last.destino_ms;
  if(c.inicio_ms+len>300000||c.recorte_ms+last.fonte_ms>info.duracao_ms||c.fade_in_ms+c.fade_out_ms>len)throw Error('Warp ultrapassa o arranjo, a fonte ou os fades.');
  for(let i=1;i<pts.length;i++){const a=pts[i].fonte_ms-pts[i-1].fonte_ms,b=pts[i].destino_ms-pts[i-1].destino_ms;if(a<20||b<20||a/b<.5||a/b>2||(a!==b&&Math.min(a,b)<250))throw Error('Intervalos crescentes, velocidade 0,5–2× e mínimo de 250 ms nos segmentos alterados.');}
  return len;
}
function fxOwner(){return [...p.pistas,...p.buses].find(t=>t.id===fxTarget)||p.pistas[0]}
function drawFx(){
  if(!q('fx-box'))return;
  const owner=fxOwner();fxTarget=owner.id;const isBus=p.buses.includes(owner);
  q('fx-target').replaceChildren(...p.pistas.map(t=>opt(t.id,'Pista · '+t.nome)),...p.buses.map(t=>opt(t.id,'Bus · '+t.nome)));q('fx-target').value=owner.id;
  q('fx-route').replaceChildren(opt('','Master direto'),...p.buses.map(b=>opt(b.id,b.nome)));q('fx-route').value=owner.bus||'';q('fx-route').disabled=isBus;
  q('fx-bus-name').disabled=!isBus;q('fx-bus-name').value=isBus?owner.nome:'';q('fx-bus-gain').disabled=!isBus;q('fx-bus-gain').value=isBus?owner.ganho_db:0;
  q('fx-bus-delete').disabled=!isBus;q('fx-bus-add').disabled=p.buses.length>=4;
  q('fx-tail').value=(p.tail_ms||0)/1000;
  const holder=q('fx-chain');holder.replaceChildren();
  const chain=owner.fx||[];q('fx-add').disabled=!Object.keys(fxCatalog).length||chain.length>=8;
  chain.forEach((e,i)=>{
    const box=node('div',null,'panel');box.style.padding='10px';
    const header=node('div',null,'row');header.style.flexWrap='wrap';
    const active=node('input');active.type='checkbox';active.checked=e.ativo;active.onchange=()=>edit(()=>{e.ativo=active.checked});
    const label=node('label',(i+1)+'. '+(fxCatalog[e.tipo]?.nome||e.tipo)+' ');label.prepend(active);header.append(label);
    const up=button('↑',()=>edit(()=>{[chain[i-1],chain[i]]=[chain[i],chain[i-1]]}));up.disabled=i===0;
    const down=button('↓',()=>edit(()=>{[chain[i],chain[i+1]]=[chain[i+1],chain[i]]}));down.disabled=i===chain.length-1;
    header.append(up,down,button('Remover',()=>edit(()=>{chain.splice(i,1)})));box.append(header);
    const row=node('div',null,'row');row.style.flexWrap='wrap';row.style.gap='8px';
    for(const [k,[def,lo,hi,step]] of Object.entries(fxCatalog[e.tipo]?.params||{})){
      const l=node('label',k+' ');l.append(field(e.params[k]??def,lo,hi,step,n=>edit(()=>{e.params[k]=n}),k));row.append(l);
    }
    if(e.tipo==='compressor'){const l=node('label','Chave '),s=node('select',null,'field');s.replaceChildren(opt('','Próprio sinal'),...p.pistas.filter(t=>t.id!==owner.id).map(t=>opt(t.id,t.nome+' (seco)')));s.value=e.chave||'';s.onchange=()=>edit(()=>{e.chave=s.value});l.append(s);row.append(l);}
    box.append(row);holder.append(box);
  });
  q('fx-status').textContent=chain.length+' efeitos · '+p.buses.length+' buses · '+(isBus?'grupo pós-soma':'pista pré-fader');
}
function setupFx(){
  q('fx-target').onchange=()=>{fxTarget=q('fx-target').value;drawFx()};
  q('fx-route').onchange=()=>edit(()=>{fxOwner().bus=q('fx-route').value});
  q('fx-bus-add').onclick=()=>edit(()=>{if(p.buses.length>=4)return;const b={id:uid(),nome:'Bus '+(p.buses.length+1),ganho_db:0,fx:[]};p.buses.push(b);fxTarget=b.id;});
  q('fx-bus-delete').onclick=()=>edit(()=>{const b=fxOwner();if(!p.buses.includes(b))return;for(const t of p.pistas)if(t.bus===b.id)t.bus='';p.buses=p.buses.filter(x=>x.id!==b.id);fxTarget=null;});
  q('fx-bus-name').onchange=()=>edit(()=>{const b=fxOwner();if(p.buses.includes(b))b.nome=q('fx-bus-name').value.trim().slice(0,120)||'Bus';});
  q('fx-bus-gain').onchange=()=>edit(()=>{const b=fxOwner();if(p.buses.includes(b))b.ganho_db=num(q('fx-bus-gain').value,-60,12);});
  q('fx-tail').onchange=()=>edit(()=>{p.tail_ms=ms(q('fx-tail').value,0,5000)});
  q('fx-add').onclick=()=>edit(()=>{const owner=fxOwner(),tipo=q('fx-type').value,spec=fxCatalog[tipo];if(!spec||owner.fx.length>=8)return;owner.fx.push({tipo,params:Object.fromEntries(Object.entries(spec.params).map(([k,v])=>[k,v[0]])),ativo:true,chave:''});});
  API().get('/api/arranjo/fx_catalogo').then(r=>{fxCatalog=r.efeitos||{};q('fx-type').replaceChildren(...Object.entries(fxCatalog).map(([k,v])=>opt(k,v.nome)));drawFx();}).catch(e=>msg('Catálogo FX indisponível: '+e.message));
}
function mount(target){
  if(root)return;root=target;p=blank();saved=snap();
  root.innerHTML='<style>#ar-timeline{overflow:auto;max-height:490px;background:var(--bg2);border:1px solid var(--line);border-radius:8px}.ar-track{display:flex;min-width:max-content;border-top:1px solid var(--line)}.ar-head{position:sticky;left:0;z-index:2;width:220px;flex:0 0 220px;padding:5px;background:var(--panel2);border-right:1px solid var(--line2)}.ar-head>input{width:100%;margin-bottom:4px}.ar-lane{position:relative;min-height:56px;flex:none;background-image:linear-gradient(90deg,var(--line) 1px,transparent 1px)}.ar-clip{position:absolute;height:25px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;border:1px solid var(--blue);background:#153d5e;color:#e7f4ff;border-radius:5px;font:12px system-ui;text-align:left;touch-action:none;cursor:grab;padding:2px 4px}.ar-clip.selected{border:2px solid var(--amber);background:#235783}.ar-clip:active{cursor:grabbing}#ar-fields{border:0;min-width:0;padding:14px}#ar-fields label{font-size:12px}</style><div class="panel-t">♫ Arranjador multifaixas · clips independentes</div><fieldset id="ar-fields" class="stack"><div class="row" style="gap:8px;flex-wrap:wrap"><input id="ar-title" class="field" maxlength="120" aria-label="Título do arranjo"><button class="btn sm" id="ar-new">Novo</button><select class="field" id="ar-projects" aria-label="Projetos salvos"></select><button class="btn sm" id="ar-open">Abrir</button><button class="btn pri sm" id="ar-save">Salvar projeto</button><button class="btn sm" id="ar-save-as">Salvar como novo</button><span class="lbl" id="ar-saved"></span></div><div class="row" style="gap:8px;flex-wrap:wrap"><button class="btn sm" id="ar-undo">↶ Desfazer</button><button class="btn sm" id="ar-redo">↷ Refazer</button><select class="field" id="ar-revisions" aria-label="Revisões anteriores"></select><button class="btn sm" id="ar-restore">Restaurar como rascunho</button><button class="btn sm" id="ar-track-add">＋ Pista</button><label>Zoom <input id="ar-zoom" type="range" min="20" max="160" step="20" value="40"></label><span class="lbl" id="ar-len"></span></div><div class="row" style="gap:8px;flex-wrap:wrap"><select id="ar-source" class="field" aria-label="Fonte de áudio" style="max-width:330px"></select><button id="ar-reload" class="btn sm">Atualizar acervo</button><select id="ar-target" class="field" aria-label="Pista de destino"></select><label>Posição (s) <input id="ar-add-pos" class="field" type="number" min="0" max="299.98" step=".01" value="0" style="width:90px"></label><button id="ar-add" class="btn pri sm">＋ Clip</button></div><div class="lbl">Arraste clips para deslocar no tempo; selecione para ajustar, dividir, duplicar ou trocar de pista. Sobreposições são somadas. Limites: 16 pistas, 48 clips, 5 minutos. Grade visual de segundos; arraste em passos de 10 ms.</div><div id="ar-timeline"></div><div id="ar-inspector" class="panel" style="padding:10px" hidden><b id="ar-clip-name"></b><div class="row" style="gap:8px;flex-wrap:wrap;margin-top:8px"><label>Pista <select class="field" id="ar-clip-track"></select></label>'+[['start','Posição'],['offset','Recorte fonte'],['duration','Duração'],['fadein','Fade in'],['fadeout','Fade out']].map(([id,label])=>'<label>'+label+' (s) <input class="field" type="number" min="0" step=".001" id="ar-'+id+'" style="width:85px"></label>').join('')+'<label>Ganho dB <input class="field" id="ar-clipgain" type="number" min="-60" max="12" step=".5" style="width:75px"></label><button class="btn pri sm" id="ar-apply">Aplicar clip</button></div><div class="row" style="gap:8px;flex-wrap:wrap;margin-top:8px"><label>Dividir após (s) <input id="ar-split-at" class="field" type="number" min=".02" step=".001" style="width:85px"></label><button class="btn sm" id="ar-split">Dividir</button><button class="btn sm" id="ar-duplicate">Duplicar depois</button><button class="btn sm" id="ar-delete">Excluir clip</button></div><details class="panel" id="ar-warp-box" style="padding:10px;margin-top:10px"><summary>Warp Markers · tempo sem mudar intencionalmente a altura</summary><div class="stack" style="padding-top:8px"><span class="lbl" id="ar-warp-state"></span><div class="lbl">Marque pares de tempo relativos ao início do recorte e do clip. O último destino define a nova duração. Velocidade 0,5–2× por segmento; mínimo de 250 ms para segmentos alterados. O motor preserva aproximadamente a altura, sem garantir alinhamento exato de transientes. Divisão desativada enquanto warp estiver ativo.</div><div style="overflow:auto"><table style="width:100%;text-align:left"><thead><tr><th>Marcador</th><th>Origem (s)</th><th>Destino (s)</th><th>Velocidade</th><th></th></tr></thead><tbody id="ar-warp-rows"></tbody></table></div><div class="row" style="gap:8px;flex-wrap:wrap"><button id="ar-warp-add" class="btn sm">＋ Marcador no maior intervalo</button><button id="ar-warp-apply" class="btn pri sm">Aplicar warp</button><button id="ar-warp-reset" class="btn sm">Restaurar tempo original</button></div><span class="lbl">Mudanças na tabela só entram no projeto ao aplicar. Use desfazer/refazer após aplicar.</span></div></details></div><details class="panel" id="ar-auto-box" style="padding:12px"><summary>Automação de parâmetros · volume e balanço</summary><div class="stack" style="padding-top:10px"><div class="row" style="gap:8px;flex-wrap:wrap"><label>Pista <select class="field" id="ar-auto-track"></select></label><label>Parâmetro <select class="field" id="ar-auto-param"><option value="ganho_db">Volume (dB)</option><option value="balanco">Balanço L/R</option></select></label><span class="lbl" id="ar-auto-state"></span></div><svg id="ar-auto-svg" viewBox="0 0 800 190" aria-label="Curva de automação" style="width:100%;max-width:1000px;background:#0a0f1e;touch-action:none;cursor:crosshair;border-radius:8px"></svg><div class="row" style="gap:8px;flex-wrap:wrap"><label>Tempo (s) <input id="ar-auto-time" class="field" type="number" min="0" max="300" step=".001" style="width:90px"></label><label>Valor <input id="ar-auto-value" class="field" type="number" style="width:85px"></label><button class="btn pri sm" id="ar-auto-add">Adicionar ponto</button><button class="btn sm" id="ar-auto-update">Atualizar selecionado</button><button class="btn sm" id="ar-auto-remove">Remover selecionado</button><button class="btn sm" id="ar-auto-clear">Limpar curva</button></div><div class="lbl">Clique no gráfico para criar pontos e arraste para editar. Curvas absolutas da pista, interpolação linear em dB ou balanço; o primeiro e último valores se mantêm fora do intervalo. Sem pontos, vale o fader fixo. A curva não se move junto do clip.</div></div></details><details id="ar-fx-box" class="panel" style="padding:12px"><summary>FX · efeitos, buses de grupo e sidechain</summary><div class="stack" style="padding-top:10px"><div class="row" style="gap:8px;flex-wrap:wrap"><label>Editar <select id="ar-fx-target" class="field"></select></label><label>Destino da pista <select id="ar-fx-route" class="field"></select></label><button id="ar-fx-bus-add" class="btn sm">＋ Bus</button><button id="ar-fx-bus-delete" class="btn sm">Excluir bus</button><label>Nome bus <input id="ar-fx-bus-name" class="field" maxlength="120"></label><label>Ganho bus dB <input id="ar-fx-bus-gain" class="field" type="number" min="-60" max="12" step=".5" style="width:75px"></label></div><div class="row" style="gap:8px;flex-wrap:wrap"><select id="ar-fx-type" class="field"></select><button id="ar-fx-add" class="btn pri sm">＋ Efeito</button><label>Cauda global (s) <input id="ar-fx-tail" class="field" type="number" min="0" max="5" step=".01" style="width:80px"></label><span id="ar-fx-status" class="lbl"></span></div><div id="ar-fx-chain" class="stack"></div><div class="lbl">Clips → soma seca → FX da pista → automação/fader → bus opcional → FX e ganho do bus → master. Chave sidechain usa sinal seco da pista ativa; mudo/solo exclui a chave. Até 8 efeitos por cadeia e 4 buses, sem roteamento recursivo. Render offline; caudas são limitadas à duração do projeto mais a extensão escolhida. Limitador de pico de amostra, não true peak.</div></div></details><div class="row" style="gap:8px;flex-wrap:wrap"><label><input type="checkbox" id="ar-register" checked> Salvar render na Biblioteca</label><button class="btn pri" id="ar-render">Renderizar / pré-escutar</button><a class="btn sm" id="ar-download" hidden download>⬇ WAV float</a></div><audio id="ar-audio" controls style="width:100%"></audio><div class="lbl">Render 48 kHz float32, sem limitador automático; alerta acima de 0 dBFS. A prévia é o render real, não reprodução de clips em tempo real.</div></fieldset><div id="ar-status" role="status" class="lbl" style="padding:0 14px 12px"></div>';
  buildAutomationLayout();
  q('auto-track').onchange=()=>{autoTrack=q('auto-track').value;autoPoint=null;drawAutomation();};
  q('auto-param').onchange=()=>{autoParam=q('auto-param').value;autoPoint=null;drawAutomation();};
  const numericPoint=old=>{try{const [lo,hi]=autoBounds[autoParam];putPoint(ms(q('auto-time').value,0,300000),num(q('auto-value').value,lo,hi),old)}catch(e){msg(e.message)}};
  q('auto-add').onclick=()=>numericPoint(null);
  q('auto-update').onclick=()=>{if(autoPoint!==null)numericPoint(autoPoint)};
  q('auto-remove').onclick=()=>{const t=automationTrack();edit(()=>{t.automacao={...(t.automacao||{}),[autoParam]:points(t).filter(x=>x.ms!==autoPoint)};autoPoint=null;});};
  q('auto-clear').onclick=()=>{const t=automationTrack();edit(()=>{t.automacao={...(t.automacao||{}),[autoParam]:[]};autoPoint=null;});};
  setupFx();
  q('title').onchange=()=>edit(()=>{p.titulo=q('title').value.trim()||'Novo arranjo'});
  q('undo').onclick=()=>changeHistory(undo,redo);q('redo').onclick=()=>changeHistory(redo,undo);
  q('zoom').oninput=()=>{px=Number(q('zoom').value);draw()};
  q('new').onclick=async()=>{if(dirty()&&!await window.ORFEUDialog.confirm('Descartar rascunho não salvo?'))return;p=blank();autoTrack=null;autoPoint=null;pid=null;rev=0;hist=[];undo=[];redo=[];selected=null;saved=snap();invalidate();revisions();draw();q('projects').value='';};
  q('open').onclick=async()=>{const id=q('projects').value;if(!id)return;if(dirty()&&!await window.ORFEUDialog.confirm('Descartar rascunho não salvo?'))return;task(async()=>{loadDoc(await API().get('/api/arranjo/projetos/'+id));msg('Projeto recuperado.');});};
  const save=asNew=>task(async()=>{const d=await API().post('/api/arranjo/salvar',{id:asNew?null:pid,rev:asNew?0:rev,projeto:p});p=normalizeProject(clone(d.projeto));pid=d.id;rev=d.rev;hist=d.historico;saved=snap();revisions();await listProjects();msg('Projeto salvo em disco.');});
  q('save').onclick=()=>save(false);q('save-as').onclick=()=>save(true);
  q('restore').onclick=()=>{const h=hist.find(x=>String(x.rev)===q('revisions').value);if(h)edit(()=>{p=normalizeProject(clone(h.projeto));selected=null;autoTrack=null;autoPoint=null;});};
  q('track-add').onclick=()=>edit(()=>{if(p.pistas.length<16)p.pistas.push(track('Pista '+(p.pistas.length+1)));});
  q('reload').onclick=()=>task(listSources);
  q('add').onclick=()=>task(async()=>{if(p.clips.length>=48)throw Error('Limite de clips.');const start=ms(q('add-pos').value,0,299980);const info=await API().post('/api/arranjo/fonte',{url:q('source').value});const old=clone(p);const c=makeClip(info,q('target').value,start);p.clips.push(c);selected=c.id;undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();msg(c.duracao_ms<info.duracao_ms?'Clip importado e limitado ao espaço restante do arranjo. Ajuste o recorte no inspetor.':'Clip importado.');});
  q('apply').onclick=()=>{const c=clip();if(!c)return;task(async()=>{const info=await API().post('/api/arranjo/fonte',{url:c.url});if(info.identidade!==c.identidade)throw Error('Fonte alterada. Reimporte.');const start=ms(q('start').value,0,299980),off=ms(q('offset').value,0,info.duracao_ms-20),len=ms(q('duration').value,20,300000);const fi=ms(q('fadein').value,0,len),fo=ms(q('fadeout').value,0,len);if(start+len>300000||off+(c.warp?.length?c.warp.at(-1).fonte_ms:len)>info.duracao_ms||fi+fo>len||(c.warp?.length&&len!==c.duracao_ms))throw Error('Recorte, fades ou posição fora dos limites.');const old=clone(p);Object.assign(c,{pista:q('clip-track').value,inicio_ms:start,recorte_ms:off,duracao_ms:len,fade_in_ms:fi,fade_out_ms:fo,ganho_db:num(q('clipgain').value,-60,12)});undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();msg('Clip atualizado.');});};
  q('split').onclick=()=>edit(()=>{const c=clip();if(!c)return;if(c.warp?.length)throw Error('Remova o warp antes de dividir este clip.');if(p.clips.length>=48)throw Error('Limite de clips.');const at=ms(q('split-at').value,20,c.duracao_ms-20);if(at<c.fade_in_ms||at>c.duracao_ms-c.fade_out_ms)throw Error('Divida fora dos fades para preservar a curva.');const right={...c,id:uid(),inicio_ms:c.inicio_ms+at,recorte_ms:c.recorte_ms+at,duracao_ms:c.duracao_ms-at,fade_in_ms:0};c.duracao_ms=at;c.fade_out_ms=0;p.clips.push(right);selected=right.id;});
  q('duplicate').onclick=()=>edit(()=>{const c=clip();if(!c)return;if(p.clips.length>=48||c.inicio_ms+2*c.duracao_ms>300000)throw Error('Duplicação excede limites.');const x={...c,id:uid(),inicio_ms:c.inicio_ms+c.duracao_ms};p.clips.push(x);selected=x.id;});
  q('warp-add').onclick=()=>{const c=clip();if(!c)return;try{const pts=readWarp();if(pts.length>=32)throw Error('Limite de marcadores.');let best=-1,span=0;for(let i=1;i<pts.length;i++){const a=pts[i].fonte_ms-pts[i-1].fonte_ms,b=pts[i].destino_ms-pts[i-1].destino_ms;if(Math.min(a,b)>span){best=i;span=Math.min(a,b);}}if(span<40)throw Error('Nenhum intervalo disponível.');const a=pts[best-1],b=pts[best];pts.splice(best,0,{fonte_ms:Math.round((a.fonte_ms+b.fonte_ms)/2),destino_ms:Math.round((a.destino_ms+b.destino_ms)/2)});drawWarp(c,pts);}catch(e){msg(e.message)}};
  q('warp-apply').onclick=()=>{const c=clip();if(!c)return;task(async()=>{const pts=readWarp(),info=await API().post('/api/arranjo/fonte',{url:c.url});if(info.identidade!==c.identidade)throw Error('Fonte alterada. Reimporte.');const len=checkWarp(pts,c,info),old=clone(p);c.warp=pts;c.duracao_ms=len;undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();msg('Warp aplicado ao projeto. Renderize para escutar.');});};
  q('warp-reset').onclick=()=>edit(()=>{const c=clip();if(!c||!c.warp?.length)return;const len=c.warp.at(-1).fonte_ms;if(c.inicio_ms+len>300000||c.fade_in_ms+c.fade_out_ms>len)throw Error('Ajuste posição ou fades antes de restaurar.');c.duracao_ms=len;c.warp=[];});
  q('delete').onclick=()=>edit(()=>{p.clips=p.clips.filter(c=>c.id!==selected);selected=null;});
  q('render').onclick=()=>task(async()=>{msg('Renderizando PCM…');window.ORFEUStopMixer?.();stop();const r=await API().post('/api/arranjo/render',{projeto:p,biblioteca:q('register').checked});q('audio').src=r.url;q('download').href=r.url;q('download').hidden=false;msg('Render pronto: '+r.duracao_s.toFixed(3)+' s · '+r.clips_renderizados+' clips · '+(r.acima_0_dbfs?'ATENÇÃO: pico acima de 0 dBFS; reduza ganhos antes de exportar PCM inteiro.':'pico '+(r.pico_amostra>0?(20*Math.log10(r.pico_amostra)).toFixed(1)+' dBFS':'silêncio')));});
  q('audio').onplay=()=>{window.ORFEUStopMixer?.();window.ORFEUMidi?.stop();window.ORFEULoops?.stop();};
  window.addEventListener('beforeunload',e=>{if(dirty()){e.preventDefault();e.returnValue='';}});
  revisions();draw();task(async()=>{await listProjects();await listSources();});
}
function importTemporal(project){if(!root||busy||!project||!Array.isArray(project.pistas)||!Array.isArray(project.clips))return false;const old=clone(p);p=clone(project);selected=null;undo.push(old);if(undo.length>50)undo.shift();redo=[];invalidate();draw();msg('Plano temporal importado exatamente; desfazer disponível. Sem render ou salvamento automático.');return true}
return {mount,importStems,importTemporal,stop,focusAuto,readyForImport:()=>!!root&&!busy};
})();

