// CAIN R15. Busca exata em repertórios finitos. Infraestrutura Codex.
(function(root,f){if(typeof module==='object'&&module.exports)module.exports=f();else root.Cain15=f()})(globalThis,function(){
'use strict';
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)),same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
function record(engine,context,name,success,reason){if(engine){engine.record(context,name,success,reason);engine.save()}}
function rational(a,b=1n){
 if(!b)return null;if(b<0n){a=-a;b=-b}
 let x=a<0n?-a:a,y=b;while(y){const t=x%y;x=y;y=t}
 return [a/x,b/x]
}
function calc([a,b],[c,d],op){
 if(op==='+')return rational(a*d+b*c,b*d);
 if(op==='−')return rational(a*d-b*c,b*d);
 if(op==='×')return rational(a*c,b*d);
 if(op==='÷')return rational(a*d,b*c);
 throw Error('Operação inválida')
}
const fmt=([a,b])=>String(a)+(b===1n?'':'/'+b);
const number=x=>Number.isSafeInteger(x)&&Math.abs(x)<=100000;
function target(numbers,goal,engine){
 if(!Array.isArray(numbers)||numbers.length<2||numbers.length>5||!numbers.every(number)||!number(goal))throw Error('Use de 2 a 5 inteiros e um alvo inteiro, todos entre −100000 e 100000.');
 const size=1<<numbers.length,tables=seq(size,()=>new Map()),result=[],seen=new Set();
 let tested=0,zero=0;
 numbers.forEach((x,i)=>tables[1<<i].set(String(x),{val:rational(BigInt(x)),text:x<0?'('+x+')':String(x),steps:[],types:[]}));
 for(let mask=1;mask<size;mask++){
 const last=mask===size-1;
 for(let a=(mask-1)&mask;a;a=(a-1)&mask){
 const b=mask^a;if(a>b)continue;
 for(const v of tables[a].values())for(const w of tables[b].values()){
 for(const [l,r,op] of [[v,w,'+'],[v,w,'−'],[w,v,'−'],[v,w,'×'],[v,w,'÷'],[w,v,'÷']]){
 tested++;const z=calc(l.val,r.val,op);if(!z){zero++;continue}
 if(last&&(z[1]!==1n||z[0]!==BigInt(goal)))continue;
 const id=fmt(z);
 const commutative=op==='+'||op==='×';
 const text=commutative&&l.text>r.text?'('+r.text+' '+op+' '+l.text+')':'('+l.text+' '+op+' '+r.text+')';
 if(!last&&tables[mask].has(text))continue;
 const steps=[...l.steps,...r.steps,fmt(l.val)+' '+op+' '+fmt(r.val)+' = '+id];
 const types=[...l.types,...r.types,op];
 if(last){
 if(!seen.has(text)){seen.add(text);result.push({text,steps,types,goal})}
 }else tables[mask].set(text,{val:z,text,steps,types})
 }
 }
 }}
 const diversity=new Set();result.sort((a,b)=>a.text.length-b.text.length);
 const groups=[],rest=[];
 for(const path of result){const key=path.types.slice().sort().join('');if(!diversity.has(key)){groups.push(path);diversity.add(key)}else rest.push(path)}
 record(engine,'alvo exato','usar '+numbers.length+' entradas',!!result.length,goal+' · '+tested+' combinações');
 return {numbers,goal,ok:!!result.length,tested,zero,retained:result.length,groups:groups.length,paths:groups.concat(rest).slice(0,16)}
}
// Gere identidades de adição pela igualdade dos coeficientes de x e y.
function sums(x,y){
 if(!number(x)||!number(y))throw Error('Duas entradas inteiras necessárias');
 const nodes=[{a:1,b:0,e:'x'},{a:0,b:1,e:'y'}],bank=[nodes];
 const out=[];
 for(let depth=1;depth<=4;depth++){
 const pool=new Map();
 for(let l=0;l<depth;l++)for(const u of bank[l])for(const v of bank[depth-l-1])for(const sign of [1,-1]){
 if(sign===1&&u.e>v.e)continue;
 const a=u.a+sign*v.a,b=u.b+sign*v.b;
 if((a===0&&b===0)||Math.max(Math.abs(a),Math.abs(b))>5)continue;
 const e='('+u.e+(sign===1?' + ':' − ')+v.e+')',key=[a,b].join(',');
 if(a===1&&b===1&&(depth===1||(!e.includes('(x + y)')&&!e.includes('(y + x)'))))out.push({e,depth,result:x+y,proof:[a,b]});
 if(!pool.has(key))pool.set(key,{a,b,e})
 }
 bank.push([...pool.values()])
 }
 return out.slice(0,12)
}
const vectors=[[1,0],[0,1],[1,1],[1,-1]];
const atoms=vectors.flatMap((u,i)=>vectors.map((v,j)=>({u,v,id:4*i+j,coeff:u.flatMap(a=>v.map(b=>a*b))})));
const presets={
 giro:[[1,0,0,-1],[0,1,1,0]],
 projecao:[[1,0,0,1],[0,1,-1,0]],
 produto:[[1,0,0,0],[0,1,1,0],[0,0,0,1]]
};
function choices(n,r=[],i=0,out=[]){
 if(r.length===n){out.push(r);return out}
 for(let j=i;j<=16-n+r.length;j++)choices(n,[...r,j],j+1,out);
 return out
}
function rowsFor(ids,targets){
 const matches=targets.map(()=>null);
 for(let code=1;code<3**ids.length;code++){
 let k=code;const signs=ids.map(()=>{const s=[0,1,-1][k%3];k=Math.floor(k/3);return s});
 const coeff=[0,0,0,0];
 ids.forEach((id,i)=>atoms[id].coeff.forEach((v,j)=>coeff[j]+=v*signs[i]));
 targets.forEach((r,i)=>{if(same(r,coeff)&&(!matches[i]||cost(signs)<cost(matches[i])))matches[i]=signs})
 }
 return matches.every(Boolean)?matches:null
}
const cost=row=>Math.max(0,row.filter(Boolean).length-1);
function certify(tool,targets){
 if(!Array.isArray(tool?.ids)||!tool.ids.every(i=>Number.isInteger(i)&&i>=0&&i<16)||new Set(tool.ids).size!==tool.ids.length||!Array.isArray(tool.rows)||tool.rows.length!==targets.length)return false;
 return tool.rows.every((row,t)=>Array.isArray(row)&&row.length===tool.ids.length&&row.every(x=>[-1,0,1].includes(x))&&targets[t].every((expected,j)=>{
 let actual=0;for(let i=0;i<row.length;i++){const {u,v}=atoms[tool.ids[i]];actual+=row[i]*u[Math.floor(j/2)]*v[j%2]}
 return expected===actual
 }))
}
function linear(row,labels){
 let e='';row.forEach((x,i)=>{if(x)e+=(x===1?(e?' + ':''):(e?' - ':'-'))+labels[i]});return e||'0'
}
function build(ids,rows){
 const parts=[],expressions=[],cache=new Map();
 function make(v,labels){
 const e=linear(v,labels);if(!cost(v))return e;
 if(!cache.has(e)){const name='s'+(cache.size+1);cache.set(e,name);parts.push(name+' = '+e)}
 return cache.get(e)
 }
 for(const id of ids){
 const {u,v}=atoms[id];expressions.push(make(u,['a','b'])+' * '+make(v,['c','d']))
 }
 const labels=ids.map((_,i)=>'p'+(i+1));
 const lines=[...parts,...expressions.map((e,i)=>labels[i]+' = '+e)],outputs=rows.map(r=>linear(r,labels));
 const js='function combinar(a,b,c,d){\n'+lines.map(x=>'  const '+x+';').join('\n')+'\n  return ['+outputs.join(', ')+'];\n}';
 return {ids,rows,lines,outputs,js,products:ids.length,adds:parts.length+rows.reduce((s,x)=>s+cost(x),0)}
}
function validate(t){
 if(!Array.isArray(t)||t.length<1||t.length>4||t.some(r=>!Array.isArray(r)||r.length!==4||!r.some(Boolean)||!r.every(x=>[-1,0,1].includes(x))))throw Error('Cada saída precisa de quatro coeficientes −1, 0 ou 1 e pelo menos um termo.');
}
function solve(t,engine,limit=4){
 validate(t);if(![1,2,3,4].includes(limit))throw Error('Limite inválido');
 const direct=seq(4,i=>i).filter(i=>t.some(r=>r[i])),trace=[],solutions=[];

 const existing=(engine?.state?.tools15||[]).filter(z=>certify(z,t));
 const known=(engine?.state?.tools15||[]).filter(z=>Array.isArray(z.ids)).map(z=>z.ids.join(','));
 const prior=new Set(known);
 for(let size=1;size<=Math.min(limit,direct.length);size++){
 const sets=choices(size);sets.sort((a,b)=>Number(prior.has(b.join(',')))-Number(prior.has(a.join(','))));
 let first=0;
 for(const ids of sets){
 const rows=rowsFor(ids,t);
 if(rows){
 const sol=build(ids,rows);
 if(!certify(sol,t))throw Error('Falha na prova independente');
 if(!solutions.length)first=sets.indexOf(ids)+1;
 solutions.push(sol)
 }}
 trace.push({size,tried:sets.length,count:solutions.length,first});
 record(engine,'síntese de produtos',size+' produtos',!!solutions.length,sets.length+' conjuntos, '+solutions.length+' válidos');
 if(solutions.length)break
 }
 solutions.sort((a,b)=>a.adds-b.adds);
 const best=solutions[0];
 const transferred=!!best&&prior.has(best.ids.join(','))&&!existing.length;
 if(best&&engine){
 engine.state.tools15=[{ids:best.ids,rows:best.rows},...(engine.state.tools15||[]).filter(z=>JSON.stringify(z.rows)!==JSON.stringify(best.rows)||!same(z.ids,best.ids))].slice(0,24);
 record(engine,'ferramenta composta',best.ids.join('/'),true,'coeficientes verificados')
 }
 return {ok:!!best,targets:t,trace,count:solutions.length,direct:direct.length,directAdds:t.reduce((s,r)=>s+cost(r),0),known:existing.length>0,transferred,solutions:solutions.slice(0,16)}
}
function evaluate(tool,values){
 if(values.length!==4||!values.every(number))throw Error('Use quatro inteiros de −100000 a 100000.');
 const [a,b,c,d]=values,z=tool.ids.map(i=>{const {u,v}=atoms[i];return (u[0]*a+u[1]*b)*(v[0]*c+v[1]*d)});
 return tool.rows.map(r=>r.reduce((s,v,i)=>s+v*z[i],0))
}
function stack(tool,values){
 if(!certify(tool,presets.giro)||!Array.isArray(values)||values.length!==6||!values.every(x=>Number.isInteger(x)&&Math.abs(x)<=100))throw Error('Use três pares inteiros até 100.');
 const [a,b,c,d,e,f]=values;
 const mid=evaluate(tool,[a,b,c,d]),result=evaluate(tool,[...mid,e,f]);
 return {mid,result,products:tool.products*2,direct:8}
}
function infer(samples,engine){
 if(!Array.isArray(samples)||samples.length<6||samples.length>64||samples.some(x=>!Array.isArray(x)||x.length!==6||!x.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=1000000)||!x.slice(0,4).every(v=>Math.abs(v)<=100)))throw Error('Informe de 6 a 64 linhas de seis inteiros. Entradas de −100 a 100.');
 const cut=samples.length-Math.ceil(samples.length/4),train=samples.slice(0,cut),test=samples.slice(cut);
 if(new Set(samples.map(r=>r.slice(0,4).join(','))).size!==samples.length)throw Error('Repita o teste com entradas distintas.');
 const family=seq(81,i=>seq(4,j=>Math.floor(i/3**j)%3-1)).filter(t=>t.some(Boolean));
 const rows=[0,1].map(i=>family.filter(([u,v,w,z])=>train.every(([a,b,c,d,x,y])=>u*a*c+v*a*d+w*b*c+z*b*d===(i?y:x))));
 if(rows.some(r=>r.length!==1))return {ok:false,reason:rows.some(r=>!r.length)?'Sem explicação no repertório':'Várias explicações. Forneça mais exemplos.',counts:rows.map(x=>x.length)};
 const targets=rows.map(r=>r[0]),r=solve(targets),tool=r.solutions[0];
 const checks=test.map(row=>({input:row.slice(0,4),pred:evaluate(tool,row.slice(0,4)),expected:row.slice(4)}));
 const ok=checks.every(row=>same(row.pred,row.expected));
 record(engine,'induzir meta','duas saídas',ok,ok?'teste reservado':'contraexemplo');
 if(!ok)return {ok:false,reason:'Rejeitada por um contraexemplo reservado.',checks};
 return {...(engine?solve(targets,engine):r),checks,trainCount:cut}
}
function compose(tool){
 if(!certify(tool,presets.giro))throw Error('A composição exige a regra de giro.');
 return tool.js+'\nfunction aplicarTres(a,b,c,d,e,f){\n  const [x,y]=combinar(a,b,c,d);\n  return combinar(x,y,e,f);\n}'
}

return {infer,compose,sums,target,solve,certify,evaluate,stack,presets,linear}
});
