/* CAIN R19 | second-order composition of verified operator fragments. */
(function(root,make){
 if(typeof module==="object"&&module.exports)module.exports=make(require("../../R18/engine/contract"));
 else root.CainLab19=make(root.CainLab18);
})(globalThis,function(R){
"use strict";
const clone=x=>JSON.parse(JSON.stringify(x)), check=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const seq=n=>Array.from({length:n},(_,i)=>i);
function replaceVars(node,perm,inv,depth=0){
 check(depth<=32,"AST too deep");
 if(node.op==="const")return {op:"const",v:node.v};
 if(node.op==="var"){
  const v={op:"var",i:perm[node.i]};
  return ((inv>>node.i)&1)?{op:"nand",a:v,b:clone(v)}:v
 }
 return {op:"nand",a:replaceVars(node.a,perm,inv,depth+1),b:replaceVars(node.b,perm,inv,depth+1)}
}
function compose(c,k,accepted,strategy="rebind_join"){
 check(["reuse_join","rebind_join","reuse_only","rebind_only","exact"].includes(strategy),"strategy DSL");
 const n=R.checkN(c.n),obs=R.examples(n,c.examples),meter=R.budgetMeter(k.budget),maxNodes=k.maxNodes??31;
 check(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"node bound");
 if(obs.conflict)return {status:"contradiction",used:0,alternatives:[],reason:"incompatible observations"};
 const completeTable=obs.map.size===(1<<n),full=R.MASK(n),fragments=new Map(),hits=[],sources=[];
 if(strategy==="exact"){const b=R.synth(c,k);return {...b,method:"exact_strategy",strategy,method_program:[{node:"fallback_semantic_search",used:b.used,status:b.status}],fallback_used:true,distinct_verified_parent_receipts:0};}
 // Inputs and constants are primitives, accepted fragments are distinct provenance records.
 function add(ast,parent){
  const size=R.astSize(ast);if(size>maxNodes)return false;
  const mask=R.astMask(ast,n),prior=fragments.get(mask);
  if(!prior||size<prior.size)fragments.set(mask,{mask,ast,size,parents:parent});
  return true
 }
 function admitted(x){if(!meter.charge(obs.map.size))return false;if(R.fits(x.mask,obs.map)){hits.push(x);return true}return false}
 R.variables(n).forEach((mask,i)=>add({op:"var",i},["primitive"]));add({op:"const",v:0},["primitive"]);add({op:"const",v:1},["primitive"]);
 const memory=R.cleanMemory({version:2,accepted:accepted||[]}).accepted.filter(x=>x.n===n);
 // Synthesize new search METHOD structures from verified fragments: rebinding, a compositional join and fallback.
 const trace=[{node:"atoms",count:fragments.size},{node:"memory_candidates",count:memory.length}];
 const quota=Math.floor(k.budget*.55);let stopped=false;
 outer:for(const x of memory)for(const perm of (strategy.startsWith("reuse")?[seq(n)]:R.permutations(n)))for(let inv=0;inv<(strategy.startsWith("reuse")?1:1<<n);inv++){
   if(meter.used>=quota||!meter.charge()){stopped=true;break outer}
   const ast=replaceVars(x.ast,perm,inv);if(add(ast,[x.receipt]))sources.push(x.receipt)
 }
 trace.push({node:strategy.startsWith("reuse")?"reuse_verified_fragments":"rebind_verified_fragments",semantic_fragments:fragments.size,used:meter.used,limited:stopped});
 for(const x of fragments.values())admitted(x);
 // Pairs are determined from actual verified source programs, not target labels or pre-authored target forms.
 // Prioritize smaller AST then nonprimitive provenance, but do not assert global minimality.
 const pool=[...fragments.values()].sort((a,b)=>a.size-b.size||a.mask-b.mask);let composed=0;
 if(strategy.endsWith("_join")&&!(completeTable&&hits.length)){
  outer:for(let i=0;i<pool.length;i++)for(let j=i;j<pool.length;j++){
   if(meter.used>=quota||!meter.charge()){stopped=true;break outer}
   const a=pool[i],b=pool[j],size=a.size+b.size+1;
   if(size>maxNodes)continue;
   const mask=(~(a.mask&b.mask))&full;
   const x={mask,size,ast:{op:"nand",a:a.ast,b:b.ast},parents:[...new Set([...a.parents,...b.parents])]};
   composed++;
   if(admitted(x)&&completeTable)break outer
  }
 }
 trace.push({node:"join_nand",attempted_structures:composed,used:meter.used,limited:stopped});
 if(completeTable&&hits.length){
  const out=R.resultFor(n,obs.map,hits,meter,{method:"rebind_join_exact",complete:true,n,proof_scope:"all rows labeled; full table exact, global AST minimality not established"});
  out.method_program=trace;out.strategy=strategy;out.fallback_used=false;out.distinct_verified_parent_receipts=new Set(sources).size;return out
 }
 // For sparse or unresolved tasks, fall back to full bounded synthesis and retain ambiguity.
 const left=meter.limit-meter.used;
 if(left<1){return {...R.resultFor(n,obs.map,hits,meter,{method:"rebind_join_partial",complete:false,n}),status:hits.length>1?"ambiguous":"abstain_budget",method_program:trace,strategy,fallback_used:false}}
 const base=R.synth(c,{...k,budget:left});meter.charge(base.used);
 trace.push({node:"fallback_semantic_search",used:base.used,status:base.status});
 // Return the broad search verdict, not a selectively optimistic memory candidate.
 return {...base,method:"rebind_join_fallback",used:meter.used,budget_remaining:meter.limit-meter.used,method_program:trace,strategy,fallback_used:true,distinct_verified_parent_receipts:new Set(sources).size,fragment_hypotheses:hits.length}
}
// Evidence-conditioned route. Sparse observations cannot establish a unique unrestricted Boolean rule.
function cachedSemantic(c,k,cache){
 const n=R.checkN(c.n),obs=R.examples(n,c.examples),meter=R.budgetMeter(k.budget),maxNodes=k.maxNodes??31;
 check(Number.isInteger(maxNodes)&&maxNodes>=1&&maxNodes<=31,"node bound");
 if(obs.conflict)return {status:"contradiction",method:"evidence_cached_semantic",strategy:"cached_semantic",used:0,alternatives:[],reason:"conflicting observations"};
 const key=n+"/"+maxNodes;let lib=cache.get(key),hit=!!lib,build=0;
 if(!lib){
  // Reserve upper bound for filter and consensus over the complete finite semantic space.
  const reserve=(R.MASK(n)+1)*(1<<n)*2;
  if(meter.limit<=reserve)return {...R.synth(c,k),strategy:"budget_limited_exact",method_program:[{node:"budget_guard",cache:"not_built"}]};
  const sub=R.budgetMeter(meter.limit-reserve);lib=R.library(n,maxNodes,sub);build=sub.used;meter.charge(build);
  if(lib.complete)cache.set(key,lib);
 }
 let classified=true;const candidates=[];
 for(const x of lib.best.values()){
  if(!meter.charge(obs.map.size)){classified=false;break}
  if(R.fits(x.mask,obs.map))candidates.push(x);
 }
 const out=R.resultFor(n,obs.map,candidates,meter,{method:"evidence_cached_semantic",strategy:"cached_semantic",complete:lib.complete&&classified,n,cache_hit:hit,cache_build_work:build,semantic_programs:lib.best.size});
 return {...out,method_program:[{node:hit?"reuse_semantic_catalogue":"build_semantic_catalogue",work:build},{node:"filter_and_active_query",work:meter.used-build}],fallback_used:false,scope:"ephemeral cache of human-defined grammar, not trained weights"};
}
function clean(memory){
 const base=R.cleanMemory(memory),plans=[];
 for(const x of Array.isArray(memory?.metaPlans)?memory.metaPlans.slice(-64):[]){
  if(x&&typeof x.name==="string"&&/^[a-z_]{1,60}$/.test(x.name)&&Number.isInteger(x.n)&&x.n>=1&&x.n<=3&&typeof x.receipt==="string"&&/^[0-9a-f]{64}$/.test(x.receipt)&&typeof x.ok==="boolean"&&Number.isInteger(x.used)&&x.used>=0&&x.used<=100000)plans.push({name:x.name,n:x.n,receipt:x.receipt,ok:x.ok,used:x.used,strategy:["reuse_join","rebind_join","reuse_only","rebind_only","exact","cached_semantic","analogical_prior","budget_limited_exact"].includes(x.strategy)?x.strategy:"rebind_join"});
 }
 return {...base,metaPlans:plans}
}
// Generate method-program choices as categorical structural alternatives, not tuned numerical weights.
function strategyChoices(n,hasMemory,history){
 const ids=hasMemory?["rebind_join","reuse_join","rebind_only","reuse_only","exact"]:["exact"];
 const choices=ids.map(id=>{const h=history.filter(x=>x.n===n&&x.strategy===id),loss=h.length?h.reduce((v,x)=>v+x.used+(x.ok?0:100000),0)/h.length:null;return {id,attempts:h.length,mean_loss:loss,program:id==="exact"?["semantic_search"]:[id.startsWith("reuse")?"reuse_fragments":"rebind_fragments",...(id.endsWith("_join")?["nand_join"]:[]),"exact_fallback"]}});
 choices.sort((a,b)=>a.attempts===0&&b.attempts>0?-1:b.attempts===0&&a.attempts>0?1:(a.mean_loss??0)-(b.mean_loss??0));return choices;
}
function create(memory={}){
 const state=clean(memory),base=R.create(memory),local=new Map(),delegated=new Map(),cache=new Map();let next=0;
 function request(q){
  check(q&&typeof q.id==="string"&&q.id.length>0&&q.id.length<=80,"request");
  if(q.version!==2||q.goal!=="metacriar")return base.request(q);
  check(q.context&&q.constraints,"context");
  const prior=R.cleanMemory(base.memory()).accepted.concat(state.accepted),unique=[...new Map(prior.map(x=>[x.n+":"+x.mask,x])).values()];
  const n=R.checkN(q.context.n),seen=R.examples(n,q.context.examples);
  const choices=strategyChoices(n,unique.some(x=>x.n===n),state.metaPlans);
  // Prior route uses precisely the same data as direct analogy. No claim of advantage by unequal information.
  if(q.context.sourceTruth!==undefined){
   const out=base.request({...q,goal:"analogia"});
   if(delegated.size>=64)delegated.delete(delegated.keys().next().value);
   delegated.set(out.ticket,{n,used:out.used,method:"evidence_analogical_prior"});
   return {...out,selected_strategy:"analogical_prior",method_program:[{node:"validate_structural_prior"},{node:"relation_role_mapping"},{node:"active_query_or_abstain"}],generated_strategy_candidates:[{id:"analogical_prior",program:["relation_role_isomorphism","active_query"]}],evidence_route:"source_structural_prior"};
  }
  const sparse=seen.map.size<(1<<n),out=sparse?cachedSemantic(q.context,q.constraints,cache):compose(q.context,q.constraints,unique,choices[0].id),ticket="r19/"+q.id+"/"+(++next);
  if(local.size>=64)local.delete(local.keys().next().value);
  local.set(ticket,{n:q.context.n,method:out.method,strategy:out.strategy||choices[0].id,used:out.used,alternatives:clone(out.alternatives||[])});
  return {version:2,id:q.id,ticket,...out,generated_strategy_candidates:sparse?[{id:"cached_semantic",program:["build_or_reuse_semantics","active_query_or_abstain"]},...choices]:choices,evidence_route:sparse?"sparse_target_only":"complete_target"}
 }
 function feedback(ticket,items){
  check(typeof ticket==="string","ticket");if(!ticket.startsWith("r19/")){base.feedback(ticket,items);const d=delegated.get(ticket);if(d){for(const i of items)state.metaPlans.push({name:d.method,n:d.n,receipt:i.receipt,ok:i.ok,used:d.used,strategy:"analogical_prior"});state.metaPlans=state.metaPlans.slice(-64);delegated.delete(ticket)}return memoryOut();}
  const r=local.get(ticket);check(r,"unknown or consumed ticket");
  check(Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"feedback");
  const available=new Map(r.alternatives.map(x=>[x.id,x])),seen=new Set();
  for(const i of items)check(i&&available.has(i.id)&&!seen.has(i.id)&&(seen.add(i.id),true)&&typeof i.ok==="boolean"&&typeof i.receipt==="string"&&/^[0-9a-f]{64}$/.test(i.receipt),"receiver evidence required");
  for(const i of items)if(i.ok)R.verifyFiniteReceipt(i,available.get(i.id),r.n);
  for(const i of items){
   const a=available.get(i.id);
   state.metaPlans.push({name:r.method,n:r.n,receipt:i.receipt,ok:i.ok,used:r.used,strategy:r.strategy});
   if(i.ok&&a.ast&&R.astMask(a.ast,r.n)===a.mask&&R.astSize(a.ast)<=31){
    state.accepted=state.accepted.filter(x=>x.n!==r.n||x.mask!==a.mask);state.accepted.push({n:r.n,mask:a.mask,ast:clone(a.ast),receipt:i.receipt,proof:clone(i.proof)})
   }
  }
  state.metaPlans=state.metaPlans.slice(-64);state.accepted=state.accepted.slice(-64);local.delete(ticket);return memoryOut()
 }
 function memoryOut(){
  const b=base.memory(),all=[...new Map([...b.accepted,...state.accepted].map(x=>[x.n+":"+x.mask,x])).values()].slice(-64);
  return {...b,accepted:clone(all),metaPlans:clone(state.metaPlans)}
 }
 return {request,feedback,memory:memoryOut,legacyFeedback:base.legacyFeedback}
}
return {create,compose,replaceVars,strategyChoices,cachedSemantic};
});
