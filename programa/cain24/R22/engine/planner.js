"use strict";
/* CAIN R22: bounded typed planning DSL. Legacy R19 requests delegate unchanged. */
const Legacy=require("../../R19/engine/contract"),crypto=require("node:crypto");
const clone=x=>JSON.parse(JSON.stringify(x)),digest=x=>crypto.createHash("sha256").update(JSON.stringify(x)).digest("hex");
const check=(ok,msg)=>{if(!ok)throw Error(msg||"invalid contract")};
const integer=(x,a,b)=>Number.isInteger(x)&&x>=a&&x<=b,word=x=>typeof x==="string"&&/^[a-z][a-z0-9_-]{0,39}$/.test(x);
const keys=(x,arr)=>x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===arr.slice().sort().join("|");
function validate(q){
 check(keys(q,["version","goal","id","context","constraints"])&&q.version===3&&q.goal==="plan"&&word(q.id),"request");
 const c=q.context,k=q.constraints;check(keys(c,["domain","initial","limits","target","actions","horizon"])&&word(c.domain),"context");
 const n=c.initial?.length;check(integer(n,1,12)&&Array.isArray(c.initial)&&Array.isArray(c.limits)&&c.limits.length===n,"dimensions");
 for(let i=0;i<n;i++)check(integer(c.limits[i],0,64)&&integer(c.initial[i],0,c.limits[i]),"state");
 function ranges(xs){return Array.isArray(xs)&&xs.length<=n&&new Set(xs.map(x=>x?.[0])).size===xs.length&&xs.every(x=>Array.isArray(x)&&x.length===3&&integer(x[0],0,n-1)&&integer(x[1],0,c.limits[x[0]])&&integer(x[2],x[1],c.limits[x[0]]))}
 check(ranges(c.target)&&c.target.length>0&&integer(c.horizon,1,16),"target/horizon");
 check(Array.isArray(c.actions)&&c.actions.length>=1&&c.actions.length<=64,"action count");
 const seen=new Set();for(const a of c.actions){
  check(keys(a,["id","role","requires","delta","assign"])&&word(a.id)&&word(a.role)&&!seen.has(a.id)&&ranges(a.requires),"action");
  seen.add(a.id);const seenCells=new Set();
  for(const [field,lo,hi] of [["delta",-64,64],["assign",0,64]]){
   check(Array.isArray(a[field])&&a[field].length<=n,"effect");
   for(const x of a[field]){check(Array.isArray(x)&&x.length===2&&integer(x[0],0,n-1)&&integer(x[1],lo,field==="assign"?c.limits[x[0]]:hi)&&!seenCells.has(x[0]),"effect index/value");seenCells.add(x[0])}
  }
  check(seenCells.size>0,"no effects");
 }
 check(keys(k,["budget","alternatives"])&&integer(k.budget,1,100000)&&integer(k.alternatives,1,8),"constraints");
 return clone(q);
}
function satisfied(s,r){return r.every(([i,lo,hi])=>s[i]>=lo&&s[i]<=hi)}
function step(c,s,a){if(!satisfied(s,a.requires))return null;const t=s.slice();for(const [i,v] of a.delta)t[i]+=v;for(const [i,v] of a.assign)t[i]=v;return t.every((v,i)=>integer(v,0,c.limits[i]))&&t.some((v,i)=>v!==s[i])?t:null}
function assess(c,s){let miss=0,dist=0;for(const [i,lo,hi] of c.target){const d=Math.max(lo-s[i],s[i]-hi,0);if(d){miss++;dist+=d/(c.limits[i]+1)}}return {miss,dist}}
function replay(c,path){const map=new Map(c.actions.map(a=>[a.id,a]));let s=c.initial.slice();if(!Array.isArray(path)||path.length>c.horizon)return null;for(const id of path){if(!map.has(id))return null;s=step(c,s,map.get(id));if(!s)return null}return {state:s,goal:satisfied(s,c.target)}}
function rank(c,p){const a=assess(c,p.s);return [p.path.length+a.miss+a.dist,a.miss+a.dist,p.path.length]}
function roleSig(c,path){const m=new Map(c.actions.map(a=>[a.id,a.role]));return path.map(x=>m.get(x)).join(">")}
function plan(q,macros=[]){
 q=validate(q);const c=q.context,k=q.constraints;let used=0,expanded=0,attemptedMacros=0,recombined=0;
 const meter=()=>{if(used>=k.budget)return false;used++;return true};
 const start={s:c.initial,path:[],source:[]},front=[start],seen=new Map(),hits=new Map(),trace=[];
 const stateKey=s=>s.join(",");seen.set(stateKey(start.s),0);
 const distinctRoles=new Set(),rankers=["balanced","goal_first","depth_first"];
 function score(p,strategy){const [a,b,g]=rank(c,p);return strategy==="goal_first"?b*3+g*.45:strategy==="depth_first"?g+b*.25:a}
 function add(p){
  const goal=satisfied(p.s,c.target);
  if(goal){const sig=roleSig(c,p.path);const prev=hits.get(sig);if(!prev||p.path.length<prev.path.length){hits.set(sig,p);distinctRoles.add(sig)}return}
  if(p.path.length>=c.horizon)return;
  const key=stateKey(p.s),old=seen.get(key);
  if(old===undefined||p.path.length<old){seen.set(key,p.path.length);front.push(p)}
 }
 // Empty path explicitly supported; no fabricated path.
 if(satisfied(start.s,c.target))hits.set("",start);
 while(front.length&&used<k.budget&&hits.size<k.alternatives){
  // Deterministic route alternation with common open set and no fresh hidden information.
  const route=rankers[expanded%rankers.length];
  let best=0;for(let i=1;i<front.length;i++)if(score(front[i],route)<score(front[best],route))best=i;
  const p=front.splice(best,1)[0];expanded++;
  if(p.path.length>=c.horizon)continue;
  // Bounded macro rebinding; each attempted elementary transition charged identically.
  if(macros.length&&used<Math.floor(k.budget*.30)){
   for(const m of macros){
    if(used>=Math.floor(k.budget*.30)||p.path.length+m.roles.length>c.horizon)break;
    attemptedMacros++;let layer=[p];
    for(const role of m.roles){
     const next=[];for(const x of layer)for(const a of c.actions.filter(z=>z.role===role)){
      if(used>=Math.floor(k.budget*.30)||!meter())break;
      const s=step(c,x.s,a);if(s)next.push({s,path:x.path.concat(a.id),source:x.source.concat(m.id)});
     }
     layer=next.sort((a,b)=>score(a,"balanced")-score(b,"balanced")).slice(0,6);
     if(!layer.length)break;
    }
    for(const x of layer)if(x.path.length===p.path.length+m.roles.length){recombined++;add(x)}
   }
  }
  for(const a of c.actions){if(!meter())break;const s=step(c,p.s,a);if(s)add({s,path:p.path.concat(a.id),source:p.source})}
 }
 const alternatives=[...hits.values()].sort((a,b)=>a.path.length-b.path.length||roleSig(c,a.path).localeCompare(roleSig(c,b.path))).slice(0,k.alternatives).map((p,i)=>{
  const proof=replay(c,p.path);check(proof&&proof.goal,"internal replay refused");
  return {id:"plan-"+(i+1),path:p.path,state:proof.state,roles:roleSig(c,p.path).split(">").filter(Boolean),cost:p.path.length,source:[...new Set(p.source)]}
 });
 return {version:3,id:q.id,status:alternatives.length?"proposed":used>=k.budget?"abstain_budget":"abstain_no_verified_plan",used,budget:k.budget,alternatives,scope:"bounded typed state search; no global optimality, neural weights, or creative novelty certificate",method_program:[{node:"validate_typed_contract"},{node:"route_three_search_heuristics",expanded},{node:"bound_macro_rebinding",attemptedMacros,recombined},{node:"replay_all_proposals",count:alternatives.length}],diversity:{role_signatures:distinctRoles.size,unique_states:seen.size}};
}
function create(memory={}){
 const legacy=Legacy.create(memory),tickets=new Map();let serial=0;
 function request(q){if(q?.version!==3||q.goal!=="plan")return legacy.request(q);const safe=validate(q),out=plan(safe),ticket="r22/"+safe.id+"/"+(++serial);if(tickets.size>=64)tickets.delete(tickets.keys().next().value);tickets.set(ticket,{q:safe,alternatives:clone(out.alternatives)});return {...out,ticket}}
 function feedback(ticket,items){if(!ticket.startsWith("r22/"))return legacy.feedback(ticket,items);const r=tickets.get(ticket);check(r&&Array.isArray(items)&&items.length>0&&items.length<=r.alternatives.length,"ticket/items");const used=new Set();for(const f of items){const a=r.alternatives.find(z=>z.id===f.id);check(a&&!used.has(f.id)&&typeof f.ok==="boolean"&&f.receipt===digest({request:r.q,alternative:a,verifiedState:a.state,verdict:f.ok}),"receiver receipt");used.add(f.id);check(replay(r.q.context,a.path)?.goal,"replay")}tickets.delete(ticket);return legacy.memory()}
 return {request,feedback,memory:legacy.memory,legacyFeedback:legacy.legacyFeedback};
}
module.exports={create,validate,plan,replay,roleSig,digest,step,assess};
