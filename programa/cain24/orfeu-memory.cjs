"use strict";
const Lab=require("./R17/motores/laboratory"),Grafo=require("./R17/motores/grafo_aprendizado");
const {ReceiverNeural}=require("./receiver-neural-v2.cjs");
const {createHash}=require("crypto");
const canonical=x=>Array.isArray(x)?"["+x.map(canonical).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}":JSON.stringify(x);
const digest=x=>createHash("sha256").update(canonical(x)).digest("hex");
const assert=(x,m)=>{if(!x)throw Error(m)};
let raw="";process.stdin.setEncoding("utf8");process.stdin.on("data",x=>{raw+=x;if(raw.length>4000000)process.exit(2)});
process.stdin.on("end",()=>{try{
 const p=JSON.parse(raw),key="grafo-aprendizado:cain24-orfeu",newIds=new Set(p.added);
 assert(Array.isArray(p.rows)&&p.rows.length<=300&&new Set(p.rows.map(r=>r.receipt)).size===p.rows.length,"rows");
 let graph=p.state.graph||null;
 const storage={getItem:k=>k===key?graph:null,setItem:(k,v)=>{if(k===key)graph=v}};
 const g=new Grafo("cain24-orfeu",{tarefa:"nonmusic-synthetic-diagnostic",armazenamento:storage,maxEventos:1000});
 const rankPrior=Object.fromEntries(["weak-impulses","offset-impulses","noise-control"].map(c=>[c,g.sugerir(c,16)]));
 const features=["case","window","threshold","offset","noise","amplitude","base_recall","base_precision"];
 const map=new Map(p.rows.map(r=>{const d={...r};delete d.receipt;assert(digest(d)===r.receipt,"receipt hash");assert(r.schema===2&&r.features.length===8&&r.features.every(Number.isInteger)&&r.features.every(x=>x>=0&&x<=1000),"schema");return[r.receipt,r]}));
 const verify=e=>{const r=map.get(e.receipt);return !!r&&r.cycle===e.cycle&&r.label===e.y&&canonical(r.features.map(x=>x/1000))===canonical(e.x)};
 const n=new ReceiverNeural(Lab,{receiver:"orfeu",project:"synthetic_nonmusic_diagnostic",features,verify,saved:p.state.neural||null});
 for(const r of p.rows){if(!newIds.has(r.receipt))continue;
  const sig="local_mad_"+r.config.join("_");
  g.registrar(r.case,sig,"diagnostic-proposal",r.label===1,1,{engine:"24.0.1",synthetic:true},r.receipt);
  n.observe({receiver:n.receiver,project:n.project,schema:n.schema,cycle:r.cycle,x:r.features.map(x=>x/1000),y:r.label,receipt:r.receipt});
 }
 // Retain synthetic calibration receipts; no trained network is promoted into real audio workflows.
 const result=n.train();
 const neural={...result,samples:n.receipts.length,cycles:new Set(n.w.functionalReplay.map(r=>r.cycle)).size,trainingScope:"synthetic_calibration_only",productionScoring:false};
 console.log(JSON.stringify({state:{graph,neural:n.export()},stats:g.estatisticas(),ranking_previous:rankPrior,neural}));
}catch(e){console.error(String(e.message));process.exitCode=1}});

