/* CAIN Autotelic — experimental, local, no executable actions. */
(function(root){
'use strict';
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)), finite=Number.isFinite;
const KINDS=['sphere','cube','ring','pyramid'],FIELDS=['x','y','z','r','hue','kind'],ROOM=['x','y','z','gravity'];
const MAX=96, DIM=9, LIMIT=600;
const clone=x=>JSON.parse(JSON.stringify(x));
function rnd(s){let x=s.seed|0;x^=x<<13;x^=x>>>17;x^=x<<5;s.seed=x>>>0||1;return s.seed/4294967296;}
function pick(s,a){return a[Math.floor(rnd(s)*a.length)];}
function state(seed=12345){return {version:1,seed:seed>>>0||1,world:{x:5,y:5,z:5,gravity:0},objects:[],serial:0,cycle:0,model:{},goals:[],goal:null,archive:[],trace:[],feedback:[],stimulus:null,inbox:[],activeInput:null,inputSignal:null,visualRef:null,visualPlane:false,scienceEnabled:false,more:0,skills:[],skillMemory:[],episodes:[],skillStats:{discovered:0,proposed:0,executed:0,rejected:0,composed:0,compoundExecuted:0,physicalSteps:0,archived:0,recallTrials:0,recallWins:0,memoryEvictions:0},stats:{attempts:0,accepted:0,blocked:0,roomChanges:0,goalHits:0,feedback:0,erased:0},last:null};}
function inside(o,w){return ['x','y','z'].every(k=>Math.abs(o[k])+o.r<=w[k]+1e-8);}
function validObject(o){return o&&KINDS.includes(o.kind)&&['x','y','z','r','hue'].every(k=>finite(o[k]))&&o.r>=.18&&o.r<=1.2&&o.hue>=0&&o.hue<360;}
function fits(o,w,objects,ignore){return validObject(o)&&inside(o,w)&&objects.every(p=>p.id===ignore||Math.hypot(o.x-p.x,o.y-p.y,o.z-p.z)>=o.r+p.r+.035-1e-8);}
function check(s){return s.objects.length<=MAX&&s.objects.every(o=>fits(o,s.world,s.objects,o.id))&&new Set(s.objects.map(o=>o.id)).size===s.objects.length;}
function observe(s){
 const o=s.objects,n=o.length,w=s.world;
 const kinds=KINDS.map(k=>o.filter(p=>p.kind===k).length/Math.max(1,n));
 const diversity=kinds.reduce((sum,p)=>sum+(p>0?-p*Math.log(p):0),0)/Math.log(4);
 const fill=o.reduce((sum,p)=>sum+4*Math.PI*p.r**3/3,0)/(8*w.x*w.y*w.z);
 const spread=n?o.reduce((sum,p)=>sum+Math.hypot(p.x/w.x,p.y/w.y,p.z/w.z)/Math.sqrt(3),0)/n:0;
 const color=n?o.reduce((sum,p)=>sum+(1+Math.cos(p.hue*Math.PI/180))/2,0)/n:0;
 const height=n?o.reduce((sum,p)=>sum+(p.y/w.y+1)/2,0)/n:0;
 const scale=n?o.reduce((sum,p)=>sum+(p.r-.18)/1.02,0)/n:0;
 return [n/MAX,clamp(fill*8,0,1),diversity,spread,color,height,scale,((w.x+w.y+w.z)/3-4)/8,w.gravity/12];
}
function distance(a,b){return Math.sqrt(a.reduce((sum,x,i)=>sum+(x-b[i])**2,0)/DIM);}
function boundedPush(a,v,n){a.push(v);if(a.length>n)a.shift();}
function key(a){return a.op==='world'?'world:'+a.field+':'+Math.sign(a.delta):a.op==='edit'?'edit:'+a.field+':'+Math.sign(a.delta):a.op;}
function candidate(s){
 const n=s.objects.length,op=pick(s,n?['new','copy','edit','edit','world','erase']:['new','new','world']);
 const delta=()=> (rnd(s)<.5?-1:1)*(.15+rnd(s)*.65);
 if(op==='world')return {op,field:pick(s,ROOM),delta:delta()};
 if(op==='new'){
  const w=s.world,r=.22+rnd(s)*.65;
  return {op,object:{kind:pick(s,KINDS),r,hue:Math.floor(rnd(s)*360),x:(rnd(s)*2-1)*(w.x-r),y:(rnd(s)*2-1)*(w.y-r),z:(rnd(s)*2-1)*(w.z-r)}};
 }
 const p=pick(s,s.objects);
 if(op==='copy')return {op,id:p.id,axis:pick(s,['x','y','z']),delta:(rnd(s)<.5?-1:1)*(p.r*2+.05+rnd(s)*1.5)};
 if(op==='erase')return {op,id:p.id};
 return {op,id:p.id,field:pick(s,FIELDS),delta:delta()};
}
// Atomic transition: a rejected action never alters geometry or IDs.
function apply(s,a){
 if(!a||typeof a!=='object')return {ok:false,reason:'invalid'};
 let o,w=s.world,p=s.objects.find(x=>x.id===a.id),i=s.objects.indexOf(p);
 if(a.op==='world'){
  if(!ROOM.includes(a.field)||!finite(a.delta)||Math.abs(a.delta)>1)return {ok:false,reason:'invalid'};
  const next={...w,[a.field]:clamp(w[a.field]+a.delta,a.field==='gravity'?0:4,a.field==='gravity'?12:12)};
  if(next[a.field]===w[a.field])return {ok:false,reason:'limite físico'};
  if(!s.objects.every(x=>inside(x,next)))return {ok:false,reason:'parede ocupada'};
  s.world=next;return {ok:true,reason:'propriedade alterada'};
 }
 if(a.op==='erase'&&p){s.objects.splice(i,1);return {ok:true,reason:'retirada'};}
 if(a.op==='new'||a.op==='copy'){
  if(s.objects.length>=MAX)return {ok:false,reason:'capacidade'};
  if(a.op==='copy'){
   if(!p||!['x','y','z'].includes(a.axis)||!finite(a.delta)||Math.abs(a.delta)>5)return {ok:false,reason:'invalid'};
   o={...p,[a.axis]:p[a.axis]+a.delta};
  }else{o=a.object?Object.fromEntries(['kind','r','hue','x','y','z'].map(k=>[k,a.object[k]])):null;}
  if(!fits(o,w,s.objects,undefined))return {ok:false,reason:'espaço indisponível'};
  s.objects.push({...o,id:++s.serial});return {ok:true,reason:'materialização'};
 }
 if(a.op==='edit'&&p&&FIELDS.includes(a.field)&&finite(a.delta)&&Math.abs(a.delta)<=1){
  o={...p};const k=a.field;
  if(k==='kind')o.kind=KINDS[(KINDS.indexOf(p.kind)+(a.delta>0?1:3))%4];
  else if(k==='hue')o.hue=(p.hue+Math.round(a.delta*90)+360)%360;
  else if(k==='r')o.r=clamp(p.r+a.delta*.25,.18,1.2);
  else o[k]+=a.delta;
  if(!fits(o,w,s.objects,p.id))return {ok:false,reason:'espaço indisponível'};
  s.objects[i]=o;return {ok:true,reason:'propriedade alterada'};
 }
 return {ok:false,reason:'invalid'};
}
// Quasistatic downward relaxation: conservative contact, no kinetic solver.
function physics(s){
 const g=s.world.gravity;if(!g)return;
 const order=s.objects.slice().sort((a,b)=>a.y-b.y||a.id-b.id);
 for(const o of order){
  let move=Math.min(.12,g*.012),lo=0,hi=move;
  for(let j=0;j<9;j++){const mid=(lo+hi)/2,q={...o,y:o.y-mid};if(fits(q,s.world,s.objects,o.id))lo=mid;else hi=mid;}
  o.y-=lo;
 }
}
function target(s,obs){
 const previous=s.archive.length&&rnd(s)<.6?pick(s,s.archive):obs;
 const v=previous.slice(),axis=Math.floor(rnd(s)*DIM);
 const sign=v[axis]<.12?1:v[axis]>.88?-1:rnd(s)<.5?-1:1;
 v[axis]=clamp(v[axis]+sign*(.12+rnd(s)*.48),0,1);
 return {vector:v,axis,start:s.cycle,best:distance(obs,v),initial:distance(obs,v),id:s.cycle,progress:0};
}
function preference(s,v){
 if(!s.feedback.length)return 0;
 let sum=0,total=0;
 for(const f of s.feedback){const weight=Math.exp(-8*distance(v,f.vector));sum+=f.sign*weight;total+=weight;}
 return total?sum/(total+1):0;
}
function stimulusScore(s,v){
 if(Array.isArray(s.inputSignal)&&s.inputSignal.length===2&&s.inputSignal.every(x=>Number.isFinite(x)&&x>=0&&x<=1))return 1-(Math.abs(v[2]-s.inputSignal[0])+Math.abs(v[1]-s.inputSignal[1]))/2;
 if(!s.stimulus)return 0;
 const f=s.stimulus.features;
 return 1-(Math.abs(v[4]-f.warm)+Math.abs(v[2]-f.diversity)+Math.abs(v[5]-f.brightness))/3;
}
// Independent implementation inspired by Primitive and Learning to Paint.
// UCI Optical Recognition of Handwritten Digits, DOI 10.24432/C50P49, CC BY 4.0.
// scikit-learn 1.8.0 load_digits, 12 unlabelled diversity exemplars from 1797 images.
// Source row indices: 424,1626,1308,447,734,194,1595,1259,527,1311,1078,1264.
const SCIENCE_PATTERNS=["004fd30001gdgf1006f04g4003fege00004ggb0000bc8g5000gacg30007gd700","000b9000000be000000bd000000fd000000dd000000d9000000aa0000009b000","00005f100000bg100008fg3002df5g0008e23g0000004f0000005f0000005g10","000acfgd006f64e900a603e201e10c6000305d000001d3000006d000000e6000","00083000002g8000009f100000ca000000e7000000afgge1004g14f60005efa0","0000b5000008g200004fg30000c6g30005f0f53006gggb400000e0000000c200","02fg5000004b9000000d7210018gega00agf710000e8000001g3000002f10000","07ggggb008g9601003g3000000bc0000004g1000040e4000099g300005fd0000","006d0000008g2000006g3000003f6000000aa0000003f000007aec51006ggggc","0001g300000ab000001e3000007c039000e20a7006d5be100bggg9000121e100","020890000d5e87000c5209000750035003a002a001d001c0005d59d00009gg70","000ea00003egd0002ggg50001bef1000008g1000007g1000001f5000000dd000"];
function scienceRef(index){return {mass:Array.from(SCIENCE_PATTERNS[index%SCIENCE_PATTERNS.length],v=>parseInt(v,17)/16),hues:Array(64).fill(-1)};}
function validVisual(ref){return !!ref&&Array.isArray(ref.mass)&&ref.mass.length===64&&ref.mass.every(v=>finite(v)&&v>=0&&v<=1)&&ref.mass.some(v=>v>0)&&Array.isArray(ref.hues)&&ref.hues.length===64&&ref.hues.every(v=>finite(v)&&(v===-1||v>=0&&v<360));}
function visualFromPixels(rgba){
 if(!rgba||rgba.length!==1024)return null;
 const cells=[],border=[];
 for(let y=0;y<8;y++)for(let x=0;x<8;x++){
  let rgb=[0,0,0];for(let dy=0;dy<2;dy++)for(let dx=0;dx<2;dx++){const k=((y*2+dy)*16+x*2+dx)*4;for(let j=0;j<3;j++)rgb[j]+=rgba[k+j]/4;}
  cells.push(rgb);if(x===0||x===7||y===0||y===7)border.push(rgb);
 }
 const bg=[0,1,2].map(j=>border.reduce((sum,p)=>sum+p[j],0)/border.length);
 let mass=cells.map(p=>Math.hypot(...p.map((v,j)=>v-bg[j]))/(255*Math.sqrt(3)));
 const max=Math.max(...mass);mass=max<.025?mass.map(()=>1):mass.map(v=>v/max);
 const hues=cells.map(([r,g,b])=>{const hi=Math.max(r,g,b),lo=Math.min(r,g,b),d=hi-lo;if(d<20)return -1;const h=hi===r?(g-b)/d:hi===g?2+(b-r)/d:4+(r-g)/d;return (h*60+360)%360;});
 return {mass,hues};
}
// Fixed front projection, independent of camera; density proxy, not an exact rendering.
function visualScore(s,ref=s.visualRef){
 if(!validVisual(ref)||!s.objects.length)return 0;
 const mass=Array(64).fill(0),colors=Array(64).fill(0),w=s.world;
 for(const o of s.objects){
  if(s.visualPlane&&Math.abs(o.z)>o.r+.35)continue;
  const cx=(o.x/w.x+1)*4-.5,cy=(1-o.y/w.y)*4-.5,sigma=Math.max(.38,o.r*4/Math.min(w.x,w.y));
  for(let y=Math.max(0,Math.floor(cy-2));y<=Math.min(7,Math.ceil(cy+2));y++)for(let x=Math.max(0,Math.floor(cx-2));x<=Math.min(7,Math.ceil(cx+2));x++){
   const i=y*8+x,k=Math.exp(-((x-cx)**2+(y-cy)**2)/(2*sigma*sigma))*o.r;
   mass[i]+=k;colors[i]+=k*(ref.hues[i]<0?1:(1+Math.cos((o.hue-ref.hues[i])*Math.PI/180))/2);
  }
 }
 const total=mass.reduce((a,b)=>a+b,0),target=ref.mass.reduce((a,b)=>a+b,0);let score=0;
 if(!total||!target)return 0;
 for(let i=0;i<64;i++)if(mass[i])score+=Math.min(mass[i]/total,ref.mass[i]/target)*(.7+.3*colors[i]/mass[i]);
 return clamp(score,0,1);
}
function visualCandidate(s,ref){
 const a=candidate(s);if(a.op!=='new')return a;
 let u=rnd(s)*ref.mass.reduce((a,b)=>a+b,0),i=0;
 while(i<63&&u>ref.mass[i]){u-=ref.mass[i];i++;}
 const o=a.object,w=s.world;
 o.x=clamp(((i%8+rnd(s))/4-1)*w.x,-w.x+o.r,w.x-o.r);
 o.y=clamp((1-(Math.floor(i/8)+rnd(s))/4)*w.y,-w.y+o.r,w.y-o.r);
 if(s.visualPlane)o.z=(rnd(s)-.5)*Math.min(.8,o.r*2);
 if(ref.hues[i]>=0)o.hue=(ref.hues[i]+(rnd(s)-.5)*30+360)%360;
 return a;
}
function visualGain(s,a,before){
 if(a.op==='world')return 0;
 const q={world:{...s.world},objects:s.objects.map(o=>({...o})),serial:s.serial,visualPlane:s.visualPlane};
 if(!apply(q,a).ok)return -.08;
 return visualScore(q,s.visualRef)-before;
}
function prediction(s,a,obs,predictor=null){
 const m=s.model[key(a)],base=m?obs.map((v,i)=>clamp(v+m.delta[i],0,1)):obs;
 if(predictor){const v=predictor(a,obs,base);if(Array.isArray(v)&&v.length===DIM&&v.every(x=>finite(x)&&x>=0&&x<=1))return v;}
 return base;
}
function select(s,obs,mode,audit=null,policy=null,predictor=null){
 const perceptual=mode==='learn'&&validVisual(s.visualRef);
 const directed=mode==='learn'&&policy;
 const options=Array.from({length:12},(_,i)=>directed&&i>=3&&policy.propose?policy.propose(s,()=>rnd(s),()=>candidate(s)):perceptual&&i>=8?visualCandidate(s,s.visualRef):candidate(s));
 if(mode==='random'||rnd(s)<(directed?.10:.32))return options[0];
 const visualBefore=perceptual&&!directed?visualScore(s):0,taskBefore=directed?policy.score(s):0;
 const score=a=>{
  const m=s.model[key(a)],p=prediction(s,a,obs,predictor);
  const progress=distance(obs,s.goal.vector)-distance(p,s.goal.vector);
  const novelty=s.archive.length?Math.min(...s.archive.slice(-60).map(v=>distance(v,p))):distance(obs,p);
  const uncertainty=m?.n?1/Math.sqrt(m.n):1;
  const neutral=progress*4+novelty*.8+uncertainty*.25+(m?.success??.5)*.15+preference(s,p)*.12;
  if(directed){const q={...s,world:{...s.world},objects:s.objects.map(o=>({...o}))};const out=apply(q,a);if(out.ok)physics(q);const gain=out.ok?policy.score(q)-taskBefore:-.25;return {neutral,total:neutral*.12+gain*12-(a.op==='world'?.025:0)};}
  return {neutral,total:neutral+stimulusScore(s,p)*.14+(perceptual?3.5*visualGain(s,a,visualBefore):0)};
 };
 const ranked=options.map((a,i)=>({a,i,...score(a)}));
 const winner=ranked.slice().sort((a,b)=>b.total-a.total||a.i-b.i)[0];
 if(audit){const neutral=ranked.slice().sort((a,b)=>b.neutral-a.neutral||a.i-b.i)[0];audit.evaluated=true;audit.changed=winner.i!==neutral.i;}
 return winner.a;
}

