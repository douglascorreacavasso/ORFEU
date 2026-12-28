// CAIN R13 · Infraestrutura Codex. Busca em espaços de hipóteses alternativos.
(function(root,factory){
 if(typeof module==='object'&&module.exports)module.exports=factory(require('./cain'));
 else root.Cain13=factory(root.Cain12)
})(globalThis,function(K){
'use strict';
const ABC=Array.from('ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÇ');
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
function random(seed){let s=seed;return ()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296}}
function explore({engine,context,options,generate,verify}){
 const trace=[],priority=o=>engine?engine.graph.probabilidade('hipótese/'+context,o.name):.5;
 if(!options.length||options.length>128||options.some(x=>!Number.isFinite(x.cost)||x.cost<0))throw Error('Alternativas inválidas');
 const ordered=options.map(o=>({...o,priority:priority(o)})).sort((a,b)=>a.cost-b.cost||b.priority-a.priority);
 for(const o of ordered){
 const result=generate(o),test=verify(result,o);
 if(typeof test.ok!=='boolean')throw Error('Verificação sem decisão.');
 trace.push({name:o.name,cost:o.cost,prior:o.priority,...test});
 if(engine){engine.record('hipótese/'+context,o.name,test.ok,test.reason);engine.save()}
 if(test.ok)return {ok:true,trace,chosen:o,result}
 }
 return {ok:false,trace}
}
const dirs=[[1,0],[0,1],[-1,0],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
function transform(edges,k=0){
 const points=edges.flat().map(([x,y])=>{if(k&1)x=-x;if(k&2)y=-y;return k&4?[y,x]:[x,y]});
 const ax=Math.min(...points.map(p=>p[0])),ay=Math.min(...points.map(p=>p[1]));
 const norm=points.map(([x,y])=>[x-ax,y-ay]);
 return edges.map((_,i)=>norm.slice(2*i,2*i+2).sort()).sort()
}
const code=e=>e.map(([a,b])=>a.join('')+b.join('')).join('.');
const variants=e=>seq(8,k=>code(transform(e,k)));
const canonical=e=>variants(e).sort()[0];
const cache=new Map();
function catalog(diagonal,max){
 const key=diagonal+'-'+max;if(cache.has(key))return cache.get(key);
 let frontier=[[]],all=[],attempts=0;
 for(let length=1;length<=max;length++){
 const next=new Map();
 for(const e of frontier){
 const anchors=e.length?[...new Map(e.flat().map(p=>[p.join(),p])).values()]:[[0,0]];
 for(const [x,y] of anchors)for(const [u,v] of dirs.slice(0,diagonal?8:4)){
 const a=[x,y],b=[x+u,y+v];
 if(e.some(([p,q])=>p[0]+q[0]===a[0]+b[0]&&p[1]+q[1]===a[1]+b[1]))continue;
 attempts++;
 const child=e.concat([[a,b]]),id=canonical(child);
 if(!next.has(id))next.set(id,{id,edges:transform(child),parent:e.length?canonical(e):'',step:[a,b]})
 }}
 const entries=[...next.values()];all.push(...entries);frontier=entries.map(v=>v.edges)
 }
 const out={all,attempts};cache.set(key,out);return out
}
function describe(edges){
 const degree=new Map(),points=edges.flat();
 for(const p of points)degree.set(p.join(),(degree.get(p.join())||0)+1);
 const branch=[...degree.values()].some(x=>x>=3),loop=edges.length>=degree.size;
 const w=Math.max(...points.map(p=>p[0])),h=Math.max(...points.map(p=>p[1]));
 return {group:loop?'ciclo':branch?'ramo':'caminho',w,h,degree:[...degree.values()],diagonals:edges.filter(([[x,y],[u,v]])=>x!==u&&y!==v).length}
}
function select(all,n,seed,history=[],profile=[]){
 const rand=random(seed),past=new Set(history),pool=all.filter(x=>x.edges.length>=3&&!past.has(x.id)).map(x=>{
 const d=describe(x.edges),score=.25*Math.min(d.w,d.h)/Math.max(d.w,d.h)+.24*rand()+.1*(d.group==='ciclo')+.12*(profile[x.edges.length]||0)*d.diagonals;
 return {...x,...d,score,pieces:variants(x.edges).map(s=>s.split('.')),gap:1}
 });
 const chosen=[];
 while(chosen.length<n&&pool.length){
 pool.sort((a,b)=>(b.gap+.38*b.score)-(a.gap+.38*a.score));
 const z=pool.shift();chosen.push(z);
 const set=new Set(z.pieces[0]);
 for(const p of pool){
 for(const v of p.pieces){
 let common=0;for(const x of v)if(set.has(x))common++;
 p.gap=Math.min(p.gap,1-common/(set.size+v.length-common))
 }}
 }
 return chosen.map(({pieces,...x},i)=>({...x,letter:ABC[i]}))
}
function alphabet({seed=1,engine,history=[],profile=[],target=32,lockLength=false,lockAngle=false}={}){
 if(!Number.isInteger(target)||target<1||target>32)throw Error('Solicite de 1 a 32 sinais.');
 const prior=new Set(history),options=[
 {name:'Até 4 traços ortogonais',cost:0,max:4},
 {name:'Permitir um quinto traço',cost:1,max:5},
 {name:'Aceitar diagonais',cost:1,max:4,diagonal:true},
 {name:'Aceitar diagonais e um quinto traço',cost:2,max:5,diagonal:true}];
 const run=explore({engine,context:'alfabeto',options:options.filter(o=>(!lockLength||o.max<=4)&&(!lockAngle||!o.diagonal)),generate:o=>catalog(!!o.diagonal,o.max),
 verify:z=>{
 const available=z.all.filter(x=>x.edges.length>=3&&!prior.has(x.id)).length;
 return {ok:available>=target,available,total:z.all.filter(x=>x.edges.length>=3).length,reason:available+' disponíveis para '+target}
 }});
 if(!run.ok)return run;
 const signs=select(run.result.all,target,seed,history,profile);
 const dict=new Map(run.result.all.map(x=>[x.id,x]));
 for(const letter of signs){
 let p=letter;letter.lineage=[];
 while(p){letter.lineage.unshift(p.edges);p=dict.get(p.parent)}
 }
 return {ok:true,seed,trace:run.trace,chosen:run.chosen,signs}
}
function glyph(g,x,y,size,color='#8bead2'){
 const e=g.edges,d=describe(e),u=(size*.69)/Math.max(d.w,d.h),ox=x+(size-u*d.w)/2,oy=y+(size-u*d.h)/2;
 return '<path stroke="'+color+'" stroke-width="'+Math.max(1.4,size*.053)+'" stroke-linecap="round" fill="none" d="'+e.map(([[a,b],[c,d]])=>'M'+(ox+u*a)+' '+(oy+u*b)+'L'+(ox+u*c)+' '+(oy+u*d)).join('')+'"/>'
}
function sheet(a){
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 548" width="100%"><rect width="960" height="548" fill="#071421"/>'+a.signs.map((g,i)=>{
 const x=120*(i%8),y=136*Math.floor(i/8);
 return '<g><rect x="'+(x+5)+'" y="'+(y+5)+'" width="110" height="126" rx="12" fill="#102435"/>'+glyph(g,x+12,y+3,96,({ramo:'#ffbd78',ciclo:'#c6acff',caminho:'#83e9d3'})[g.group])+'<text x="'+(x+60)+'" y="'+(y+118)+'" text-anchor="middle" fill="#d4e4ee" font-family="Segoe UI,sans-serif" font-size="17">'+g.letter+'</text></g>'
 }).join('')+'</svg>'
}
function word(a,text){
 const letters=Array.from(text.normalize('NFC').toUpperCase());
 if(!letters.length||letters.length>96)throw Error('Use de 1 a 96 letras.');
 const width=Math.min(12,letters.length)*72;
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+width+' '+Math.ceil(letters.length/12)*76+'" width="100%"><rect width="100%" height="100%" fill="#071421"/>'+letters.map((c,i)=>{
 if(c===' ')return '';
 const g=a.signs.find(t=>t.letter===c);if(!g)throw Error('Use A–Z, Á, É, Í, Ó, Ú, Ç e espaço.');
 return glyph(g,(i%12)*72,Math.floor(i/12)*76,72)
 }).join('')+'</svg>'
}
function pattern(a){
 return seq(8,j=>a.signs.slice(4*j,4*j+4).reduce((s,g)=>s+(g.diagonals+g.degree.filter(x=>x>2).length)/g.edges.length,0)/8)
}
// O teste final não participa da seleção da expressão.
function discover({pairs,engine,depth=3}){
 if(!Array.isArray(pairs)||pairs.length<12||pairs.length>128||pairs.some(a=>!Array.isArray(a)||a.length!==2||!a.every(x=>Number.isFinite(x)&&Math.abs(x)<=1e6)))throw Error('Use de 12 a 128 pares numéricos com módulo até um milhão.');
 if(!Number.isInteger(depth)||depth<1||depth>4)throw Error('Profundidade inválida.');
 const cut=pairs.length-Math.ceil(pairs.length/4),train=pairs.slice(0,cut),hidden=pairs.slice(cut);
 if(new Set(pairs.map(a=>a[0])).size!==pairs.length)throw Error('Forneça valores de x distintos.');
 const X=train.map(a=>a[0]),Y=train.map(a=>a[1]),avg=a=>a.reduce((s,x)=>s+x,0)/a.length,scale=Math.max(1,...Y.map(Math.abs)),ym=avg(Y);
 const ops=[
 ['quadrado',x=>x*x,s=>'('+s+')**2'],
 ['seno',Math.sin,s=>'Math.sin('+s+')'],
 ['cosseno',Math.cos,s=>'Math.cos('+s+')'],
 ['módulo',Math.abs,s=>'Math.abs('+s+')'],
 ['dobro',x=>x*2,s=>'(2*'+s+')'],
 ['somar um',x=>x+1,s=>'('+s+'+1)'],
 ['multiplicar por x',(z,x)=>z*x,s=>'('+s+'*x)'],
 ['somar x',(z,x)=>z+x,s=>'('+s+'+x)'],
 ['diferença de x',(z,x)=>z-x,s=>'('+s+'-x)']
 ];
 const root={expr:'x',eval:x=>x,steps:[]};
 let pool=[root],tested=0;
 function score(p){
 const values=X.map(p.eval),mean=avg(values);
 if(values.some(x=>!Number.isFinite(x)||Math.abs(x)>1e15))return null;
 const variance=avg(values.map(x=>(x-mean)**2));
 const slope=variance<1e-20?0:avg(values.map((x,i)=>(x-mean)*(Y[i]-ym)))/variance;
 const b=+(ym-slope*mean).toPrecision(13),a=+slope.toPrecision(13);
 const predict=x=>a*p.eval(x)+b;
 const err=Math.max(...X.map((x,i)=>Math.abs(predict(x)-Y[i])))/scale;
 return {...p,err,predict,formula:'('+a+')*('+p.expr+') + ('+b+')'}
 }
 const seen=new Set(),trace=[];
 function next(prev){
 const rows=[];
 for(const p of prev)for(const [name,fn,expr] of ops){
 const q={steps:[...p.steps,name],expr:expr(p.expr),eval:x=>fn(p.eval(x),x)};
 const key=X.map(x=>q.eval(x).toPrecision(10)).join('/');
 if(seen.has(key))continue;seen.add(key);rows.push(q)
 }
 return rows
 }
 const priority=p=>engine?engine.graph.probabilidade('compor fórmula',p.steps.join(' / ')):.5;
 const search=explore({engine,context:'profundidade',options:seq(depth+1,n=>({cost:n,name:n?'Combinar até '+n+' operações':'Só reta'})),
 generate:o=>{
 if(o.cost)pool=next(pool);
 const ranked=pool.map(q=>({q,priority:priority(q)})).sort((a,b)=>b.priority-a.priority);
 let best=null;for(const {q} of ranked){
 const z=score(q);tested++;if(z&&(!best||z.err<best.err))best=z;
 if(best&&best.err<1e-9)break
 }return best
 },verify:z=>({ok:!!z&&z.err<=1e-8,reason:z?'erro relativo no treino '+z.err.toExponential(2):'sem expressão estável',tested})});
 if(!search.ok)return {ok:false,trace:search.trace,tested,reason:'Nenhum ajuste no orçamento. Isso não demonstra impossibilidade.'};
 const w=search.result,check=hidden.map(([x,y])=>({x,y,pred:w.predict(x)})),ok=check.every(a=>Number.isFinite(a.pred)&&Math.abs(a.pred-a.y)<=1e-7*scale);
 const recipe=w.steps.join(' / ')||'reta';
 if(engine){engine.record('compor fórmula',recipe,ok,ok?'generalizou':'falha em dados reservados');engine.save()}
 return {ok,recipe,formula:w.formula,js:ok?'function transformar(x){return '+w.formula+'}':null,trace:search.trace,check,tested,reason:ok?'Previsão confirmada':'Hipótese rejeitada no teste reservado'};
}

return {discover,explore,alphabet,canonical,catalog,describe,pattern,glyph,word,sheet,ABC}
});
