// CAIN R16 · síntese de redes por contraexemplos. Infraestrutura Codex.
(function(root,make){if(typeof module==='object'&&module.exports)module.exports=make();else root.Cain16=make()})(globalThis,function(){
'use strict';
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const validSize=n=>Number.isInteger(n)&&n>=2&&n<=128&&!(n&(n-1));
function apply(net,input){
 const out=input.slice();
 for(const [i,j] of net)if(out[i]>out[j]){const t=out[i];out[i]=out[j];out[j]=t}
 return out
}
function disorder(a){
 let count=0,ones=0;
 for(const bit of a){if(bit)ones++;else count+=ones}
 return count
}
function cases(n){
 const m=n/2,out=[];
 for(let i=0;i<=m;i++)for(let j=0;j<=m;j++)out.push(seq(n,k=>+(k<m?k>=i:k-m>=j)));
 return out
}
function witness(n,net){
 for(const a of cases(n)){const b=apply(net,a);if(disorder(b))return {input:a,output:b}}
 return null
}
function layers(net,n){
 const t=Array(n).fill(0),groups=[];
 for(const [a,b] of net){const d=Math.max(t[a],t[b]);(groups[d]??=[]).push([a,b]);t[a]=t[b]=d+1}
 return groups
}
function lift(parent,n,twist){
 const out=[];
 for(let s=0;s<2;s++){
 const map=i=>2*i+(i<n/4?s:s^twist);
 for(const [a,b] of parent)out.push([map(a),map(b)])
 }
 return out
}
function diagnose(n,net){
 let first=null,wrong=0,total=0;const states=new Map();
 for(const input of cases(n)){
 const output=apply(net,input),d=disorder(output);
 if(!d)continue;
 wrong++;total+=d;
 if(!first)first={input,output};
 states.set(output.join(''),output)
 }
 return {first,wrong,total,states:[...states.values()]}
}
function repair(n,start,policy,limit){
 const z=diagnose(n,start);let states=z.states.slice(),net=start.slice(),evaluations=0;
 const novel=[],costs=new Int32Array(n*n);
 while(states.length&&net.length<limit){
 costs.fill(0);let best=-1,bestI=-1,bestJ=-1;
 for(const v of states){
 let i0=v.indexOf(1),last=v.lastIndexOf(0);
 for(let i=i0;i<last;i++)if(v[i])for(let j=i+1;j<=last;j++)if(!v[j]){
 const freq=++costs[i*n+j],gap=j-i;
 const score=policy===0?freq*gap:policy===1?freq*freq*gap:gap*gap*freq;
 evaluations++;
 if(score>best){best=score;bestI=i;bestJ=j}
 }}
 if(bestI<0)throw Error('Sem avanço verificável');
 const move=[bestI,bestJ];net.push(move);novel.push(move);
 const next=new Map();
 for(const v of states){
 const w=apply([move],v);if(disorder(w))next.set(w.join(''),w)
 }
 states=[...next.values()]
 }
 const ok=!states.length&&!witness(n,net);
 return {ok,net,novel,wrong:z.wrong,total:z.total,witness:z.first,evaluations,policy}
}
function validate(n,net){
 return validSize(n)&&Array.isArray(net)&&net.length<=n*n&&net.every(x=>Array.isArray(x)&&x.length===2&&x.every(Number.isInteger)&&x[0]>=0&&x[0]<x[1]&&x[1]<n)&&!witness(n,net)
}
function resynth(n,parent,engine){
 const variants=n===2?[{net:[],name:'sem ferramenta'}]:[{net:lift(parent,n,0),name:'intercalada'},{net:lift(parent,n,1),name:'cruzada'}];
 if(n>2&&n<=16)variants.push({net:[],name:'do zero'});
 const tasks=variants.flatMap(v=>[0,1,2].map(policy=>({...v,policy,key:v.name+' / '+policy})));
 const prob=t=>engine?engine.graph.probabilidade('estratégia de união',t.key):.5;
 tasks.sort((a,b)=>prob(b)-prob(a));
 let best=null;const trials=[];
 for(const task of tasks){
 const r=repair(n,task.net,task.policy,best?best.net.length:n*n);
 const depth=layers(r.net,n).length;
 trials.push({base:task.name,policy:task.policy,count:r.net.length,ok:r.ok,depth,wrong:r.wrong});
 if(r.ok&&(!best||r.net.length<best.net.length||r.net.length===best.net.length&&depth<best.depth))
 best={...r,depth,base:task.name,key:task.key,borrowed:task.net.length}
 }
 if(!best||!validate(n,best.net))throw Error('Não foi possível validar a união.');
 if(engine){
 engine.record('estratégia de união',best.key,true,'verificada em '+n+' canais');
 if(best.wrong)engine.record('composição sem reparo',best.base,false,best.wrong+' casos falharam em '+n+' canais')
 }
 return {...best,trials}
}
function compile(size=64,engine=null){
 if(!validSize(size))throw Error('Escolha uma potência de dois de 2 a 128.');
 const prev=engine?.state?.network16||{},next={...prev},steps=[];
 let full=[],parent=[],casesChecked=0;
 for(let n=2;n<=size;n*=2){
 const stored=prev[n],hit=validate(n,stored);
 const tool=hit?{net:stored,base:'memória revalidada',borrowed:stored.length,novel:[],trials:[],wrong:0}:resynth(n,parent,engine);
 const q=(n/2+1)**2;casesChecked+=q;
 const half=full.slice();full=[...half,...half.map(([a,b])=>[a+n/2,b+n/2]),...tool.net];
 steps.push({n,cases:q,hit,...tool,overall:full.length,depth:layers(full,n).length});parent=tool.net;next[n]=tool.net.map(p=>p.slice())
 }
 if(engine){engine.state.network16=next;engine.record('rede composta','ordenação '+size,true,'etapas verificadas');engine.save()}
 return {size,steps,net:full,depth:layers(full,size).length,casesChecked,coverage:(1n<<BigInt(size)).toString(),simple:size*(size-1)/2}
}
function specialize(model,n,indices){
 if(!Number.isInteger(n)||n<1||n>model.size||!indices.length||!indices.every(i=>Number.isInteger(i)&&i>=0&&i<n))throw Error('Saída fora do intervalo');
 const relevant=new Set(indices),chosen=[];
 for(let k=model.net.length-1;k>=0;k--){
 const [a,b]=model.net[k];
 // Canais acima de n são +infinito e sempre ficam à direita.
 if(b>=n||(!relevant.has(a)&&!relevant.has(b)))continue;
 relevant.add(a);relevant.add(b);chosen.push([a,b])
 }
 return {n,indices,net:chosen.reverse(),depth:layers(chosen,n).length}
}
function source(tool){
 return '// CAIN R16. Comparações fixas. Índices a partir de zero.\nfunction processar(dados){\n  if(!Array.isArray(dados)||dados.length!=='+tool.n+'||!dados.every(Number.isFinite))throw Error("Entrada inválida");\n  const v=dados.slice();\n  for(const [i,j] of '+JSON.stringify(tool.net)+')if(v[i]>v[j]){const t=v[i];v[i]=v[j];v[j]=t}\n  return '+JSON.stringify(tool.indices)+'.map(i=>v[i]);\n}\nif(typeof module!=="undefined")module.exports=processar;'
}
function execute(t,v){
 if(!Array.isArray(v)||v.length!==t.n||!v.every(Number.isFinite))throw Error('Entrada numérica incompatível');
 const a=apply(t.net,v);return t.indices.map(i=>a[i])
}
function sabotage(step){
 const n=step.n;let damaged,first;
 for(let j=step.net.length-1;j>=0;j--){
 const subset=step.net.filter((_,i)=>i!==j);
 first=witness(n,subset);if(first){damaged=subset;break}
 }
 if(!damaged)throw Error('Nenhuma ligação crítica');
 const r=repair(n,damaged,0,n*n);
 if(!r.ok)throw Error('Reparo não confirmado');
 return {first,wrong:r.wrong,added:r.novel,net:r.net,corrected:apply(r.net,first.input)}
}
// Contratos pequenos integralmente verificados por tabelas booleanas.
function judge(n,rank){
 if(!Number.isInteger(n)||n<2||n>11||!Number.isInteger(rank)||rank<0||rank>=n)throw Error('Contrato incompatível');
 const count=1<<n,words=Math.ceil(count/32),base=new Uint32Array(words*n),answer=new Uint32Array(words),buf=base.slice();
 for(let mask=0;mask<count;mask++){
 let ones=0;
 for(let j=0;j<n;j++)if(mask&(1<<j)){base[j*words+(mask>>5)]|=1<<(mask&31);ones++}
 if(ones>=n-rank)answer[mask>>5]|=1<<(mask&31)
 }
 function failure(net,skip=-1){
 buf.set(base);
 for(let k=0;k<net.length;k++){
 if(k===skip)continue;
 const a=net[k][0]*words,b=net[k][1]*words;
 for(let i=0;i<words;i++){const u=buf[a+i],v=buf[b+i];buf[a+i]=u&v;buf[b+i]=u|v}
 }
 for(let i=0;i<words;i++){const diff=buf[rank*words+i]^answer[i];if(diff)return i*32+31-Math.clz32(diff&-diff)}
 return -1
 }
 function safe(net){
 if(failure(net)!==-1)return false;
 for(let i=0;i<net.length;i++)if(failure(net,i)!==-1)return false;
 return true
 }
 return {failure,safe}
}
function harden(model,seed=16,rounds=24){
 if(model.size<16||!Number.isInteger(rounds)||rounds<1||rounds>96)throw Error('Orçamento inválido.');
 const n=9,rank=4,test=judge(n,rank),base=specialize(model,n,[rank]).net;
 const rng=k=>{seed=(1664525*seed+1013904223)>>>0;return Math.floor(k*seed/4294967296)};
 function thin(net,accept){
 const order=seq(net.length,i=>i);
 for(let j=order.length-1;j>0;j--){const k=rng(j+1);[order[k],order[j]]=[order[j],order[k]]}
 const list=net.slice();
 for(const j of order){const e=list[j];list[j]=null;if(!accept(list.filter(Boolean)))list[j]=e}
 return list.filter(Boolean)
 }
 let lean=base;
 for(let i=0;i<12;i++){
 const alt=thin(base,t=>test.failure(t)===-1);if(alt.length<lean.length)lean=alt
 }
 const issues=[];
 for(let k=0;k<lean.length;k++){
 const mask=test.failure(lean,k);if(mask!==-1)issues.push({skip:k,input:seq(n,j=>(mask>>j)&1)})
 }
 let robust=lean.flatMap(e=>[e,e]);
 const progress=[robust.length];
 const candidates=[];
 for(let i=0;i<rounds;i++){
 const alt=i%3===0?lean.concat(lean):i%3===1?base.concat(lean):lean.concat(base);
 if(!test.safe(alt))continue;
 const v=thin(alt,test.safe);candidates.push(v);
 if(v.length<robust.length){robust=v;progress.push(v.length)}
 }
 for(let i=0;i<rounds*8;i++){
 const t=robust.slice();
 if(i%2){const [x]=t.splice(rng(t.length),1);t.splice(rng(t.length+1),0,x)}
 else{
 const a=rng(9),b=rng(9);if(a===b)continue;
 t[rng(t.length)]=[Math.min(a,b),Math.max(a,b)]
 }
 if(!test.safe(t))continue;
 const v=thin(t,test.safe);
 if(v.length<robust.length){robust=v;progress.push(v.length)}
 else if(rng(2))robust=v
 }
 if(!test.safe(robust))throw Error('Proteção rejeitada');
 return {base:base.length,lean,issues,robust,progress,checks:512*(1+robust.length),candidates:candidates.length}
}

function doubleProtection(plan,seed=16,rounds=5){
 const t=judge(9,4);
 if(!t.safe(plan.robust)||t.failure(plan.lean)!==-1)throw Error('Pré-requisito não aprovado');
 if(!Number.isInteger(rounds)||rounds<1||rounds>12)throw Error('Orçamento inválido');
 function secure(net){
 if(!t.safe(net))return false;
 for(let i=0;i<net.length;i++){
 const one=net.slice();one.splice(i,1);
 for(let j=i;j<one.length;j++)if(t.failure(one,j)!==-1)return false
 }
 return true
 }
 const rand=m=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return Math.floor(seed*m/4294967296)};
 let best=plan.lean.flatMap(x=>[x,x,x]),progress=[best.length];
 for(let run=0;run<rounds;run++){
 let c=run%2?plan.lean.concat(plan.robust):plan.robust.concat(plan.lean);
 if(!secure(c))continue;
 const order=seq(c.length,i=>i);
 for(let i=c.length-1;i;i--){const j=rand(i+1);[order[i],order[j]]=[order[j],order[i]]}
 for(let i of order){
 const x=c[i];c[i]=null;
 if(!secure(c.filter(Boolean)))c[i]=x
 }
 c=c.filter(Boolean);if(c.length<best.length){best=c;progress.push(c.length)}
 }
 if(!secure(best))throw Error('Proteção dupla não verificada');
 const m=best.length;
 return {net:best,progress,checks:512*(1+m+m*(m-1)/2)}
}

function tournament(model,start=1,budget=12){
 if(!Number.isInteger(start)||start<0||!Number.isInteger(budget)||budget<1||budget>40)throw Error('Orçamento inválido');
 const sweep=[];let winner;
 for(let i=0;i<budget;i++){
 const seed=start+i,h=harden(model,seed),d=doubleProtection(h,seed);
 const rating=d.net.length*10000+h.robust.length*100+h.lean.length;
 sweep.push({seed,lean:h.lean.length,one:h.robust.length,two:d.net.length});
 if(!winner||rating<winner.rating)winner={seed,h,d,rating}
 }
 return {...winner,sweep}
}
return {tournament,doubleProtection,judge,harden,compile,specialize,execute,source,apply,validate,witness,sabotage,layers,repair}
});