// A discovered operation is a bounded declarative sequence, not generated code.
// Selectors use relative object age; positions of new objects use room fractions.
const SKILL_LIMIT=48,MEMORY_LIMIT=256,MAX_SKILL_STEPS=8;
function template(s,a){
 if(a.op==='world')return {op:a.op,field:a.field,delta:a.delta};
 if(a.op==='new'){
  const o=a.object;if(!validObject(o))return null;
  return {op:'new',object:{kind:o.kind,r:o.r,hue:o.hue,x:o.x/s.world.x,y:o.y/s.world.y,z:o.z/s.world.z}};
 }
 if(a.op==='copy'||a.op==='edit'){
  const rank=s.objects.slice().sort((a,b)=>b.id-a.id).findIndex(o=>o.id===a.id);
  if(rank<0||rank>=MAX)return null;
  return a.op==='copy'?{op:a.op,rank,axis:a.axis,delta:a.delta}:{op:a.op,rank,field:a.field,delta:a.delta};
 }
 return null; // Do not package destructive actions into automatic sequences.
}
function validTemplate(t){
 if(!t||typeof t!=='object')return false;
 if(t.op==='world')return ROOM.includes(t.field)&&finite(t.delta)&&Math.abs(t.delta)<=1;
 if(t.op==='new')return validObject(t.object)&&['x','y','z'].every(k=>Math.abs(t.object[k])<=1);
 if(!Number.isInteger(t.rank)||t.rank<0||t.rank>=MAX||!finite(t.delta))return false;
 return t.op==='copy'?['x','y','z'].includes(t.axis)&&Math.abs(t.delta)<=5:t.op==='edit'&&FIELDS.includes(t.field)&&Math.abs(t.delta)<=1;
}
function instantiate(s,t){
 if(!validTemplate(t))return null;
 if(t.op==='world')return {op:t.op,field:t.field,delta:t.delta};
 if(t.op==='new'){const o={...t.object};for(const k of ['x','y','z'])o[k]*=s.world[k];return {op:'new',object:o};}
 const p=s.objects.slice().sort((a,b)=>b.id-a.id)[t.rank];if(!p)return null;
 return t.op==='copy'?{op:t.op,id:p.id,axis:t.axis,delta:t.delta}:{op:t.op,id:p.id,field:t.field,delta:t.delta};
}
function signature(steps){
 return JSON.stringify(steps.map(t=>JSON.parse(JSON.stringify(t,(k,v)=>typeof v==='number'?Math.round(v*100)/100:v))));
}
function skillTrial(s,steps){
 if(!Array.isArray(steps)||steps.length<2||steps.length>MAX_SKILL_STEPS||!steps.every(validTemplate))return {ok:false,reason:'sequência inválida'};
 const sandbox={world:{...s.world},objects:s.objects.map(o=>({...o})),serial:s.serial,visualPlane:s.visualPlane};
 const actions=[];
 for(const t of steps){
  const a=instantiate(sandbox,t);if(!a)return {ok:false,reason:'alvo indisponível'};
  const out=apply(sandbox,a);if(!out.ok)return {ok:false,reason:out.reason};
  physics(sandbox);actions.push(a);
 }
 if(!check(sandbox))return {ok:false,reason:'invariante física'};
 return {ok:true,world:sandbox.world,objects:sandbox.objects,serial:sandbox.serial,after:observe(sandbox),actions};
}
// Keep recent working memory small, retain older discoveries in a second tier.
function archiveSkill(s,skill){
 if(s.skillMemory.some(x=>x.id===skill.id))return;
 s.skillMemory.push(skill);s.skillStats.archived++;
 if(s.skillMemory.length>MEMORY_LIMIT){
  // Keep empirically successful operations ahead of unproven/rejected ones.
  const value=x=>x.wins>0?2+x.wins/(x.tests+1)+x.mean:x.tests===0?1:Math.max(0,x.mean);
  let worst=0;
  for(let i=1;i<s.skillMemory.length;i++)if(value(s.skillMemory[i])<value(s.skillMemory[worst]))worst=i;
  s.skillMemory.splice(worst,1);s.skillStats.memoryEvictions++;
 }
}
function rememberSkill(s,skill){
 s.skills.push(skill);
 if(s.skills.length>SKILL_LIMIT)archiveSkill(s,s.skills.shift());
}
// Composition follows actual consecutive successful episodes, not a preset library.
function learnEpisode(s,steps,before,after,goalId,parent=null,taskBefore=null,taskAfter=null){
 if(!Array.isArray(steps)||!steps.length||!steps.every(validTemplate)){s.episodes=[];return;}
 const prev=s.episodes[s.episodes.length-1];
 if(prev&&prev.goal===goalId&&prev.cycle===s.cycle-1&&prev.steps.length+steps.length<=MAX_SKILL_STEPS){
  const gain=Number.isFinite(taskAfter)&&Number.isFinite(prev.taskBefore)?taskAfter-prev.taskBefore:distance(prev.before,s.goal.vector)-distance(after,s.goal.vector);
  if(gain>.012){
   const combined=[...prev.steps,...steps],id=signature(combined),parents=[prev.parent,parent].filter(Boolean);
   if(!s.skills.some(x=>x.id===id)&&!s.skillMemory.some(x=>x.id===id)){
    const depth=parents.length?1+Math.max(prev.depth||0,parent?parent.depth:0):1;
    rememberSkill(s,{id,steps:clone(combined),origin:[prev.cycle,s.cycle],gain,tests:0,wins:0,mean:0,depth,parents:parents.map(x=>({id:x.id,depth:x.depth}))});
    s.skillStats.discovered++;if(parents.length)s.skillStats.composed++;
   }
  }
 }
 s.episodes=[{steps:clone(steps),before:before.slice(),goal:goalId,cycle:s.cycle,parent:parent?{id:parent.id,depth:parent.depth}:null,depth:parent?.depth||0, ...(Number.isFinite(taskBefore)?{taskBefore}:{})}];
}
function selectSkill(s,before,primitive,policy=null,predictor=null){
 if(!s.skills.length||rnd(s)>=.3)return null;
 const score=x=>(x.tests?x.mean:.015)+.03/Math.sqrt(x.tests+1)-.002*(x.steps.length-2);
 const possible=s.skills.slice().sort((a,b)=>score(b)-score(a)||a.id.localeCompare(b.id)).slice(0,6);
 const recall=s.skillMemory.length>0&&(s.skillStats.proposed+1)%5===0;
 const skill=pick(s,recall?s.skillMemory:possible);s.skillStats.proposed++;if(recall)s.skillStats.recallTrials++;
 const trial=skillTrial(s,skill.steps);skill.tests++;
 const base=distance(before,s.goal.vector);
 // Equal horizon: the alternative takes exactly the same number of primitive steps.
 const control={...s,world:{...s.world},objects:s.objects.map(o=>({...o}))},controlActions=[];
 for(let i=0;i<skill.steps.length;i++){
  const a=i===0?primitive:select(control,observe(control),'learn',null,policy,predictor);controlActions.push(a);apply(control,a);physics(control);
 }
 const controlGain=policy?policy.score(control)-policy.score(s):base-distance(observe(control),s.goal.vector);
 const gain=trial.ok?(policy?policy.score(trial)-policy.score(s):base-distance(trial.after,s.goal.vector)):0;
 const visualOK=policy||!validVisual(s.visualRef)||!trial.ok||visualScore(trial,s.visualRef)>=visualScore(s)-.025;
 const win=trial.ok&&gain>.008&&gain>controlGain+.004&&visualOK;
 skill.mean+=(gain-skill.mean)/skill.tests;if(win){skill.wins++;s.skillStats.executed++;if(skill.steps.length>2)s.skillStats.compoundExecuted++;if(recall){s.skillStats.recallWins++;s.skillMemory.splice(s.skillMemory.indexOf(skill),1);rememberSkill(s,skill);}return {skill,trial,gain,controlGain,controlActions,recall};}
 s.skillStats.rejected++;return null;
}

