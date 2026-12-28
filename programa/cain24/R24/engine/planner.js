"use strict";
/* R24 adaptive experimental route: only use an evidence-backed macro when the same work
 profile has >=3 successful independently validated comparisons, no failures, and cost gain. */
const R=require("../../R22/engine/planner"),M=require("../../R23/engine/planner");
const clone=x=>JSON.parse(JSON.stringify(x)),check=(x,m)=>{if(!x)throw Error(m||"invalid")};
function profile(q){const c=q.context;return [c.initial.length<=4?"small":"wide",c.target.length===1?"single":"multiple",c.actions.reduce((n,a)=>n+a.requires.length,0)/c.actions.length>=.75?"guarded":"free",c.horizon<=6?"short":"long",q.constraints.budget<=120?"tight":"roomy"].join("/")}
function accountBase(q,solver=R.plan){
 // Reserve replay work for all requested alternatives, charge actual independent runtime replay steps.
 const worst=q.context.horizon*q.constraints.alternatives,available=q.constraints.budget-worst;
 if(available<=0)return {version:3,id:q.id,status:"abstain_budget",used:0,budget:q.constraints.budget,alternatives:[],method_program:[{node:"verification_reserve",reserved:worst}]};
 const r=solver({...q,constraints:{...q.constraints,budget:available}}),verified=[];
 let used=r.used;for(const a of r.alternatives){if(solver!==R.plan){const j=R.replay(q.context,a.path);check(j?.goal,"verification")} // R.plan already replays once
 used+=a.path.length;verified.push(a)}
 check(used<=q.constraints.budget,"budget");
 return {...r,version:3,id:q.id,used,budget:q.constraints.budget,alternatives:verified,method_program:[...(r.method_program||[]),{node:"account_replay",used:verified.reduce((s,a)=>s+a.path.length,0)}]};
}
function attempt(q,macro,cap){
 const c=q.context,limit=Math.min(cap,q.constraints.budget),start={s:c.initial,path:[]};let layer=[start],used=0,replayed=0;
 const stop=()=>used>=limit;
 for(const role of macro.roles){
  let next=[];for(const x of layer)for(const action of c.actions.filter(a=>a.role===role)){
   if(stop()||x.path.length>=c.horizon)break;
   used++;const s=R.step(c,x.s,action);if(!s)continue;
   const path=x.path.concat(action.id);
   if(R.assess(c,s).miss===0&&used+path.length<=limit){
    const valid=R.replay(c,path);used+=path.length;replayed+=path.length;
    if(valid?.goal)return {used,replayed,alternative:{id:"plan-1",path,state:valid.state,roles:R.roleSig(c,path).split(">").filter(Boolean),cost:path.length,source:[macro.id]}}
   }
   next.push({s,path});
  }
  layer=next.sort((a,b)=>R.assess(c,a.s).miss-R.assess(c,b.s).miss||R.assess(c,a.s).dist-R.assess(c,b.s).dist).slice(0,8);
  if(!layer.length||stop())break;
 }
 return {used,replayed,alternative:null};
}
function macroSet(q,memory){
 const available=new Set(q.context.actions.map(a=>a.role)),base=M.clean(memory).patterns.filter(x=>x.positive>x.negative&&x.roles.every(r=>available.has(r)));
 const all=base.map(x=>({...x,parents:[x.id]}));for(const a of base)for(const b of base)if(a.id!==b.id&&a.roles.at(-1)===b.roles[0]){
  const roles=a.roles.concat(b.roles.slice(1));if(roles.length<=6)all.push({id:R.digest(roles),roles,parents:[a.id,b.id]})
 }
 return [...new Map(all.map(x=>[x.id,x])).values()].sort((a,b)=>b.roles.length-a.roles.length||a.id.localeCompare(b.id)).slice(0,48);
}
function eligible(q,memory){
 if(q.constraints.alternatives!==1||!memory?.planningR24?.records)return [];
 const allowed=new Map(macroSet(q,memory).map(x=>[x.id,x]));
 return memory.planningR24.records.filter(x=>x.profile===profile(q)&&allowed.has(x.macro)&&Number.isInteger(x.n)&&x.n>=3&&x.fail===0&&x.baseCost>0&&x.macroCost/x.baseCost<=.85&&Array.isArray(x.receipts)&&x.receipts.length>=3&&x.receipts.every(z=>typeof z==="string"&&/^[0-9a-f]{64}$/.test(z))).map(x=>({...x,pattern:allowed.get(x.macro),ratio:x.macroCost/x.baseCost})).sort((a,b)=>a.ratio-b.ratio||b.n-a.n);
}
function plan(q,memory={}){
 q=R.validate(q);const choices=eligible(q,memory);
 if(!choices.length)return {...accountBase(q),route:"base_no_evidence",eligible:0};
 const best=choices[0],cap=Math.min(Math.floor(q.constraints.budget*.4),Math.ceil(2*best.macroCost/best.n)+4);
 if(cap<1)return {...accountBase(q),route:"base_low_budget",eligible:choices.length};
 const result=attempt(q,best.pattern,cap);
 if(result.alternative)return {version:3,id:q.id,status:"proposed",used:result.used,budget:q.constraints.budget,alternatives:[result.alternative],route:"verified_adaptive_macro",eligible:choices.length,profile:profile(q),evidence_n:best.n,method_program:[{node:"verified_macro_rebind",used:result.used-replayed(result),id:best.macro},{node:"account_replay",used:result.replayed}]};
 const left=q.constraints.budget-result.used;
 if(left<=q.context.horizon)return {version:3,id:q.id,status:"abstain_budget",used:result.used,budget:q.constraints.budget,alternatives:[],route:"macro_exhausted",eligible:choices.length};
 const base=accountBase({...q,constraints:{...q.constraints,budget:left}});
 return {...base,used:result.used+base.used,budget:q.constraints.budget,route:"macro_failed_safe_fallback",eligible:choices.length,method_program:[{node:"macro_failed",used:result.used},...(base.method_program||[])]};
}
function replayed(x){return x.replayed}
function create(memory={}){
 const legacy=M.create(memory);return {request(q){return q?.version===3&&q.goal==="plan"?plan(q,memory):legacy.request(q)},feedback:legacy.feedback,memory(){return {...legacy.memory(),planningR24:clone(memory.planningR24||{records:[]})}}}
}
module.exports={create,profile,accountBase,attempt,plan,eligible,macroSet};
