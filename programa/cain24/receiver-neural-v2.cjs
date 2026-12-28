"use strict";
/* Adapter for CAIN's ORIGINAL laboratory MLP, not a new architecture.
   No domain features, receipt verification, or promotion assumed. The receiver
   must provide a dedicated descriptor schema and independently verified labels. */
const {createHash}=require("node:crypto");
const clone=x=>JSON.parse(JSON.stringify(x));
const digest=x=>createHash("sha256").update(JSON.stringify(x)).digest("hex");
const canonical=x=>Array.isArray(x)?"["+x.map(canonical).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}":JSON.stringify(x);
const snapshotDigest=x=>createHash("sha256").update(canonical(x)).digest("hex");
const ok=(v,m)=>{if(!v)throw Error(m)};
const name=x=>typeof x==="string"&&/^[a-z0-9_-]{1,70}$/.test(x);
const vec=x=>Array.isArray(x)&&x.length===8&&x.every(v=>typeof v==="number"&&Number.isFinite(v)&&v>=0&&v<=1);
class ReceiverNeural {
 constructor(lab,{receiver,project,features,verify,seed=17,saved=null}){
  ok(name(receiver)&&name(project)&&Array.isArray(features)&&features.length===8&&new Set(features).size===8&&features.every(name),"schema");
  ok(typeof verify==="function","independent verifier required");
  ok(Number.isInteger(seed)&&seed>0&&seed<=4294967295,"seed");
  this.lab=lab;this.receiver=receiver;this.project=project;this.features=features.slice();this.verify=verify;
  this.schema=digest({receiver,project,features,seed});this.seed=seed;
  this.initial=lab.neuralNew(seed);this.initial_sha=digest(this.initial);
  this.w={seed,functionalReplay:[],functionalGuard:null};this.receipts=[];
  if(saved)this.restore(saved);
 }
 observe(e){
  ok(e&&e.receiver===this.receiver&&e.project===this.project&&e.schema===this.schema,"cross-profile");
  ok(vec(e.x)&&[0,1].includes(e.y)&&Number.isSafeInteger(e.cycle)&&e.cycle>=0&&typeof e.receipt==="string"&&/^[a-f0-9]{64}$/.test(e.receipt),"example");
  ok(this.verify(clone(e))===true,"unverified receipt");
  if(this.receipts.includes(e.receipt))return false;
  ok(this.receipts.length<1000,"archive full; preserve before new epoch");
  const last=this.w.functionalReplay.at(-1);ok(!last||e.cycle>=last.cycle,"cycle order");
  ok(!this.w.functionalGuard?.reserved.includes(e.cycle),"validation sealed");
  this.w.functionalReplay.push({cycle:e.cycle,x:clone(e.x),y:e.y});this.receipts.push(e.receipt);return true;
 }
 train(){
  const rows=this.w.functionalReplay,cycles=[...new Set(rows.map(x=>x.cycle))];
  if(rows.length<20||cycles.length<5)return {status:"cold_start",samples:rows.length,cycles:cycles.length};
  const reserved=this.w.functionalGuard?.reserved??cycles.slice(Math.floor(cycles.length*.8));
  const train=rows.filter(x=>!reserved.includes(x.cycle)),val=rows.filter(x=>reserved.includes(x.cycle));
  if(![train,val].every(a=>a.some(x=>x.y===0)&&a.some(x=>x.y===1)))return{status:"insufficient_classes"};
  const old=this.w.functionalGuard?digest(this.w.functionalGuard.net):this.initial_sha;
  const r=this.lab.guardedFunctionalTrain(this.w);
  if(!r.accepted)ok(digest(this.w.functionalGuard.net)===old,"rejection changed weights");
  return {status:"candidate_validation",...r,weights_sha:digest(this.w.functionalGuard.net),independent_acceptance_required:true};
 }
 score(x){
  ok(vec(x),"descriptor");
  if(!this.w.functionalGuard?.accepted)return{status:"cold_start"};
  return {status:"consultative",probability:this.lab.neuralForward(this.w.functionalGuard.net,x).p};
 }
 export(){
  const data={snapshot_format:2,schema:this.schema,receiver:this.receiver,project:this.project,features:this.features,initial_sha:this.initial_sha,seed:this.seed,state:clone(this.w),receipts:clone(this.receipts)};
  return {...data,sha:snapshotDigest(data)};
 }
 restore(s){
  ok(s&&(s.snapshot_format===2||s.snapshot_format===undefined),"snapshot format");
  const data=Object.fromEntries(Object.entries(s).filter(([k])=>k!=="sha"));
  ok(s.sha===(s.snapshot_format===2?snapshotDigest(data):digest(data)),"snapshot corrupt");
  ok(s.schema===this.schema&&s.receiver===this.receiver&&s.project===this.project&&s.initial_sha===this.initial_sha&&s.seed===this.seed&&JSON.stringify(s.features)===JSON.stringify(this.features),"foreign state");
  const rows=s.state?.functionalReplay,rec=s.receipts;
  ok(s.state.seed===this.seed&&Array.isArray(rows)&&rows.length<=1000&&Array.isArray(rec)&&rec.length===rows.length&&new Set(rec).size===rec.length,"state");
  ok(rows.every((e,i)=>vec(e.x)&&[0,1].includes(e.y)&&Number.isSafeInteger(e.cycle)&&e.cycle>=0&&(i===0||e.cycle>=rows[i-1].cycle)&&/^[a-f0-9]{64}$/.test(rec[i])),"rows");
  ok(rows.every((e,i)=>this.verify({receiver:this.receiver,project:this.project,schema:this.schema,...clone(e),receipt:rec[i]})===true),"unverified stored receipt");
  if(s.state.functionalGuard){
   const g=s.state.functionalGuard;const observed=rows.filter(e=>g.reserved.includes(e.cycle));
   ok(snapshotDigest(observed)===snapshotDigest(g.validation)&&Math.abs(this.lab.functionalBCELoss(g.net,g.validation)-g.bestLoss)<1e-8,"validation integrity");
  }
  const validationWorld=this.lab.create(this.seed,1);validationWorld.worlds[0].functionalReplay=clone(rows);validationWorld.worlds[0].functionalGuard=clone(s.state.functionalGuard);this.lab.restore(validationWorld);
  this.w=clone(s.state);this.receipts=clone(rec);
 }
}
module.exports={ReceiverNeural,digest,snapshotDigest};
