/* CAIN R18 | bounded typed research synthesis. No eval, network, arbitrary code, or music. */
(function(root,make){
 if(typeof module==="object"&&module.exports)module.exports=make(require("../../R17/engine/contract"));
 else root.CainLab18=make(root.CainLab17);
})(globalThis,function(Old){
"use strict";
const clone=x=>JSON.parse(JSON.stringify(x)), seq=n=>Array.from({length:n},(_,i)=>i);
const reject=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const bit=(m,i)=>(m>>i)&1;
const MASK=n=>(1<<(1<<n))-1;
function checkN(n){reject(Number.isInteger(n)&&n>=1&&n<=3,"one to three Boolean inputs");return n}
function variables(n){const rows=1<<n;return seq(n).map(i=>seq(rows).reduce((m,x)=>m|(((x>>i)&1)<<x),0))}
function astMask(ast,n,depth=0,counter={n:0}){
 reject(ast&&typeof ast==="object"&&depth<=32&&++counter.n<=127,"invalid or oversized AST");
 const full=MASK(n);
 if(ast.op==="var"){reject(Number.isInteger(ast.i)&&ast.i>=0&&ast.i<n,"var");return variables(n)[ast.i]}
 if(ast.op==="const"){reject(ast.v===0||ast.v===1,"const");return ast.v?full:0}
 if(ast.op==="nand")return (~(astMask(ast.a,n,depth+1,counter)&astMask(ast.b,n,depth+1,counter)))&full;
 throw Error("unsupported AST opcode");
}
function astSize(ast,depth=0){reject(ast&&depth<=32,"AST depth");return ast.op==="nand"?1+astSize(ast.a,depth+1)+astSize(ast.b,depth+1):1}
function examples(n,items){
 reject(Array.isArray(items)&&items.length>0&&items.length<=32,"observations required");
 const m=new Map();
 for(const x of items){
  reject(x&&Number.isInteger(x.row)&&x.row>=0&&x.row<(1<<n)&&(x.value===0||x.value===1),"invalid observation");
  if(m.has(x.row)&&m.get(x.row)!==x.value)return {conflict:true,map:m};
  m.set(x.row,x.value);
 }
 return {conflict:false,map:m}
}
function fits(mask,map){for(const [row,v] of map)if(bit(mask,row)!==v)return false;return true}
function budgetMeter(limit){
 reject(Number.isInteger(limit)&&limit>=1&&limit<=100000,"budget 1..100000");
 return {limit,used:0,charge(n=1){if(this.used+n>this.limit)return false;this.used+=n;return true}};
}
function library(n,maxNodes,meter,extra=[]){
 checkN(n);reject(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"maxNodes 1..31");
 const best=new Map(),buckets=Array.from({length:maxNodes+1},()=>[]),full=MASK(n);
 function add(mask,ast,size,parents=[]){
  if(best.has(mask)||size>maxNodes)return false;
  const q={mask,ast,size,parents};best.set(mask,q);buckets[size].push(q);return true;
 }
 // Starting atoms are actual primitives, not pre-authored named target formulae.
 add(0,{op:"const",v:0},1);add(full,{op:"const",v:1},1);
 variables(n).forEach((m,i)=>add(m,{op:"var",i},1));
 // Optional imported primitives not used by R18; R19 composes verified fragments separately.
 let bounded=false;
 outer:for(let cost=3;cost<=maxNodes;cost+=2){
  for(let a=1;a<=cost-2;a+=2){
   const b=cost-a-1;if(a>b)continue;
   for(let i=0;i<buckets[a].length;i++)for(let j=0;j<buckets[b].length;j++){
    if(a===b&&j<i)continue;
    if(!meter.charge()){bounded=true;break outer}
    const x=buckets[a][i],y=buckets[b][j];
    add((~(x.mask&y.mask))&full,{op:"nand",a:x.ast,b:y.ast},cost);
   }
  }
  if(best.size===full+1)break;
 }
 return {best,complete:!bounded,saturated:best.size===full+1,searchNodes:maxNodes,used:meter.used}
}
function resultFor(n,map,candidates,meter,detail={}){
 const unique=[...new Map(candidates.map(x=>[x.mask,x])).values()].sort((a,b)=>(a.size||0)-(b.size||0)||a.mask-b.mask);
 const unknown=seq(1<<n).filter(i=>!map.has(i));let question=null,score=-1,consensus=[];
 for(const row of unknown){
  if(!unique.length)break;
  if(!meter.charge(unique.length)){detail.consensus_incomplete=true;break;}
  const k=unique.reduce((s,x)=>s+bit(x.mask,row),0);
  if(k===0||k===unique.length){consensus.push({row,value:k?1:0});continue}
  const split=Math.min(k,unique.length-k);
  if(split>score){score=split;question={row,zero:unique.length-k,one:k}}
 }
 return {status:unique.length===0?(detail.complete?"unsupported":"abstain_budget"):unique.length===1?(detail.complete||map.size===(1<<n)?"proposed":"abstain_budget"):"ambiguous",hypotheses:unique.length,question,consensus,used:meter.used,budget_remaining:meter.limit-meter.used,
  limit:"agreement only within explored bounded hypothesis space; receptor must validate unseen examples",...detail,
  alternatives:unique.slice(0,8).map((x,i)=>({id:"h-"+x.mask+"-"+i,mask:x.mask,...(x.ast?{ast:x.ast}:{}),...(x.map?{role_map:x.map,invert:x.inv}:{}),...(x.parents?{parents:x.parents}:{}),size:x.size||null}))}
}
function synth(c,k){
 const n=checkN(c.n),observed=examples(n,c.examples),meter=budgetMeter(k.budget),maxNodes=k.maxNodes??15;
 if(observed.conflict)return {status:"contradiction",alternatives:[],used:0,reason:"same input with incompatible labels"};
 const lib=library(n,maxNodes,meter);
 const candidates=[];let classified=true;
 for(const x of lib.best.values()){if(!meter.charge(observed.map.size)){classified=false;break;}if(fits(x.mask,observed.map))candidates.push(x);}
 return resultFor(n,observed.map,candidates,meter,{method:"semantic_cost_enumeration",complete:lib.complete&&classified,saturated:lib.saturated,semantic_programs:lib.best.size,n,maxNodes})
}
function permutations(n){
 const out=[];function rec(a){if(a.length===n){out.push(a);return}for(let i=0;i<n;i++)if(!a.includes(i))rec([...a,i])}rec([]);return out
}
function mapTruth(source,n,perm,inv){
 let mask=0;
 for(let target=0;target<(1<<n);target++){
  let row=0;for(let i=0;i<n;i++)row|=(((target>>perm[i])&1)^((inv>>i)&1))<<i;
  mask|=bit(source,row)<<target;
 }return mask
}
function analog(c,k,prior=[]){
 const n=checkN(c.n),m=budgetMeter(k.budget),full=MASK(n),obs=examples(n,c.examples);
 reject(Number.isInteger(c.sourceTruth)&&c.sourceTruth>=0&&c.sourceTruth<=full,"source truth table");
 reject(Array.isArray(c.sourceRoles)&&Array.isArray(c.targetRoles)&&c.sourceRoles.length===n&&c.targetRoles.length===n&&new Set(c.sourceRoles).size===n&&new Set(c.targetRoles).size===n&&[...c.sourceRoles,...c.targetRoles].every(x=>typeof x==="string"&&x.length<=40),"typed role labels");
 if(obs.conflict)return {status:"contradiction",alternatives:[],used:0,reason:"conflicting target examples"};
 let done=true;const found=[];
 if(obs.map.size===(1<<n)){
  for(const x of prior.filter(x=>x.n===n&&x.sourceTruth===c.sourceTruth)){
   if(!m.charge((1<<n)+obs.map.size))break;
   const mask=mapTruth(c.sourceTruth,n,x.role_map,x.invert);
   if(fits(mask,obs.map))return resultFor(n,obs.map,[{mask,map:x.role_map,inv:x.invert,size:1,parents:[x.receipt]}],m,{method:"verified_relation_reuse",complete:true,n,scope:"complete target truth checked; historical mapping reused"})
  }
 }
 outer:for(const perm of permutations(n))for(let inv=0;inv<(1<<n);inv++){
  if(!m.charge(1<<n)){done=false;break outer}
  const x=mapTruth(c.sourceTruth,n,perm,inv);
  if(!m.charge(obs.map.size)){done=false;break outer;}
  if(fits(x,obs.map))found.push({mask:x,map:perm,inv,size:1});
 }
 return resultFor(n,obs.map,found,m,{method:"relation_role_isomorphism",complete:done,sourceTruth:c.sourceTruth,n,relation_mappings:found.length})
}
// Original single sound effect: chirp with two RMS plateaus. No melody, song, sample, or protected material.
function effect(c,k){
 const b=budgetMeter(k.budget),rate=16000;
 reject(Number.isInteger(c.duration_ms)&&c.duration_ms>=80&&c.duration_ms<=600,"duration 80..600ms");
 const num=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi;
 reject(num(c.start_hz,120,1800)&&num(c.end_hz,120,1800)&&num(c.early_rms,.015,.3)&&num(c.late_rms,.015,.3),"descriptor out of supported range");
 const N=Math.round(c.duration_ms*rate/1000),f0=1.5*c.start_hz-.5*c.end_hz,f1=1.5*c.end_hz-.5*c.start_hz;
 if(f0<60||f1<60||Math.max(f0,f1)>=4000)return {status:"unsupported",used:0,alternatives:[],reason:"requested sweep outside safe oscillator range"};
 if(!b.charge(N))return {status:"abstain_budget",used:0,alternatives:[],reason:"budget insufficient for complete effect"};
 const a=Math.SQRT2*c.early_rms,z=Math.SQRT2*c.late_rms,pcm=[];
 for(let i=0;i<N;i++){
  const t=(i+.5)/N,seconds=i/rate;
  let env=t<.1?a*t/.1:t<=.4?a:t<.6?a+(z-a)*(t-.4)/.2:t<=.9?z:z*(1-t)/.1;
  const phase=2*Math.PI*(f0*seconds+(f1-f0)*seconds*seconds/(2*(N/rate)));
  pcm.push(Math.round(32767*env*Math.sin(phase)));
 }
 return {status:"proposed",method:"descriptor_to_envelope_chirp",used:b.used,budget_remaining:b.limit-b.used,
  scope:"single original procedural sound effect; perceptual emotion/aesthetic quality not inferred",
  alternatives:[{id:"effect-0",sample_rate:rate,pcm,operator:{type:"chirp_envelope",f0,f1,early_amplitude:a,late_amplitude:z,duration_ms:c.duration_ms}}]}
}
function verifyFiniteReceipt(item,alt,n){
 checkN(n);reject(item.proof&&item.proof.domain==="finite_boolean"&&Array.isArray(item.proof.rows)&&item.proof.rows.length===(1<<n),"complete external Boolean proof required");
 const x=examples(n,item.proof.rows);reject(!x.conflict&&x.map.size===(1<<n)&&fits(alt.mask,x.map),"external proof does not match candidate");
 if(alt.ast)reject(astMask(alt.ast,n)===alt.mask,"AST proof mismatch");
 return true
}
function verifyEffectReceipt(item,alt,context){
 const p=item.proof;reject(p&&p.domain==="effect_descriptors"&&p.samples===alt.pcm.length,"external effect proof required");
 for(const [field,target,tol] of [["start_hz",context.start_hz,Math.max(15,context.start_hz*.08)],["end_hz",context.end_hz,Math.max(15,context.end_hz*.08)],["early_rms",context.early_rms,Math.max(.008,.1*context.early_rms)],["late_rms",context.late_rms,Math.max(.008,.1*context.late_rms)]])
  reject(Number.isFinite(p[field])&&Math.abs(p[field]-target)<=tol,"external effect metric outside tolerance");
 return true
}
function cleanMemory(memory){
 const out={version:2,accepted:[],relations:[],effectProfiles:[],stats:Object.create(null)};
 if(!memory||memory.version!==2)return out;
 for(const x of Array.isArray(memory.accepted)?memory.accepted.slice(-64):[]){
  try{const n=checkN(x.n);reject(typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.mask)&&astMask(x.ast,n)===x.mask&&astSize(x.ast)<=31);verifyFiniteReceipt({proof:x.proof},x,n);out.accepted.push(clone({n,mask:x.mask,ast:x.ast,receipt:x.receipt,proof:x.proof}))}catch{}
 }
 for(const x of Array.isArray(memory.relations)?memory.relations.slice(-32):[]){
  try{const n=checkN(x.n);reject(typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.sourceTruth)&&x.sourceTruth>=0&&x.sourceTruth<=MASK(n)&&Array.isArray(x.role_map)&&x.role_map.length===n&&new Set(x.role_map).size===n&&x.role_map.every(v=>Number.isInteger(v)&&v>=0&&v<n)&&Number.isInteger(x.invert)&&x.invert>=0&&x.invert<(1<<n)&&mapTruth(x.sourceTruth,n,x.role_map,x.invert)===x.mask);verifyFiniteReceipt({proof:x.proof},x,n);out.relations.push(clone({n,sourceTruth:x.sourceTruth,role_map:x.role_map,invert:x.invert,mask:x.mask,receipt:x.receipt,proof:x.proof}))}catch{}
 }
 for(const x of Array.isArray(memory.effectProfiles)?memory.effectProfiles.slice(-32):[]){
  if(x&&typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&Number.isInteger(x.duration_ms)&&x.duration_ms>=80&&x.duration_ms<=600&&["start_hz","end_hz","early_rms","late_rms"].every(k=>Number.isFinite(x[k]))){try{verifyEffectReceipt({proof:x.proof},{pcm:{length:Math.round(x.duration_ms*16000/1000)}},x);out.effectProfiles.push(clone({receipt:x.receipt,duration_ms:x.duration_ms,start_hz:x.start_hz,end_hz:x.end_hz,early_rms:x.early_rms,late_rms:x.late_rms,proof:x.proof}))}catch{}}
 }
 for(const [k,v] of Object.entries(memory.stats||{})){
  if(/^[a-z_]{1,50}$/.test(k)&&!["__proto__","constructor","prototype"].includes(k)&&v&&Number.isSafeInteger(v.n)&&v.n>=0&&v.n<1e6&&Number.isSafeInteger(v.ok)&&v.ok>=0&&v.ok<=v.n&&Number.isFinite(v.used)&&v.used>=0)out.stats[k]={n:v.n,ok:v.ok,used:v.used}
 }return out
}
function create(memory={}){
 const state=cleanMemory(memory),legacy=Old?.create(memory.version===2?(memory.legacy||{}):memory),pending=new Map();let serial=0;
 function register(q,r){
  const ticket="r18/"+q.id+"/"+(++serial);
  if(pending.size>=64)pending.delete(pending.keys().next().value);
  pending.set(ticket,{goal:q.goal,method:r.method||"no_proposal",n:q.context.n,context:clone(q.context),used:r.used,alternatives:clone(r.alternatives||[]),status:r.status});
  return {version:2,id:q.id,ticket,...r}
 }
 function request(q){
  reject(q&&typeof q.id==="string"&&q.id.length>0&&q.id.length<=80&&q.context&&q.constraints,"request");
  if(q.version===1&&legacy){const r=legacy.request(q);return r.ticket?{...r,ticket:"r17/"+r.ticket}:r;}
  reject(q.version===2,"version 2 required");
  if(q.goal==="operador")return register(q,synth(q.context,q.constraints));
  if(q.goal==="analogia")return register(q,analog(q.context,q.constraints,state.relations));
  if(q.goal==="expressivo")return register(q,effect(q.context,q.constraints));
  return register(q,{status:"unsupported",used:0,alternatives:[],reason:"unregistered objective; no arbitrary objective promise"});
 }
 function feedback(ticket,items){
  reject(typeof ticket==="string","ticket");if(ticket.startsWith("r17/")&&legacy)return legacy.feedback(ticket.slice(4),items);
  const r=pending.get(ticket);reject(r,"unknown or expired ticket");
  reject(Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"feedback");
  const allowed=new Map(r.alternatives.map(x=>[x.id,x])),seen=new Set();
  for(const item of items)reject(item&&allowed.has(item.id)&&!seen.has(item.id)&&(seen.add(item.id),true)&&typeof item.ok==="boolean"&&typeof item.receipt==="string"&&/^[0-9a-f]{64}$/.test(item.receipt),"external receipt required");
  for(const item of items)if(item.ok){
   const a=allowed.get(item.id);
   if(a.ast||a.role_map)verifyFiniteReceipt(item,a,r.n);
   if(a.pcm)verifyEffectReceipt(item,a,r.context);
  }
  for(const item of items){
   const a=allowed.get(item.id),key=r.method,st=state.stats[key]??={n:0,ok:0,used:0};st.n++;st.ok+=+item.ok;st.used+=r.used;
   if(item.ok&&a.ast&&Number.isInteger(r.n)&&astMask(a.ast,r.n)===a.mask){
    state.accepted=state.accepted.filter(x=>x.n!==r.n||x.mask!==a.mask);
    state.accepted.push({n:r.n,mask:a.mask,ast:clone(a.ast),receipt:item.receipt,proof:clone(item.proof)});state.accepted=state.accepted.slice(-64)
   }
   if(item.ok&&a.role_map){state.relations.push({n:r.n,sourceTruth:r.context.sourceTruth,role_map:clone(a.role_map),invert:a.invert,mask:a.mask,receipt:item.receipt,proof:clone(item.proof)});state.relations=state.relations.slice(-32)}
   if(item.ok&&a.pcm){state.effectProfiles.push({receipt:item.receipt,duration_ms:r.context.duration_ms,start_hz:r.context.start_hz,end_hz:r.context.end_hz,early_rms:r.context.early_rms,late_rms:r.context.late_rms,proof:clone(item.proof)});state.effectProfiles=state.effectProfiles.slice(-32)}
  }
  pending.delete(ticket);return clone(state)
 }
 return {request,feedback,legacyFeedback:(ticket,items)=>legacy.feedback(ticket.startsWith("r17/")?ticket.slice(4):ticket,items),memory:()=>({...clone(state),legacy:legacy?.memory()||{}})}
}
return {create,synth,analog,effect,verifyFiniteReceipt,verifyEffectReceipt,examples,mapTruth,astMask,astSize,library,budgetMeter,resultFor,cleanMemory,variables,MASK,permutations,checkN,fits};
});
