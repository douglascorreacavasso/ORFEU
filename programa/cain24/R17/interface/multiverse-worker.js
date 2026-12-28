/* Isolated CPU worker. Inputs are structured-cloned world snapshots. */
'use strict';
importScripts('core.js','laboratory.js');
self.onmessage=event=>{
 const {index,world,cycles}=event.data||{};
 try{
  if(!Number.isInteger(index)||index<0||index>=16||!Number.isInteger(cycles)||cycles<1||cycles>100||!world||world.learning.observers.length)throw Error('Lote inválido ou observatório ativo');
  const w=CainLab.restore({schema:2,count:1,worlds:[world]}).worlds[0],events=[];
  for(let i=0;i<cycles;i++){const before=Autotelic.observe(w.agent),context=w.mission?.status==='pending'?'mission:'+w.mission.kind:w.reference?'reference':'free';const row=CainLab.tick(w);if(!Autotelic.check(w.agent)||w.mesh&&!CainLab.geometryOK(w.mesh)||w.mechanics?.rig&&!CainLab.rigOK(w.mechanics.rig))throw Error('Geometria inválida');events.push({cycle:w.agent.cycle,context,mode:w.mode,action:row.action,ok:row.ok,before,after:Autotelic.observe(w.agent),...(row.mesh?{mesh:row.mesh}:{}),...(row.mechanical?{mechanical:row.mechanical}:{}),...(row.functional?{functional:row.functional}:{}),...(row.adaptation?{adaptation:row.adaptation}:{}),...(row.discovery?{discovery:row.discovery}:{}),...(row.fragment?{fragment:row.fragment}:{})});}
  self.postMessage({ok:true,index,world:w,events});
 }catch(e){self.postMessage({ok:false,index,error:String(e.message||e)});}
};
