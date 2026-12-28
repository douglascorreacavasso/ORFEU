(function(){'use strict';
const C=window.CAIN_CREATIVE,$=id=>document.getElementById(id),NS='http://www.w3.org/2000/svg',KEY='cain-studio-useful-brief-r5';
let result=null,selected=null,memory=C.freshMemory(),storageAvailable=true;try{let raw=localStorage.getItem(KEY);if(raw){let x=JSON.parse(raw);if(x.schema==='cain-useful-memory/1')memory=x;else throw Error('formato desconhecido')}}catch(e){storageAvailable=false}
const E=(tag,txt)=>{const q=document.createElement(tag);if(txt!==undefined)q.textContent=txt;return q};
const svg=(tag,attrs={})=>{const q=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))q.setAttribute(k,v);return q};
function label(root,t,x,y,size=12,fill='#dcebf5'){let n=svg('text',{x,y,'font-size':size,fill,'font-family':'Segoe UI,Arial'});n.textContent=t;root.append(n)}
const presets=C.presets();for(let i=0;i<presets.length;i++){let o=E('option',presets[i].title);o.value=i;$('preset').append(o)}
function change(){$('brief').value=JSON.stringify(presets[Number($('preset').value)],null,2);memoryView()}$('preset').onchange=change;
function memoryView(){let domain;try{domain=JSON.parse($('brief').value).domain}catch(_){}let n=memory.runs?.length||0;
 $('memory').textContent='Lotes únicos: '+n+'\n'+(storageAvailable?'Persistência local disponível':'Persistência indisponível; exporte o resultado')+'\n'+C.rankMemory(memory,domain).map(x=>'Estratégia '+(x.strategy+1)+' · tentadas '+x.tried+' · válidas '+x.valid).join('\n')}
function draw(item){selected=item;const a=item.candidate,svgRoot=svg('svg',{viewBox:'0 0 720 460',role:'img','aria-label':'Protótipo '+a.domain});
 if(a.domain==='layout'){const [bg,fg,ac]=C.PALETTES[a.palette];svgRoot.append(svg('rect',{x:0,y:0,width:720,height:460,fill:bg}));let sx=680/a.w,sy=420/a.h,labels={header:'Cabeçalho',nav:'Navegação',primary:'Área principal',detail:'Detalhes',insight:'Indicadores',action:'Ação',footer:'Rodapé'};
 for(const q of a.rects){const x=20+q.x*sx,y=20+q.y*sy,w=q.w*sx,h=q.h*sy;svgRoot.append(svg('rect',{x:x+2,y:y+2,width:w-4,height:h-4,rx:6,fill:q.id==='action'?ac:bg,stroke:ac,'stroke-width':q.id==='primary'?3:1.4}));label(svgRoot,labels[q.id],x+10,y+23,Math.min(15,sy*.45),q.id==='action'?bg:fg);if(q.id==='primary'&&h>90){svgRoot.append(svg('rect',{x:x+16,y:y+42,width:w-32,height:h-60,fill:ac,opacity:.17,rx:8}));}}
 }else if(a.domain==='level'){let sx=660/a.w,sy=400/a.h;for(let y=0;y<a.h;y++)for(let x=0;x<a.w;x++)svgRoot.append(svg('rect',{x:30+x*sx,y:25+y*sy,width:sx-1,height:sy-1,fill:a.grid[y][x]?'#547188':'#172d39',rx:1}));for(const [p,color,t] of [[a.start,'#60dfc7','S'],[a.goal,'#f5c273','G']]){svgRoot.append(svg('rect',{x:30+p[0]*sx,y:25+p[1]*sy,width:sx-1,height:sy-1,fill:color,rx:3}));label(svgRoot,t,30+p[0]*sx+sx/3,25+p[1]*sy+sy*.65,16,'#091722')}}
 else{let by=new Map(a.positions.map(n=>[n.id,n])),x=n=>60+n.x*600,y=n=>40+n.y*380;
 for(const [i,j] of a.edges){let p=by.get(i),q=by.get(j);svgRoot.append(svg('line',{x1:x(p),y1:y(p),x2:x(q),y2:y(q),stroke:'#5ce1c6','stroke-width':2}));let dx=x(q)-x(p),dy=y(q)-y(p),d=Math.hypot(dx,dy)||1;let px=x(q)-dx/d*22,py=y(q)-dy/d*22;svgRoot.append(svg('circle',{cx:px,cy:py,r:3,fill:'#f7c36a'}))}
 for(const n of a.positions){svgRoot.append(svg('rect',{x:x(n)-43,y:y(n)-16,width:86,height:32,rx:7,fill:'#254459',stroke:'#5ce1c6'}));label(svgRoot,n.label.slice(0,13),x(n)-37,y(n)+4,10)}}
 $('preview').replaceChildren(svgRoot);$('verification').textContent=JSON.stringify({valid:item.assessment.valid,utility:item.assessment.score,violations:item.assessment.violations,metrics:item.assessment.metrics,strategy:item.candidate.strategy+1},null,2)}
function metrics(res){let vals=[['Avaliações reais',res.metrics.oracleCalls],['Viáveis distintas',res.unique_feasible],['Opções úteis',res.useful_options],['Melhor utilidade',res.metrics.best],['Diversidade seleção',res.metrics.portfolioDiversity]];$('metrics').replaceChildren(...vals.map(([k,v])=>{let d=E('div');d.className='metric';d.append(E('small',k),E('b',v));return d}))}
$('run').onclick=()=>{const btn=$('run');btn.disabled=true;$('status').textContent='Validando candidatos...';setTimeout(()=>{try{
 selected=null;result=C.solve(JSON.parse($('brief').value),Number($('seed').value),Number($('budget').value),memory,$('guided').checked);metrics(result);$('choices').replaceChildren();$('preview').replaceChildren(E('p','Nenhum candidato passou os critérios de utilidade.'));
 for(let i=0;i<result.portfolio.length;i++){let b=E('button','Alternativa '+(i+1)+' · '+result.portfolio[i].assessment.score);b.onclick=()=>{for(const t of $('choices').children)t.classList.remove('active');b.classList.add('active');draw(result.portfolio[i])};$('choices').append(b);if(i===0)b.click()}
 const m=C.learn(memory,result);memory=m.memory;if(storageAvailable)try{localStorage.setItem(KEY,JSON.stringify(memory))}catch(e){storageAvailable=false}memoryView();
 $('status').textContent=result.abstained?'Abstenção: nenhum candidato útil.':('Concluído: '+result.portfolio.length+' alternativas · '+result.budget+' avaliações · '+(m.added?'experiência registrada':'experiência repetida ou limite de memória'));
 $('export').disabled=!selected;$('export-svg').disabled=!selected;
 }catch(e){$('status').textContent='Pedido rejeitado: '+e.message;$('choices').replaceChildren();$('preview').replaceChildren(E('p','Sem resultado válido'));$('metrics').replaceChildren();$('verification').textContent='';result=null;selected=null;$('export').disabled=true;$('export-svg').disabled=true}finally{btn.disabled=false}},16)};
function download(name,data,type){let url=URL.createObjectURL(new Blob([data],{type}));let a=E('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
$('export').onclick=()=>{if(!result||!selected)return;download('CAIN-alternativa-validada.json',JSON.stringify({brief:result.brief,selected,alternatives:result.portfolio,metrics:result.metrics},null,2),'application/json')};
$('export-svg').onclick=()=>{const p=$('preview').querySelector('svg');if(p&&selected)download('CAIN-esboco.svg',new XMLSerializer().serializeToString(p),'image/svg+xml')};
change();memoryView();
})();
