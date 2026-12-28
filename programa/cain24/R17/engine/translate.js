// CAIN R17. Infraestrutura de síntese por Codex.
(function(root,make){if(typeof module==='object'&&module.exports)module.exports=make();else root.Cain17=make()})(globalThis,function(){
'use strict';
const arr=(n,f)=>Array.from({length:n},(_,i)=>f(i)),mod=(x,p)=>((x%p)+p)%p;
function axes(p){
 return [['x',(x,y)=>x],['y',(x,y)=>y],...arr(p-1,k=>['x+'+(k+1)+'y',(x,y)=>x+(k+1)*y]),['xy',(x,y)=>x*y],['x²+y²',(x,y)=>x*x+y*y],['x²+y',(x,y)=>x*x+y],['x+y²',(x,y)=>x+y*y],['|x−y|',(x,y)=>Math.abs(x-y)]]
}
function parse(txt){
 const rows=txt.trim().split(/\s+/);
 if(rows.length<2||rows.length>64||rows[0].length<2||rows[0].length>64||rows.some(s=>s.length!==rows[0].length||/[^01?]/.test(s)))throw Error('Use de 2 a 64 linhas e colunas, todas com a mesma largura. Digite 0, 1 e ?.');
 return rows
}
function solve(txt){
 const rows=parse(txt),w=rows[0].length,h=rows.length,s=rows.join(''),seen=[],holes=[];
 for(let i=0;i<s.length;i++)(s[i]==='?'?holes:seen).push(i);
 if(!seen.length)throw Error('Informe ao menos uma casa.');
 let tried=0,valid=0,first=null,base=0;
 const known=new Uint16Array(s.length),support=new Float64Array(s.length), votes=new Uint8Array(s.length),examples=[];
 for(const p of [3,5,7,11,13]){
 const names=axes(p),maps=names.map(([_,f])=>Uint8Array.from(arr(s.length,i=>mod(f(i%w,Math.floor(i/w)),p))));
 for(let a=0;a<maps.length;a++)outer:for(let b=a+1;b<maps.length;b++){
 tried++;
 const A=maps[a],B=maps[b],group=arr(2*p,i=>i),bit=arr(2*p,i=>0),tree=[];
 for(const i of seen){
 const u=A[i],v=p+B[i],g=group[u],k=group[v],shift=bit[u]^bit[v]^Number(s[i]);
 if(g===k){if(shift)continue outer;continue}
 for(let j=0;j<2*p;j++)if(group[j]===k){group[j]=g;bit[j]^=shift}
 tree.push(i)
 }
 valid++;if(a===0&&b===1)base++;
 const rule={p,a,b,u:names[a][0],v:names[b][0],left:bit.slice(0,p),right:bit.slice(p),tree,group};
 if(!first)first=rule;
 if(examples.length<5)examples.push(rule);
 for(const i of holes){
 const u=A[i],v=p+B[i];known[i]+=group[u]===group[v];support[i]+=group[u]===group[v]?(bit[u]^bit[v]):.5;votes[i]|=group[u]===group[v]?1<<(bit[u]^bit[v]):3
 }
 }}
 const output=rows.map((row,y)=>Array.from(row,(c,x)=>c!=='?'?c:({1:'0',2:'1'}[votes[y*w+x]]||'?')).join(''));
 const unresolved=output.join('').split('?').length-1;
 let question,best=-Infinity;
 for(const i of holes)if(votes[i]===3){
 // Expected eliminated models, then balance, with a dispersed tie break
 const bias=support[i]-valid/2;
 const score=known[i]/2-2*bias*bias/valid+((i*0.61803398875)%1)*.00001;
 if(score>best){question=i;best=score}
 }
 return {question,w,h,tried,valid,base,first,examples,observed:seen.length,missing:holes.length,resolved:holes.length-unresolved,unresolved,output}
}
function demo(seed=17,n=32){
 let state=seed>>>0;const rand=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
 const p=[5,7,11,13][seed%4],list=axes(p),a=2+Math.floor(rand()*(p-1)),b=p+1+seed%5;
 const bits=()=>arr(p,i=>i<2?i:Math.floor(rand()*2)),A=bits(),B=bits();
 const truth=arr(n,y=>arr(n,x=>A[mod(list[a][1](x,y),p)]^B[mod(list[b][1](x,y),p)]).join(''));
 const input=truth.map((row,y)=>[...row].map((c,x)=>x<n*.7&&y<n*.7&&rand()<.42?c:'?').join('')).join('\n');
 return {seed,input,truth}
}
return {solve,demo,parse,axes}
});
