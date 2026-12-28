"use strict";
/* CAIN R23: verified structural transfer of action-role macros; legacy R19 stays independent. */
const R=require("../../R22/engine/planner"),L=require("../../R19/engine/contract");
const clone=x=>JSON.parse(JSON.stringify(x)),check=(x,m)=>{if(!x)throw Error(m||"invalid")},word=x=>typeof x==="string"&&/^[a-z][a-z0-9_-]{0,39}$/.test(x),hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
function clean(memory){
 const raw=memory?.planningR23,entries=[];
 for(const x of Array.isArray(raw?.patterns)?raw.patterns.slice(-96):[]){
  if(!x||!Array.isArray(x.roles)||x.roles.length<2||x.roles.length>4||!x.roles.every(word)||!Array.isArray(x.domains)||x.domains.length>12||!x.domains.every(word)||!Array.isArray(x.receipts)||!x.receipts.length||x.receipts.length>16||!x.receipts.every(hex)||!Number.isInteger(x.positive)||x.positive<0||x.positive>10000||!Number.isInteger(x.negative)||x.negative<0||x.negative>10000)continue;
  const id=R.digest(x.roles);if(x.id!==id)continue;entries.push({id,roles:clone(x.roles),domains:[...new Set(x.domains)],receipts:[...new Set(x.receipts)],positive:x.positive,negative:x.negative})
 }
 return {version:3,patterns:[...new Map(entries.map(x=>[x.id,x])).values()],verifiedFeedback:Number.isInteger(raw?.verifiedFeedback)&&raw.verifiedFeedback>=0&&raw.verifiedFeedback<=10000?raw.verifiedFeedback:0};
}
function patternsFor(q,s){
 const roles=new Set(q.context.actions.map(a=>a.role));let base=s.patterns.filter(x=>x.positive>x.negative&&x.roles.every(r=>roles.has(r))).map(x=>({...x,parents:[x.id],score:(x.positive-x.negative)/x.roles.length+.3*x.domains.length}));
 base.sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));
 // Join exact matching role suffix/prefix of proven primitives; resulting macro is a hypothesis, never trusted without transitions.
 const combined=[];
 for(const a of base.slice(0,10))for(const b of base.slice(0,10)){
  if(a.id===b.id||a.roles.at(-1)!==b.roles[0])continue;
  const roles=a.roles.concat(b.roles.slice(1));if(roles.length>5)continue;
  const id=R.digest(roles);combined.push({id,roles,parents:[a.id,b.id],score:(a.score+b.score)/2+.05});
 }
 return [...new Map([...base,...combined].map(x=>[x.id,x])).values()].sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id)).slice(0,6);
}
function create(memory={}){
 const legacy=L.create(memory),state=clean(memory),tickets=new Map();let serial=0;
 function request(q){
  if(q?.version!==3||q.goal!=="plan")return legacy.request(q);
  q=R.validate(q);const macros=patternsFor(q,state),core=R.plan(q),ticket="r23/"+q.id+"/"+(++serial);
  // Validation showed early macro reservation can waste work. Protect proven core search;
  // use only unused work budget to challenge/recombine its proposals. No holdout tuning.
  const remaining=q.constraints.budget-core.used;let secondary=null,out=core;
  if(core.alternatives.length&&remaining>=20){
   secondary=R.plan({...q,context:{...q.context,actions:q.context.actions.slice().reverse()},constraints:{...q.constraints,budget:remaining}},macros);
   const best=new Map();for(const a of [...core.alternatives,...secondary.alternatives]){
    const key=a.roles.join(">"),prev=best.get(key);if(!prev||a.cost<prev.cost)best.set(key,a);
   }
   const alternatives=[...best.values()].sort((a,b)=>a.cost-b.cost||a.roles.join(">").localeCompare(b.roles.join(">"))).slice(0,q.constraints.alternatives).map((a,i)=>({...a,id:"plan-"+(i+1)}));
   out={...core,alternatives,used:core.used+secondary.used,method_program:[...core.method_program,{node:"residual_budget_transfer",remaining,used:secondary.used},...secondary.method_program],diversity:{...core.diversity,role_signatures:best.size}};
  }
  if(tickets.size>=64)tickets.delete(tickets.keys().next().value);tickets.set(ticket,{q,alternatives:clone(out.alternatives)});
  return {...out,ticket,transfer:{available:macros.length,foreign_domain:macros.filter(m=>m.domains&&!m.domains.includes(q.context.domain)).length,composite_candidates:macros.filter(m=>m.parents.length>1).length,used_paths:out.alternatives.filter(a=>a.source.length).length,residual_challenge:!!secondary,residual_candidates:secondary?.alternatives?.length??0},scope:"CAIN R23 bounded planning & symbolic verified-role transfer; no neural training or global optimality"};
 }
 function memoryOut(){return {...legacy.memory(),planningR23:clone(state)}}
 function feedback(ticket,items){
  if(!ticket.startsWith("r23/")){legacy.feedback(ticket,items);return memoryOut()}
  const t=tickets.get(ticket);check(t&&Array.isArray(items)&&items.length>0&&items.length<=t.alternatives.length,"unknown/consumed ticket");
  const seen=new Set(),validated=[];
  for(const f of items){
   const a=t.alternatives.find(z=>z.id===f.id);check(a&&!seen.has(f.id)&&typeof f.ok==="boolean"&&hex(f.receipt)&&f.receipt===R.digest({request:t.q,alternative:a,verifiedState:a.state,verdict:f.ok}),"receiver receipt");seen.add(f.id);
   const verified=R.replay(t.q.context,a.path);check(verified?.goal&&JSON.stringify(verified.state)===JSON.stringify(a.state),"replay");
   validated.push([f,a]);
  }
  for(const [f,a] of validated){
   for(let n=2;n<=4;n++)for(let i=0;i+n<=a.roles.length;i++){
    const roles=a.roles.slice(i,i+n),id=R.digest(roles);let p=state.patterns.find(x=>x.id===id);
    if(!p&&!f.ok)continue; // no unapproved new pattern.
    if(!p){p={id,roles,domains:[],receipts:[],positive:0,negative:0};state.patterns.push(p)}
    if(f.ok)p.positive=Math.min(10000,p.positive+1);else p.negative=Math.min(10000,p.negative+1);
    p.domains=[...new Set([...p.domains,t.q.context.domain])].slice(-12);p.receipts=[...new Set([...p.receipts,f.receipt])].slice(-16);
   }
   state.verifiedFeedback=Math.min(10000,state.verifiedFeedback+1);
  }
  state.patterns=state.patterns.slice(-96);tickets.delete(ticket);return memoryOut();
 }
 return {request,feedback,memory:memoryOut,legacyFeedback:legacy.legacyFeedback};
}
module.exports={create,clean,patternsFor};