function tick(s,mode='learn',policy=null,predictor=null){
 const taskBefore=mode==='learn'&&policy?policy.score(s):null;
 const before=observe(s);if(!s.goal||s.cycle-s.goal.start>=45||s.goal.best<.035){if(s.goal){boundedPush(s.goals,{...s.goal,ended:s.cycle},120);}s.goal=target(s,before);}
 const inputAudit=mode==='learn'&&s.activeInput!==null?{id:s.activeInput,evaluated:false,changed:false}:null;
 const a=select(s,before,mode,inputAudit,policy,predictor),p=prediction(s,a,before,predictor),t=template(s,a);
 const chosen=mode==='learn'?selectSkill(s,before,a,policy,predictor):null;
 let out,k;
 if(chosen){const q=chosen.trial;s.world=q.world;s.objects=q.objects;s.serial=q.serial;out={ok:true,reason:'sequência aprendida · '+q.actions.length+' passos'};k='skill';}
 else{out=apply(s,a);physics(s);k=key(a);}
 s.cycle++;
 const after=observe(s),delta=after.map((v,i)=>v-before[i]);
 if(mode!=='random'&&!chosen){
  const m=s.model[k]||(s.model[k]={n:0,delta:Array(DIM).fill(0),success:.5,error:0});
  m.n++;const rate=Math.max(.025,1/m.n);
  for(let i=0;i<DIM;i++)m.delta[i]+=(delta[i]-m.delta[i])*rate;
  m.success+=((out.ok?1:0)-m.success)*rate;m.error+=(distance(p,after)-m.error)*rate;
 }
 if(mode==='learn'&&out.ok)learnEpisode(s,chosen?chosen.skill.steps:t?[t]:[],before,after,s.goal.id,chosen?chosen.skill:null,taskBefore,mode==='learn'&&policy?policy.score(s):null);else s.episodes=[];
 s.skillStats.physicalSteps+=chosen?chosen.trial.actions.length:1;
 const d=distance(after,s.goal.vector),old=s.goal.best;
 s.goal.best=Math.min(d,old);s.goal.progress=s.goal.initial-s.goal.best;
 if(old>=.035&&d<.035)s.stats.goalHits++;
 s.stats.attempts++;s.stats[out.ok?'accepted':'blocked']++;if(out.ok)s.stats.roomChanges+=chosen?chosen.trial.actions.filter(x=>x.op==='world').length:a.op==='world'?1:0;
 if(out.ok)boundedPush(s.archive,after,LIMIT);
 const row={cycle:s.cycle,action:chosen?{op:'skill',steps:chosen.trial.actions}:a,key:k,ok:out.ok,reason:out.reason,goal:s.goal.id,progress:old-d,predictionError:chosen?null:distance(p,after),...(inputAudit&&!chosen?{inputAudit}:{}),...(chosen?{skill:{id:chosen.skill.id,gain:chosen.gain,controlGain:chosen.controlGain,controlActions:chosen.controlActions,origin:chosen.skill.origin,depth:chosen.skill.depth||1,parents:chosen.skill.parents||[],recalled:chosen.recall}}:{})};
 boundedPush(s.trace,row,250);s.last=row;return row;
}
function feedback(s,sign){if(sign!==1&&sign!==-1)return false;boundedPush(s.feedback,{vector:observe(s),sign,cycle:s.cycle},100);s.stats.feedback++;return true;}
function erase(s,id){const out=apply(s,{op:'erase',id});if(out.ok){s.episodes=[];s.stats.erased++;boundedPush(s.trace,{cycle:s.cycle,key:'observador:erase',ok:true,reason:'remoção manual',id},250);}return out.ok;}
function setStimulus(s,f){if(!f||!['warm','diversity','brightness'].every(k=>finite(f[k])&&f[k]>=0&&f[k]<=1))return false;s.stimulus={features:{warm:f.warm,diversity:f.diversity,brightness:f.brightness}};return true;}
function restore(raw){
 if(!raw||raw.version!==1||!raw.world||!Array.isArray(raw.objects)||raw.objects.length>MAX||!ROOM.every(k=>finite(raw.world[k])&&raw.world[k]>=(k==='gravity'?0:4)&&raw.world[k]<=12))throw Error('sessão inválida');
 if(!raw.objects.every(o=>validObject(o)&&Number.isSafeInteger(o.id)&&o.id>0)||!check(raw))throw Error('geometria inválida');
 const s={...state(raw.seed),...raw};if(!Number.isSafeInteger(s.serial)||s.serial<Math.max(0,...s.objects.map(o=>o.id)))throw Error('identidade inválida');
 const vec=v=>Array.isArray(v)&&v.length===DIM&&v.every(x=>finite(x)&&x>=0&&x<=1);
 if(!Number.isSafeInteger(s.cycle)||s.cycle<0||!Array.isArray(s.archive)||!s.archive.every(vec)||!Array.isArray(s.feedback)||!s.feedback.every(f=>vec(f.vector)&&[1,-1].includes(f.sign))||!Array.isArray(s.trace)||!Array.isArray(s.goals)||!s.model||typeof s.model!=='object')throw Error('memória inválida');
 s.archive=s.archive.slice(-LIMIT);s.feedback=s.feedback.slice(-100);s.trace=s.trace.slice(-250);s.goals=s.goals.slice(-120);
 if(s.goal&&(!vec(s.goal.vector)||!finite(s.goal.best)||!finite(s.goal.initial)||!finite(s.goal.start)))s.goal=null;
 const m={};for(const [k,v] of Object.entries(s.model))if(/^(new|copy|erase|(?:world|edit):[a-z]+:[-]?1)$/.test(k)&&v&&Number.isSafeInteger(v.n)&&v.n>0&&Array.isArray(v.delta)&&v.delta.length===DIM&&v.delta.every(x=>finite(x)&&Math.abs(x)<=1)&&finite(v.success)&&finite(v.error))m[k]=v;
 s.model=m;
 s.scienceEnabled=s.scienceEnabled===true;s.visualPlane=s.visualPlane===true;s.visualRef=validVisual(s.visualRef)?s.visualRef:null;
 const validSkill=x=>x&&Array.isArray(x.steps)&&x.steps.length>=2&&x.steps.length<=MAX_SKILL_STEPS&&x.steps.every(validTemplate)&&x.id===signature(x.steps)&&Array.isArray(x.origin)&&x.origin.length===2&&x.origin.every(Number.isSafeInteger)&&Number.isSafeInteger(x.tests)&&x.tests>=0&&Number.isSafeInteger(x.wins)&&x.wins>=0&&x.wins<=x.tests&&finite(x.mean)&&finite(x.gain);
 const normalizeSkill=x=>({...x,depth:Number.isInteger(x.depth)&&x.depth>=1&&x.depth<=MAX_SKILL_STEPS?x.depth:1,parents:Array.isArray(x.parents)?x.parents.slice(0,2).filter(p=>p&&typeof p.id==='string'&&p.id.length<4096&&Number.isInteger(p.depth)&&p.depth>=1&&p.depth<MAX_SKILL_STEPS):[]});
 const seen=new Set();
 function readSkills(rows,limit){return Array.isArray(rows)?rows.slice(-limit).filter(x=>{if(!validSkill(x)||seen.has(x.id))return false;seen.add(x.id);return true;}).map(normalizeSkill):[];}
 s.skills=readSkills(s.skills,SKILL_LIMIT);
 s.skillMemory=readSkills(s.skillMemory,MEMORY_LIMIT);
 s.episodes=Array.isArray(s.episodes)?s.episodes.slice(-1).map(x=>x?.template?{steps:[x.template],before:x.before,goal:x.goal,cycle:x.cycle,parent:null,depth:0}:x).filter(x=>x&&Array.isArray(x.steps)&&x.steps.length>=1&&x.steps.length<=MAX_SKILL_STEPS&&x.steps.every(validTemplate)&&vec(x.before)&&Number.isSafeInteger(x.goal)&&Number.isSafeInteger(x.cycle)): [];
 const defaults=state().skillStats;for(const k of Object.keys(defaults)){const n=s.skillStats?.[k];defaults[k]=Number.isSafeInteger(n)&&n>=0?n:0;}s.skillStats=defaults;
 return s;
}
const api={state,observe,tick,apply,physics,check,fits,feedback,erase,setStimulus,restore,stimulusScore,visualScore,visualFromPixels,validVisual,scienceRef,SCIENCE_COUNT:SCIENCE_PATTERNS.length,skillTrial,SKILL_LIMIT,MEMORY_LIMIT,MAX_SKILL_STEPS,MAX,DIM,distance};if(typeof module!=='undefined')module.exports=api;else root.Autotelic=api;
})(globalThis);
