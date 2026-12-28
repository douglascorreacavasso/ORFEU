// CAIN 17 | Contrato de experimentação local. Infraestrutura Codex.
(function(root,make){if(typeof module==='object'&&module.exports)module.exports=make(require('./goal'),require('./translate'));else root.CainLab17=make(root.Cain15,root.Cain17)})(globalThis,function(G,T){
'use strict';
const arr=(n,f)=>Array.from({length:n},(_,i)=>f(i)),copy=x=>JSON.parse(JSON.stringify(x));
function assert(ok,msg='Pedido inválido'){if(!ok)throw Error(msg)}
function rng(seed){return n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return Math.floor(n*seed/4294967296)}}
function tool(grid){
 const r=T.solve(grid);assert(r.valid>0,'Nenhuma representação compatível');
 if(r.valid!==1||new Set(r.first.group).size!==1)return {scope:'consenso local',grid:r.output,candidates:r.tried,valid:r.valid};
 const {a,b,p,left,right}=r.first;
 return {a,b,p,left,right,rule:[r.first.u,r.first.v],candidates:r.tried,links:r.first.tree}
}
function partition(t,jobs){
 const axes=t.grid?null:T.axes(t.p),out=[[],[]];
 for(const [id,x,y] of jobs){
 assert(Number.isSafeInteger(x)&&Number.isSafeInteger(y)&&Math.max(Math.abs(x),Math.abs(y))<10000);
 if(t.grid){
 const v=t.grid[y]?.[x];assert(v==='1'||v==='0','Falta evidência para esta tarefa');out[+v].push(id);continue
 }
 const index=k=>(axes[k][1](x,y)%t.p+t.p)%t.p;
 out[t.left[index(t.a)]^t.right[index(t.b)]].push(id)
 }return out
}
function experiment(input){
 const r=T.solve(input),i=r.question;
 if(i===undefined)return {valid:r.valid,question:null};
 const y=Math.floor(i/r.w),x=i%r.w;
 const hypotheses=[0,1].map(color=>{
 const rows=T.parse(input);rows[y]=rows[y].slice(0,x)+color+rows[y].slice(x+1);
 const s=T.solve(rows.join('\n'));return {color,valid:s.valid,pending:s.unresolved,first:s.first}
 });
 return {valid:r.valid,question:{x,y},hypotheses}
}
function recipe(seed){
 const pool=[],rand=rng(seed);
 for(let a=1;a<8;a++)for(let b=1;b<8;b++)for(let c=1;c<8;c++){
 const t=a^b^c;
 if(!t||[a,b,c,a^b,a^c,b^c].includes(t))continue;
 if([a,b,c].every(x=>(x&(x-1))===0))continue;
 pool.push({effects:[a,b,c],target:t})
 }
 return {...pool[rand(pool.length)],choices:pool.length}
}
function operator(b){
 checkBoard(b);
 const rows=arr(8,i=>null),queue=[0];rows[0]=[];
 for(const state of queue)for(let j=0;j<3;j++){
 const next=state^b.effects[j];
 if(!rows[next]){rows[next]=rows[state].concat(j);queue.push(next)}
 }
 let tested=0;
 for(let s=0;s<8;s++)for(let t=0;t<8;t++){
 const path=rows[s^t];
 if(path){assert(path.reduce((m,j)=>m^b.effects[j],s)===t);tested++}
 }
 return {rows,tested,source:'function converter(atual,alvo){return '+JSON.stringify(rows)+'[atual^alvo]}'}
}
function setup(seed){
 const random=rng(seed+149),n=7,v=recipe(seed),layout=arr(n*n,i=>i);
 for(let i=48;i>0;i--){let j=random(i+1);[layout[i],layout[j]]=[layout[j],layout[i]]}
 const inside=layout.filter(i=>i>0&&i<48),pads=inside.slice(0,3);
 const walls=inside.slice(3).filter(i=>i%7===3&&i>7&&i<42&&!pads.some(k=>k===i-1||k===i+1));
 return {n,pads,walls,effects:v.effects,target:v.target,choices:v.choices,exit:48,start:0}
}
function checkBoard(b){
 assert(b&&Number.isInteger(b.n)&&b.n>=3&&b.n<=12);
 const n=b.n*b.n;
 assert(Array.isArray(b.pads)&&b.pads.length===3&&Array.isArray(b.walls)&&b.walls.length<=n);
 const cells=[b.start,b.exit,...b.pads,...b.walls];
 assert(cells.every(i=>Number.isInteger(i)&&i>=0&&i<n)&&new Set(cells).size===cells.length);
 assert(Array.isArray(b.effects)&&b.effects.length===3&&[...b.effects,b.target].every(i=>Number.isInteger(i)&&i>0&&i<=7))
}
function transitions(b,s){
 const n=b.n,i=s>>3,m=s&7;
 return [i-1,i+1,i-n,i+n].filter(j=>j>=0&&j<n*n&&Math.abs(j%n-i%n)+Math.abs(Math.floor(j/n)-Math.floor(i/n))===1&&!b.walls.includes(j)).map(j=>8*j+(m^(b.effects[b.pads.indexOf(j)]||0)))
}
// The generated function uses only its board and its bounded parameters.
function reverseWave(b,method,budget,fuel){
 const end=b.exit*8+b.target,origin=8*b.start,next=new Map([[end,-1]]);
 let layer=[end],used=0,peak=1;
 for(let d=0;d<=fuel&&layer.length;d++){
 const wave=[];
 for(const t of layer){
 if(used===budget)return {path:[],used,peak,reason:'orçamento'};
 used++;
 if(t===origin){
 const path=[t];while(path.at(-1)!==end)path.push(next.get(path.at(-1)));
 return {path,used,peak,cost:path.length-1}
 }
 if(d===fuel)continue;
 const pos=t>>3,mask=(t&7)^(b.effects[b.pads.indexOf(pos)]||0);
 for(const n of transitions(b,t)){
 const s=((n>>3)<<3)+mask;
 if(!next.has(s)){next.set(s,t);wave.push(s)}
 }
 }
 layer=wave;peak=Math.max(peak,wave.length)
 }
 return {path:[],used,peak,reason:'sem rota nesta busca'}
}
function pathfind(b,method,budget,fuel){
 const start=b.start*8,goal=b.exit*8+b.target,front=[start],dist={[start]:0},prev={},done=new Set();
 let used=0,peak=1;
 function metric(s){
 const i=s>>3,n=b.n;
 const d=Math.abs(i%n-b.exit%n)+Math.abs(Math.floor(i/n)-Math.floor(b.exit/n));
 const z=(s&7)^b.target,c=(z&1)+((z>>1)&1)+(z>>2);
 return method.type==='fila'?0:dist[s]+d*method.distance+c*method.signal
 }
 while(front.length&&used<budget){
 let k=0;
 if(method.type!=='fila')for(let j=1;j<front.length;j++){
 const a=metric(front[j]),b0=metric(front[k]);
 if(a<b0||a===b0&&method.deep&&dist[front[j]]>dist[front[k]])k=j
 }
 const s=front.splice(k,1)[0];done.add(s);used++;
 if(s===goal){
 const path=[s];while(path[0]!==start)path.unshift(prev[path[0]]);
 return {path,used,peak,cost:path.length-1}
 }
 if(dist[s]>=fuel)continue;
 for(const t of transitions(b,s)){
 if(done.has(t)||dist[t]<=dist[s]+1)continue;
 dist[t]=dist[s]+1;prev[t]=s;if(!front.includes(t))front.push(t)
 }
 peak=Math.max(peak,front.length)
 }
 return {path:[],used,peak,reason:front.length?'orçamento':'sem rota nesta busca'}
}
function valid(b,path,fuel){
 return Array.isArray(path)&&path.length>=2&&path.length<=fuel+1&&path[0]===b.start*8&&path.at(-1)===8*b.exit+b.target&&path.slice(1).every((t,i)=>transitions(b,path[i]).includes(t))
}
function methods(){
 let list=[{type:'fila',id:'fila'},{type:'onda',id:'onda'}];
 for(const distance of [1,2,4])for(const signal of [0,1,3])for(const deep of [false,true])list.push({type:'prioridade',distance,signal,deep,id:[distance,signal,+deep].join('/')});
 return list
}
function create(memory={}){
 const pending=new Map(),stats=Object.create(null);let serial=0;
 for(const [k,v] of Object.entries(memory))if((/^(soma|particionar)\|([+×÷−-]{3}|eixos)$/.test(k)||/^(jogo|rota)\|(fila|onda|[124]\/[013]\/[01])$/.test(k))&&Number.isSafeInteger(v.n)&&v.n>0&&Number.isFinite(v.loss)&&v.loss>=0)stats[k]={n:v.n,loss:v.loss};
 function request(q){
 assert(q&&q.version===1&&typeof q.id==='string'&&q.id.length<=80&&q.context&&q.constraints);
 const {goal,context:c,constraints:k}=q;
 function register(response){
 const ticket=q.id+'/'+(++serial);
 if(pending.size>=64)pending.delete(pending.keys().next().value);
 const attempts=response.alternatives.map((x,i)=>{
 const id=goal==='soma'?x.types.slice().sort().join(''):'eixos';
 x.method={id};return {method:{id},used:response.used,cost:0}
 });
 pending.set(ticket,{goal,attempts,allowed:attempts.map(a=>a.method.id)});
 return {...response,ticket}
 }
 assert(Number.isInteger(k.budget)&&k.budget>=1&&k.budget<=100000);
 if(goal==='soma'){
 assert(Array.isArray(c.values)&&c.values.length===4&&c.values.every(x=>Number.isInteger(x)&&x>0&&x<=99)&&Number.isInteger(c.target));
 if(k.budget<10000)return {id:q.id,version:1,alternatives:[],reason:'Reserva mínima de 10.000 combinações',used:0};
 const z=G.target(c.values,c.target);assert(z.tested<=k.budget);
 return register({version:1,id:q.id,used:z.tested,alternatives:z.paths.slice(0,z.groups),rejectedZero:z.zero})
 }
 if(goal==='particionar'){
 assert(Array.isArray(c.jobs)&&c.jobs.length<=1000&&typeof c.grid==='string'&&c.grid.length<5000);
 if(k.budget<476)return {id:q.id,version:1,alternatives:[],used:0,reason:'São necessários 476 pares'};
 const t=tool(c.grid),groups=partition(t,c.jobs);
 return register({id:q.id,version:1,used:476,alternatives:[{tool:t,groups}]})
 }
 assert(['jogo','rota'].includes(goal));checkBoard(c.board);
 assert(Number.isInteger(k.fuel)&&k.fuel>=1&&k.fuel<=2000);
 const b=copy(c.board),all=methods(),attempts=[],alternatives=[],known=new Set();
 const score=m=>{let x=stats[goal+'|'+m.id];return x?x.loss/x.n:1e6};
 all.sort((x,y)=>score(x)-score(y));
 let used=0;
 for(const m of all){
 if(used>=k.budget)break;
 const cap=Math.min(8*b.n*b.n,k.budget-used);
 const algorithm=m.id==="onda"?reverseWave:pathfind;const r=algorithm(b,m,cap,k.fuel);used+=r.used;
 const ok=valid(b,r.path,k.fuel),key=r.path.join(',');
 attempts.push({method:m,used:r.used,peak:r.peak,cost:r.cost,ok,reason:r.reason});
 if(!ok||known.has(key))continue;
 known.add(key);
 alternatives.push({method:m,...r,source:'function executar(board){'+transitions.toString()+';'+algorithm.toString()+';return '+algorithm.name+'(board,'+JSON.stringify(m)+','+cap+','+k.fuel+');}'})
 }
 alternatives.sort((a,b)=>a.cost-b.cost||a.used-b.used);
 const ticket=q.id+'/'+(++serial);
 if(pending.size>=64)pending.delete(pending.keys().next().value);
 pending.set(ticket,{goal,attempts:copy(attempts),allowed:alternatives.map(a=>a.method.id)});
 return {version:1,id:q.id,ticket,used,alternatives,attempts,remaining:k.budget-used}
 }
 function feedback(ticket,items){
 const rec=pending.get(ticket);assert(rec&&Array.isArray(items)&&items.length<=rec.allowed.length);
 const seen=new Set();
 for(const item of items){assert(rec.allowed.includes(item.method)&&!seen.has(item.method)&&typeof item.ok==='boolean');seen.add(item.method)}
 for(const item of items){
 const a=rec.attempts.find(a=>a.method.id===item.method);
 const key=rec.goal+'|'+item.method,st=stats[key]??={n:0,loss:0};
 st.n++;st.loss+=item.ok?a.used+10*a.cost:100000
 }
 pending.delete(ticket);return copy(stats)
 }
 return {request,feedback,memory:()=>copy(stats)}
}
function sound(board,path){
 const rate=16000,len=1600,pcm=new Int16Array(len*(path.length-1));let state=31;
 for(let k=1;k<path.length;k++){
 const delta=(path[k]^path[k-1])&7;
 for(let i=0;i<len;i++){
 state=(Math.imul(state,1664525)+1013904223)>>>0;
 const t=i/rate,noise=state/2147483648-1;
 const v=delta?.55*Math.sin(6.2831853*(180+delta*90+1600*t)*t)+.2*noise:.3*noise;
 pcm[(k-1)*len+i]=Math.round(v*26000*Math.exp(-t*(delta?32:140))*Math.min(i/30,1))
 }}
 return {pcm,rate}
}
return {operator,create,setup,tool,partition,experiment,transitions,valid,sound,methods}
});
