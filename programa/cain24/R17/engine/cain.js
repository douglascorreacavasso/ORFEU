// CAIN 12 · núcleo local. Infraestrutura Codex. Sem execução de código fornecido pelo usuário.
(function(root,factory){
 if(typeof module==='object'&&module.exports)module.exports=factory(require('../motores/grafo_aprendizado'),require('../motores/creative_briefs'));
 else root.Cain12=factory(root.GrafoAprendizado,root.CAIN_CREATIVE)
})(globalThis,function(Graph,C){
'use strict';
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)),avg=a=>a.reduce((s,x)=>s+x,0)/a.length,clip=x=>Math.max(0,Math.min(1,x)),round=x=>+x.toFixed(6);
const labels=['desenho','site','fase','fórmula','código','áudio'];
const names=['inversão','contraste','suavização','diferença','espelho','intercalação','rotação','produto'];
function op(v,j){
 return v.map((x,i)=>{const l=v[(i+7)%8],r=v[(i+1)%8];
 return [1-x,x*x,(l+x+r)/3,Math.abs(x-l),v[7-i],v[(4*(i%2)+(i>>1))],v[(i+3)%8],x*r][j]})
}
function transfer(v,p){return p.reduce((a,i)=>op(a,i),v).map(round)}
function distance(a,b){return avg(a.map((x,i)=>Math.abs(x-b[i])))}
function route(t){
 const s=t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
 return [/desenh|ilustr|arte |logotipo|pintur/,/site|pagina|landing|web/,/jogo|fase|labirinto|mapa/,/formul|equacao|matematic/,/codigo|javascript|funcao|programar/,/audio|voz|som|pico|sinal/].map((r,i)=>r.test(s)?labels[i]:null).find(Boolean)
}
const basis=[
 ['x',x=>x],['(x*x)',x=>x*x],['(x*x*x)',x=>x*x*x],['Math.abs(x)',Math.abs],
 ['Math.sin(x)',Math.sin],['Math.cos(x)',Math.cos],['Math.sqrt(Math.abs(x))',x=>Math.sqrt(Math.abs(x))],
 ['(1/(1+x*x))',x=>1/(1+x*x)],['Math.log1p(Math.abs(x))',x=>Math.log1p(Math.abs(x))]
];
function fit(train,ids){
 const rows=train.map(([x])=>[1,...ids.map(i=>basis[i][1](x))]),n=ids.length+1;
 const m=seq(n,i=>seq(n+1,j=>avg(rows.map((r,k)=>r[i]*(j<n?r[j]:train[k][1])))));
 for(let i=0;i<n;i++){
 let k=i;for(let j=i+1;j<n;j++)if(Math.abs(m[j][i])>Math.abs(m[k][i]))k=j;
 [m[i],m[k]]=[m[k],m[i]];const d=m[i][i];if(Math.abs(d)<1e-10)return null;
 m[i]=m[i].map(x=>x/d);
 for(let j=0;j<n;j++)if(j!==i){const f=m[j][i];m[j]=m[j].map((x,l)=>x-f*m[i][l])}
 }
 const w=m.map(r=>+r[n].toPrecision(12));if(!w.every(Number.isFinite))return null;
 const calc=x=>w[0]+ids.reduce((s,id,i)=>s+w[i+1]*basis[id][1](x),0);
 const eq=[String(w[0]),...ids.map((id,i)=>'('+w[i+1]+')*'+basis[id][0])].join(' + ');
 return {calc,eq,w}
}
function synthesize(pairs,engine,domain='fórmula'){
 if(!Array.isArray(pairs)||pairs.length<8||pairs.length>512||pairs.some(r=>!Array.isArray(r)||r.length!==2||!r.every(x=>Number.isFinite(x)&&Math.abs(x)<=1e6)))throw Error('Informe de 8 a 512 pares x,y finitos com módulo até um milhão.');
 const cut=pairs.length-Math.max(2,Math.ceil(pairs.length*.25)),train=pairs.slice(0,cut),test=pairs.slice(cut);
 if(new Set(train.map(a=>a[0])).size<5||test.some(([x])=>train.some(a=>a[0]===x)))throw Error('Use pelo menos cinco valores de x no treino e reserve outros para o teste final.');
 const scale=Math.max(1,...train.map(r=>Math.abs(r[1]))),ctx='ajuste/'+domain;
 // Compare a forma dos dados de treino. Use poucos palpites da memória antes da ordem simples.
 const sorted=train.slice().sort((a,b)=>a[0]-b[0]);
 const slope=sorted.slice(1).map(([x,y],i)=>(y-sorted[i][1])/(x-sorted[i][0]||1));
 const curve=slope.slice(1).map((v,i)=>v-slope[i]);
 const signs=a=>new Set(a.filter(x=>Math.abs(x)>1e-8).map(Math.sign)).size;
 const signature=ctx+'/forma/'+signs(slope)+'/'+signs(curve)+'/'+signs(curve.slice(1).map((x,i)=>x-curve[i]));

 const pool=[];function enumerate(ids,start){if(ids.length)pool.push(ids);if(ids.length<3)for(let i=start;i<basis.length;i++)enumerate([...ids,i],i+1)}
 enumerate([],0);
 const key=ids=>'termos '+ids.join('-');
 const pref=new Map(pool.map(ids=>[ids,engine?(.65*engine.graph.probabilidade(signature,key(ids))+.35*engine.graph.probabilidade(ctx,key(ids))):.5]));
 const hints=pool.filter(t=>pref.get(t)>.55).sort((a,b)=>pref.get(b)-pref.get(a)||a.length-b.length).slice(0,3);
 pool.sort((a,b)=>a.length-b.length||(pref.get(a)<.49)-(pref.get(b)<.49));
 pool.splice(0,pool.length,...hints,...pool.filter(t=>!hints.includes(t)));
 const trials=[];let best;
 for(const ids of pool){
 const f=fit(train,ids);if(!f)continue;
 const loss=avg(train.map(([x,y])=>Math.abs(f.calc(x)-y)))/scale;
 const cost=loss+ids.length*1e-9;
 trials.push({id:key(ids),loss});
 if(!best||cost<best.cost)best={...f,cost,loss,ids};
 if(loss<1e-10&&f.w.slice(1).every(x=>Math.abs(x)>1e-9))break
 }
 if(!best)throw Error('Sem ajuste estável.');
 const check=test.map(([x,y])=>({x,y,obtido:best.calc(x)}));
 const error=Math.max(...check.map(r=>Math.abs(r.obtido-r.y)))/scale,ok=error<=1e-5&&best.loss<=1e-5;
 if(engine){
 for(const t of trials.filter(t=>t.loss>1e-5).slice(0,3))if(t.id!==key(best.ids))engine.record(ctx,t.id,false,'erro no treino');
 engine.record(ctx,key(best.ids),ok,ok?'teste reservado':'previsão rejeitada');
 engine.record(signature,key(best.ids),ok,'perfil da sequência')
 }
 return {domain,ok,error,trainError:best.loss,fingerprint:[-3.62,-1.25,-.33,.5,1.71,2.88,5.4].map(x=>+best.calc(x).toPrecision(8)),trainCount:cut,check,attempts:trials.length,first:trials[0].id,recipe:key(best.ids),formula:best.eq,js:'function transformar(x) { return '+best.eq+'; }'}
}
function detect(samples,rate=16000,mode=0){
 if(!samples||samples.length<rate*.18||!Number.isFinite(rate)||rate<100||rate>192000||samples.length>rate*180)throw Error('Use um trecho de áudio entre 0,18 e 180 segundos.');
 const step=Math.round(rate*.01),n=Math.floor(samples.length/step);
 const e=seq(n,i=>{let s=0;for(let j=i*step;j<(i+1)*step;j++){const x=samples[j];if(!Number.isFinite(x))throw Error('Amostras inválidas.');s+=x*x}return Math.sqrt(s/step)});
 const peak=Math.max(...e),events=[];
 for(let i=1;i<n;i++){
 const floor=avg(e.slice(Math.max(0,i-12),i)),rise=e[i]-e[i-1];
 if(e[i]>Math.max(peak*[.07,.025,.16][mode],[2.4,1.65,3.2][mode]*floor,1e-6)&&rise>peak*[.05,.02,.1][mode]&&(events.length===0||i-events.at(-1)>=8))events.push(i)
 }
 return {domain:'áudio',ok:events.length>0,seconds:events.map(i=>round(i*step/rate)),duration:samples.length/rate,energy:C.profile(e),frames:n,mode,method:'Energia RMS em janelas de 10 ms, contraste local e intervalo de 80 ms'}
}
function svg(v){
 const h=Math.round(v[0]*320),m=4+Math.round(9*v[1]),n=24+Math.round(v[2]*32);
 const point=(a,r)=>[450+Math.cos(a)*r,300+Math.sin(a)*r].map(x=>x.toFixed(2)).join(' ');
 let paths='';
 for(let j=0;j<n;j++){
 const z=j/n;let d='';
 for(let i=0;i<320;i++){
 const a=i*Math.PI/160,b=m*a+z*(1+v[4]*6);
 const r=30+z*168+(12+44*v[3])*Math.sin(b)+16*Math.cos(3*a+z*8*v[6]);
 d+=(i?'L':'M')+point(a+v[5]*z*z,r)
 }
 paths+='<path d="'+d+'Z" stroke="hsl('+Math.round(h+z*(100+v[7]*160))+',84%,68%)" opacity=".8"/>'
 }
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 600" width="100%"><rect width="900" height="600" fill="#081421"/><g fill="none" stroke-width="1.45">'+paths+'</g></svg>'
}
function site(v,title){
 const safe=String(title||'Estúdio de criação').slice(0,100).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
 return '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+safe+'</title><style>body{margin:0;background:#081421;color:white;font:17px system-ui}main{min-height:90vh;display:grid;align-items:center;grid-template-columns:'+ (v[2]>.5?'3fr 4fr':'1fr 1fr')+';padding:4vw}h1{font:normal clamp(32px,5vw,90px) '+(v[4]>.5?'Georgia':'system-ui')+';overflow-wrap:anywhere}b,summary{color:hsl('+Math.round(v[0]*320)+',90%,78%)}summary{cursor:pointer}figure{margin:0;order:'+(v[1]>.5?'-1':'1')+'}@media(max-width:700px){main{display:block}}</style><main><section><b>PORTFÓLIO / 01</b><h1>'+safe+'</h1><details><summary>Sobre a obra</summary><p>Composição vetorial gerada localmente a partir de oito parâmetros de forma e cor.</p></details></section><figure>'+svg(v)+'</figure></main></html>'
}
class Engine{
 constructor(store=null,project='CAIN-R12'){
 this.store=store;this.key=project+'/nucleo';this.graph=new Graph(project,{armazenamento:store,maxEventos:450});this.persistent=!!store;
 this.state={seen:[],recipes:[],visits:{},pulses:0,log:[]};
 try{const m=JSON.parse(store?.getItem(this.key)||'null');if(m?.version===1&&Array.isArray(m.seen)&&Array.isArray(m.recipes)&&Array.isArray(m.log)&&m.visits)this.state=m}catch{this.persistent=false}
 }
 save(){this.state.version=1;try{this.store?.setItem(this.key,JSON.stringify(this.state));if(this.store&&JSON.parse(this.store.getItem(this.graph.chave)||'{}').eventos?.at(-1)?.id!==this.graph.dados.eventos.at(-1)?.id)this.persistent=false}catch{this.persistent=false}}
 record(ctx,action,success,reason,weight=1){
 this.graph.registrar(ctx,action,success?'aceita':'rejeitada',success,weight,{reason});
 this.state.log.push({ctx,action,success,reason});this.state.log=this.state.log.slice(-32)
 }
 pulse(domain){
 const v=this.state.visits,order=labels.slice().sort((a,b)=>(v[a]||0)-(v[b]||0));
 const d=domain||order[0];if(!labels.includes(d))throw Error('Domínio desconhecido');
 this.state.pulses++;v[d]=(v[d]||0)+1;return d
 }
 feedback(item,ok){
 if(!item||!labels.includes(item.domain)||typeof ok!=='boolean')throw Error('Avaliação inválida.');
 const ctx=item.ctx||'ajuste/'+item.domain;
 this.record(ctx,item.recipe,ok,ok?'aprovação humana':'rejeição humana',3);
 if(item.ops){this.record('geral',item.recipe,ok,'transferência de preferência');
 this.state.recipes=this.state.recipes.filter(a=>a.recipe!==item.recipe);if(ok)this.state.recipes.push({recipe:item.recipe,ops:item.ops,domain:item.domain});
 this.state.recipes=this.state.recipes.slice(-18)}
 this.save()
 }
 run({domain,goal='',sources=[],seed=1,pairs,samples,rate=16000,explore=.18}={}){
 if(!Number.isInteger(seed)||seed<0||seed>4294967295)throw Error('Semente inválida.');
 const d=this.pulse(domain||route(goal));
 if(d==='fórmula'||d==='código'){const result=synthesize(pairs,this,d);
 const formulas=this.state.formulas||[];
 result.equivalent=!!result.ok&&formulas.some(f=>distance(f,result.fingerprint)<1e-7);
 if(result.ok&&!result.equivalent)this.state.formulas=[...formulas.slice(-95),result.fingerprint];
 this.save();return result}
 if(d==='áudio'){const actions=['normal','sensível','seletivo'],ctx='detecção';
 const modes=seq(3,i=>i).sort((i,j)=>this.graph.probabilidade(ctx,actions[j])-this.graph.probabilidade(ctx,actions[i]));
 const trials=modes.map(i=>detect(samples,rate,i)),a=trials.find(x=>x.ok)||trials[0];
 this.save();return {...a,recipe:actions[a.mode],ctx,comparisons:trials.map(t=>({method:actions[t.mode],events:t.seconds.length}))}}
 let s=seed;const rand=()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296};
 const ins=sources.slice(0,10);if(goal.trim())ins.push({v:C.signature('texto',goal),weight:55});
 const input=ins.length?C.blend(ins):seq(8,()=>rand()),ctx='gerar/'+d;
 const memory=this.state.recipes.filter(a=>Array.isArray(a.ops)&&a.ops.every(i=>Number.isInteger(i)&&i>=0&&i<8));
 const ops=memory.map(a=>a.ops).concat(memory.slice(-5).flatMap(a=>memory.slice(-5).map(b=>[...a.ops,...b.ops].slice(-5))),seq(64,i=>[i>>3,i%8]),seq(40,()=>seq(3,()=>Math.floor(rand()*8))));
 const seen=this.state.seen.filter(x=>x.domain===d),unique=new Set(),list=[];
 let rejected=0;
 for(const p of ops){
 const recipe=p.map(i=>names[i]).join(' + ');
 const v=transfer(input,p).map((x,i)=>round(.81*x+.19*input[(i+2)%8]));
 const id=v.join(',');if(unique.has(id))continue;unique.add(id);
 const novelty=seen.length?Math.min(...seen.map(x=>distance(x.v,v))):.5;
 if(novelty<.018){if(rejected++<2)this.record(ctx,recipe,false,'repetição local');continue}
 const spread=Math.max(...v)-Math.min(...v),rhythm=avg(v.map((x,i)=>Math.abs(x-v[(i+1)%8])));
 const affinity=this.graph.probabilidade(ctx,recipe),prior=this.graph.probabilidade('geral',recipe);
 const score=.18*spread+.13*rhythm+.15*(1-Math.abs(avg(v)-.5)*2)+.28*affinity+.16*prior+.1*novelty;
 list.push({recipe,ops:p,v,score,novelty,affinity,ctx,domain:d,from:memory.find(a=>a.recipe===recipe)?.domain||null})
 }
 list.sort((a,b)=>b.score-a.score);
 if(!list.length){this.save();throw Error('Sem opções suficientemente distintas. Mude a entrada.')}
 if(rand()<explore&&list.length>3){const k=Math.floor(rand()*list.length);list.unshift(...list.splice(k,1))}
 const out=[];
 for(const row of list){
 if(out.some(y=>distance(y.v,row.v)<.06))continue;
 let artifact;
 if(d==='fase'){
 const z=C.compose(C.presets()[3],[{weight:1,v:row.v}],seed,36);
 const level=z.portfolio.find(x=>x.assessment.valid&&!seen.some(y=>y.art===JSON.stringify(x.candidate.grid))&&!out.some(y=>y.art===JSON.stringify(x.candidate.grid)));
 if(!level){this.record(ctx,row.recipe,false,'sem mapa válido inédito');continue}
 artifact=level.candidate;row.art=JSON.stringify(artifact.grid);row.metrics=level.assessment.metrics
 }else artifact=d==='site'?site(row.v,goal):svg(row.v);
 out.push({...row,artifact});if(out.length===3)break
 }
 if(!out.length){this.save();throw Error('Nenhuma alternativa passou pela verificação.')}
 for(const row of out)this.state.seen.push({domain:d,v:row.v,art:row.art});
 this.state.seen=this.state.seen.slice(-72);
 if(d==='fase')this.record(ctx,out[0].recipe,true,'rota validada');
 else this.record(ctx,out[0].recipe,true,'diferente das assinaturas recentes');
 this.save();return {domain:d,input,seed,ok:true,candidates:list.length,duplicates:rejected,options:out}
 }
}
function demonstrate(){
 const disk=new Map(),local={getItem:k=>disk.get(k)||null,setItem:(k,x)=>disk.set(k,x)};
 const example=(a,b,c)=>seq(16,i=>{const x=i-7;return [x,a*x*x+b*x+c]});
 const bad=example(3,4,2);bad[15][1]+=12;
 const run=(engine,pairs)=>engine.run({domain:'fórmula',pairs});
 const cold=run(new Engine(),example(3,4,2)),fail=run(new Engine(local),bad);
 const weight=()=>round(new Engine(local).graph.probabilidade('ajuste/fórmula',fail.recipe));
 const low=weight(),retry=run(new Engine(local),example(3,4,2)),middle=weight();
 const again=run(new Engine(local),example(7,-2,9)),top=weight();
 const hot=run(new Engine(local),example(11,-4,23));
 return {ok:!fail.ok&&retry.ok&&again.ok&&hot.ok&&low<.5&&middle===.5&&top>.5&&cold.first!==retry.first&&hot.first===fail.recipe,low,middle,top,cold:cold.attempts,hot:hot.attempts,first:cold.first,second:retry.first,learned:hot.first}
}

return {demonstrate,Engine,labels,route,transfer,detect,synthesize,signature:C.signature,svg,site}
});
