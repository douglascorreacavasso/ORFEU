/* CAIN 2.0 alpha — independent worlds, teacher and comparative archive.
   Original implementation inspired by IMGEP, POET and MAP-Elites. */
(function(root){
'use strict';
const A=typeof module!=='undefined'?require('./core'):root.Autotelic;
const N=32,LIMIT=16,COUNTS=[1,4,8,16],clone=x=>JSON.parse(JSON.stringify(x));
const kinds=['sphere','cube','ring','pyramid'],MISSIONS=['triangle','square','circle','star','silhouette','sphere3d','cube3d'];
const volume=m=>m.kind.endsWith('3d');
// Compatible native knowledge pack. No executable code or third-party creative weights.
const PACK_SCHEMA='cain-knowledge-1',ENGINE='core-6a78c8f';
const INITIAL_PACK={"schema":"cain-knowledge-1","engine":"core-6a78c8f","id":"CAIN-native-20261215","source":"Experimento transferência híbrida (1400 ciclos de professores nativos)","model":{"world:gravity:1":{"n":17,"delta":[0,0,0,0.0006643823267125191,0,-0.003088492855634669,0,0,0.0419311241912724],"success":1,"error":0.005046264518660959},"world:x:1":{"n":13,"delta":[0,-0.0017872780093047837,0,-0.006660330425840847,0,-0.0017047318931898234,0,0.024228404230476987,0],"success":1,"error":0.003645421912342847},"new":{"n":74,"delta":[0.009902343749999995,0.005839073201747568,0.017138178411018917,0.006216427225271298,0.006906933139602627,0.006750025143084977,0.0036545585893524996,0,0],"success":0.9506249999999999,"error":0.02878214578537952},"erase":{"n":55,"delta":[-0.01041666666666666,-0.006997597821275853,-0.0017687060925278227,-0.004249828606851309,-0.0015829215835950483,-0.0006117123474926495,-0.0001167098744020747,0,0],"success":1,"error":0.0068096407321884996},"copy":{"n":30,"delta":[0.009722222222222217,0.007838575997609842,-0.003641724914625068,0.008421862263484499,-0.00020966816213790218,0.0026692820335109156,-0.0005507813378813995,0,0],"success":0.9333333333333332,"error":0.02231032926474235},"edit:x:-1":{"n":13,"delta":[0,0,0,0.0007513574667574441,0,-0.00227226462547435,0,0,0],"success":1,"error":0.0007384882233884844},"edit:hue:1":{"n":16,"delta":[0,0,0,0.0003989496244162297,0.017897614219406693,-0.0027158243964521263,0,0,0],"success":1,"error":0.011691014103943131},"world:x:-1":{"n":12,"delta":[0,0.005856662105476914,0,0.005712653019290045,0,-0.0014805958063081879,0,-0.017474544365541068,0],"success":0.9166666666666666,"error":0.004158563610447678},"world:z:1":{"n":13,"delta":[0,-0.007847544952897866,0,-0.012913211012702777,0,-0.002316426196112053,0,0.019324237382291675,0],"success":1,"error":0.005266776887196781},"edit:r:1":{"n":17,"delta":[0,0.00432566789517345,0,0.00004338204148625264,0,-0.0017908549461689359,0.013735990983747285,0,0],"success":1,"error":0.004289339999786384},"edit:z:-1":{"n":16,"delta":[0,0,0,-0.00010380208928571778,0,-0.0004984935078674278,0,0,0],"success":0.8749999999999999,"error":0.000214411101348366},"edit:x:1":{"n":15,"delta":[0,0,0,0.0013003212041534842,0,-0.0018474335489751044,0,0,0],"success":1,"error":0.0010254342740745146},"edit:kind:1":{"n":15,"delta":[0,0,0.11671196632926686,0.000154201159793906,0,-0.002564095549687889,0,0,0],"success":1,"error":0.05316782929942968},"edit:y:-1":{"n":18,"delta":[0,0,0,-0.0014026586687759194,0,-0.011572187223848486,0,0,0],"success":0.8888888888888888,"error":0.004770760788231704},"edit:y:1":{"n":15,"delta":[0,0,0,0.000667057349207926,0,0.0008527287703375223,0,0,0],"success":1,"error":0.0012934339248352085},"world:gravity:-1":{"n":11,"delta":[0,0,0,0.0009765976810841973,0,-0.0011738094499950062,0,0,-0.033424396045633],"success":0.9090909090909091,"error":0.0053653149409432},"world:y:-1":{"n":10,"delta":[0,0.0014481221940464853,0,0.0057711661920539946,0,-0.00423055617217168,0,-0.012224366396064102,0],"success":0.7999999999999999,"error":0.0038680939235414967},"edit:z:1":{"n":13,"delta":[0,0,0,-0.00020970102484399678,0,-0.001993395312005336,0,0,0],"success":1,"error":0.0006195788830665431},"edit:kind:-1":{"n":12,"delta":[0,0,-0.00380047620737271,0.0009959632004624872,0,-0.0014070761052709566,0,0,0],"success":1,"error":0.005652214647910005},"edit:hue:-1":{"n":20,"delta":[0,0,0,0.0004213874781080956,-0.019580219893797244,-0.0027265917724501156,0,0,0],"success":1,"error":0.015171037928442823},"edit:r:-1":{"n":15,"delta":[0,-0.0015277320004089994,0,-0.000019294086638640098,0,-0.0022557107318899074,-0.007147621192456629,0,0],"success":1,"error":0.0013462091111698742},"world:y:1":{"n":14,"delta":[0,-0.007868758560830481,0,-0.015086949101680921,0,0.012692355523258744,0,0.02370365064523955,0],"success":1,"error":0.004575107257844236},"world:z:-1":{"n":11,"delta":[0,0.007876687058258733,0,0.01137069124348354,0,-0.0020614789784538685,0,-0.017282647451793337,0],"success":0.9090909090909091,"error":0.005171092954508005}},"skills":[{"id":"[{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.31},{\"op\":\"edit\",\"rank\":0,\"field\":\"kind\",\"delta\":0.41}]","steps":[{"op":"edit","rank":0,"field":"hue","delta":-0.31260046231327576},{"op":"edit","rank":0,"field":"kind","delta":0.4069508494227193}],"origin":[67,68],"gain":0.06341999424748779,"tests":7,"wins":3,"mean":-0.002068492158875717,"depth":1,"parents":[],"source":"free"},{"id":"[{\"op\":\"new\",\"object\":{\"kind\":\"pyramid\",\"r\":0.52,\"hue\":198,\"x\":-0.34,\"y\":0.54,\"z\":-0.63}},{\"op\":\"edit\",\"rank\":1,\"field\":\"z\",\"delta\":0.63}]","steps":[{"op":"new","object":{"kind":"pyramid","r":0.5221565512870439,"hue":198,"x":-0.3362007394732933,"y":0.54446145105194,"z":-0.6280792451341507}},{"op":"edit","rank":1,"field":"z","delta":0.6272437003906817}],"origin":[60,61],"gain":0.07195380296503928,"tests":8,"wins":2,"mean":-0.0007733125221338899,"depth":1,"parents":[],"source":"free"},{"id":"[{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.77},{\"op\":\"world\",\"field\":\"x\",\"delta\":-0.58}]","steps":[{"op":"edit","rank":0,"field":"hue","delta":-0.7734557988820598},{"op":"world","field":"x","delta":-0.5842163061606698}],"origin":[170,171],"gain":0.03860029864900469,"tests":4,"wins":1,"mean":0.004092458259981897,"depth":1,"parents":[],"source":"free"},{"id":"[{\"op\":\"world\",\"field\":\"gravity\",\"delta\":0.52},{\"op\":\"edit\",\"rank\":1,\"field\":\"kind\",\"delta\":0.45}]","steps":[{"op":"world","field":"gravity","delta":0.5237247452721931},{"op":"edit","rank":1,"field":"kind","delta":0.449702502170112}],"origin":[276,277],"gain":0.013571165732662885,"tests":8,"wins":1,"mean":0.0028859643104395152,"depth":1,"parents":[],"source":"free"},{"id":"[{\"op\":\"new\",\"object\":{\"kind\":\"pyramid\",\"r\":0.62,\"hue\":203,\"x\":-0.12,\"y\":0.74,\"z\":0.22}},{\"op\":\"world\",\"field\":\"x\",\"delta\":0.74},{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.31},{\"op\":\"edit\",\"rank\":0,\"field\":\"kind\",\"delta\":0.41}]","steps":[{"op":"new","object":{"kind":"pyramid","r":0.6157757864962332,"hue":203,"x":-0.11726139895597094,"y":0.7359076707655491,"z":0.21594604875671125}},{"op":"world","field":"x","delta":0.7365697475150228},{"op":"edit","rank":0,"field":"hue","delta":-0.31260046231327576},{"op":"edit","rank":0,"field":"kind","delta":0.4069508494227193}],"origin":[226,227],"gain":0.017667287411046617,"tests":3,"wins":1,"mean":0.0028700281249584942,"depth":3,"parents":[{"id":"[{\"op\":\"world\",\"field\":\"x\",\"delta\":0.74},{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.31},{\"op\":\"edit\",\"rank\":0,\"field\":\"kind\",\"delta\":0.41}]","depth":2}],"source":"free"},{"id":"[{\"op\":\"world\",\"field\":\"x\",\"delta\":0.74},{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.31},{\"op\":\"edit\",\"rank\":0,\"field\":\"kind\",\"delta\":0.41}]","steps":[{"op":"world","field":"x","delta":0.7365697475150228},{"op":"edit","rank":0,"field":"hue","delta":-0.31260046231327576},{"op":"edit","rank":0,"field":"kind","delta":0.4069508494227193}],"origin":[200,201],"gain":0.016050337218807664,"tests":5,"wins":1,"mean":0.0005226799600177301,"depth":2,"parents":[{"id":"[{\"op\":\"edit\",\"rank\":0,\"field\":\"hue\",\"delta\":-0.31},{\"op\":\"edit\",\"rank\":0,\"field\":\"kind\",\"delta\":0.41}]","depth":1}],"source":"free"}],"neural":{"weights":[[-0.24735974683460177,-0.08468295313726462,-0.11272044530299384,0.07564485667963759,-0.6603240026648063,-0.9795414656298351,0.22874908101904348,-0.010059214255063707,0.03067883951678331,0.09699547113274068,0.227263658167181,0.19702888941143357],[0.24593862971614322,0.3376762213362043,0.0666397250512534,-0.0877244582640491,0.8191316155764018,0.9527100815531648,-0.2598688644048048,0.13692159780211727,-0.0876947982884724,-0.17469568679744377,-0.3521960957440136,-0.44298915669105055],[-0.10321193457601978,-0.08475940324987113,0.13356107106435547,0.12939854829493475,0.09421186189688359,0.2103404441560803,0.10320803434883137,0.13251058030824397,0.02645055177693873,-0.006593695573423855,0.0242422563100313,-0.0458305765069133],[-0.1354173666507955,-0.10046084731299312,-0.08975243759110162,-0.06565206644734019,-0.8244531825331324,-0.8585061249810731,0.13248997243201852,-0.026917028119423935,0.21561947805764972,0.17295933820976042,0.32900040417285337,0.4070345576976563],[-0.028811683250630736,0.10628065304335074,0.095664951705021,-0.05347156311635617,0.19773155494328098,0.2736071369794758,-0.11319814376731822,-0.0455414597384842,0.07228759133926371,-0.05360865499687361,-0.028978826379135417,-0.0427119474862094],[-0.31712053669970514,-0.2086425850571566,-0.5825252759114211,-0.07726373858259208,-0.46978349670483915,-2.1445243074067992,0.6726019953053312,-0.06381203928138106,0.11453685358225758,0.3900771215324081,0.06996433431503328,0.317339141527263],[0.13015621967530852,-0.11318534075730655,0.06348462185339324,-0.1739066152180307,-0.41186169304212883,-0.3843595383832467,0.06166335934152109,-0.08094180147393192,0.06294024372209003,0.006651577212888263,0.12716453014731896,0.21293720212396447],[0.3347241472050004,0.4899715839390877,0.3985237696406166,-0.03489253290232257,0.515900528106729,2.3239028280188916,-0.8113865608072748,-0.0635349406638896,-0.20315104052243457,-0.3556167247529766,-0.2024414051412064,-0.20026817272655115],[0.011290456254498739,-0.11053701354333854,-0.11815528047422444,-0.02860191713422666,-0.2235497297901097,-0.3840600768171644,0.1273994780905628,-0.18679562115770001,0.07781175255737702,0.08564025881008965,0.14447706587909714,0.25350286643362147],[0.10982078944100036,0.05949813105262633,0.022986466927242467,-0.1336762745879367,0.7630098531387738,0.7070649555232651,-0.156786902289025,0.03198973480338813,0.07208435014698393,-0.13259281317909008,-0.24102550244304505,-0.2523078662499201],[-0.1396843889058141,-0.08993801776394267,0.11603411837826219,-0.0337329261501185,0.44608740868784785,0.23302181019890753,0.0646902646200513,-0.06550530106452979,0.14192780605791785,-0.007867683910398653,-0.0070033020163067046,-0.11342065821392908],[0.1957971361319337,-0.03575159457623502,0.01358188337337304,-0.03843837177289208,-0.49052932165337576,-0.359530274843494,-0.07418192557753085,-0.23900277153864366,0.03122125846488645,0.1663106183057379,0.12972660128808633,0.16423903420676525]],"bias":[0.6880151550438525,-0.8961233452650961,-0.1758629380086695,0.9586148916355738,-0.2526457034428496,0.7852886088173473,0.39723968794637604,-0.8752411846408819,0.31234021518288996,-0.7164916964052045,-0.28589102274792044,0.42516564339063684],"out":[-0.3641919729133514,0.5027221729203181,0.13781630694442282,-0.47543686027429927,0.0992219088727777,-1.1447145208478058,-0.22726245256901026,1.2826859310398775,-0.2017955848501203,0.3431365201175832,0.17612775968058217,-0.2860792181391296],"b":-1.737029553554645}};
function bounded(a,v,n){a.push(v);if(a.length>n)a.shift();}
function freshLearning(){return {contextCandidate:null,contextActive:null,strategy:'original',pack:null,neural:null,neuralEnabled:false,novelty:[],experience:[],importedIds:[],importedUses:0,quarantine:[],transferTrials:0,transferAccepted:0,observers:[],observerCursor:0,observationLog:[]};}
const clamp01=x=>Math.max(0,Math.min(1,x));
function numeric(x,min,max){return Number.isFinite(x)&&x>=min&&x<=max;}
function textOK(x,n=160){return typeof x==='string'&&x.length>0&&x.length<=n;}
function validateNet(n){
 if(!n||!Array.isArray(n.weights)||n.weights.length!==12||!n.weights.every(a=>Array.isArray(a)&&a.length===12&&a.every(x=>numeric(x,-100,100)))||!Array.isArray(n.bias)||n.bias.length!==12||!n.bias.every(x=>numeric(x,-100,100))||!Array.isArray(n.out)||n.out.length!==12||!n.out.every(x=>numeric(x,-100,100))||!numeric(n.b,-100,100))throw Error('Rede incompatível (12×12×1)');
 return {weights:clone(n.weights),bias:n.bias.slice(),out:n.out.slice(),b:n.b};
}
function cleanSkill(x){
 if(!x||!Array.isArray(x.steps)||x.steps.length<2||x.steps.length>A.MAX_SKILL_STEPS||!Number.isSafeInteger(x.tests)||x.tests<1||x.tests>10000000||!Number.isSafeInteger(x.wins)||x.wins<1||x.wins>x.tests||!numeric(x.mean,-10,10)||!numeric(x.gain,-10,10)||!Array.isArray(x.origin)||x.origin.length!==2||!x.origin.every(v=>Number.isSafeInteger(v)&&v>=0))throw Error('Operação sem evidência válida');
 const steps=x.steps.map(t=>{
  if(!t||!['world','new','copy','edit'].includes(t.op))throw Error('Operação desconhecida');
  if(t.op==='new'){if(!t.object)throw Error('Corpo ausente');return {op:'new',object:Object.fromEntries(['kind','r','hue','x','y','z'].map(k=>[k,t.object[k]]))};}
  if(t.op==='world')return {op:t.op,field:t.field,delta:t.delta};
  if(t.op==='copy')return {op:t.op,rank:t.rank,axis:t.axis,delta:t.delta};
  return {op:t.op,rank:t.rank,field:t.field,delta:t.delta};
 });
 const v={id:x.id,steps,origin:x.origin.slice(),gain:x.gain,tests:x.tests,wins:x.wins,mean:x.mean,depth:x.depth,parents:Array.isArray(x.parents)?x.parents.map(p=>({id:p.id,depth:p.depth})):[]};
 const test=A.state(1);test.skills=[v];const result=A.restore(test).skills;
 if(result.length!==1)throw Error('Sequência incompatível');
 return {...result[0],source:textOK(x.source)?x.source:'não declarado'};
}
function validatePack(p){
 if(!p||p.schema!==PACK_SCHEMA||p.engine!==ENGINE||!textOK(p.id,80)||!textOK(p.source,240)||!p.model||typeof p.model!=='object'||Array.isArray(p.model)||Object.keys(p.model).length>23||!Array.isArray(p.skills)||p.skills.length>A.SKILL_LIMIT)throw Error('Pacote ou versão de motor incompatível');
 const model={};for(const [k,v] of Object.entries(p.model)){
  if(!/^(new|copy|erase|world:(x|y|z|gravity):-?1|edit:(x|y|z|r|hue|kind):-?1)$/.test(k)||!v||!Number.isSafeInteger(v.n)||v.n<1||v.n>10000000||!Array.isArray(v.delta)||v.delta.length!==A.DIM||!v.delta.every(x=>numeric(x,-1,1))||!numeric(v.success,0,1)||!numeric(v.error,0,1))throw Error('Previsor inválido');
  model[k]={n:v.n,delta:v.delta.slice(),success:v.success,error:v.error};
 }
 const skills=p.skills.map(cleanSkill);if(new Set(skills.map(v=>v.id)).size!==skills.length)throw Error('Operações duplicadas');
 return {schema:PACK_SCHEMA,engine:ENGINE,id:p.id,source:p.source,model,skills,neural:p.neural?validateNet(p.neural):null};
}
function initialPack(){return validatePack(INITIAL_PACK);}
function importKnowledge(w,p=INITIAL_PACK){
 if(w.agent.cycle||w.agent.objects.length||Object.keys(w.agent.model).length||w.agent.skills.length||w.agent.skillMemory.length||w.learning.pack)throw Error('Use um mundo ainda não iniciado; a memória existente não será substituída.');
 const v=validatePack(p),s=A.restore(clone(w.agent)),l=freshLearning();
 s.model=v.model;s.skills=v.skills.map(x=>({...x,sourceOrigin:x.origin.slice(),origin:[0,0]}));
 l.pack={id:v.id,source:v.source,engine:v.engine,classes:Object.keys(v.model).length,skills:v.skills.length,sourceSamples:Object.values(v.model).reduce((a,x)=>a+x.n,0)};
 l.importedIds=s.skills.map(x=>x.id);l.neural=v.neural;l.strategy='balanced';
 w.agent=s;w.learning=l;return clone(l.pack);
}
function exportKnowledge(w){
 const s=w.agent;const skills=[...s.skills,...s.skillMemory].filter(x=>x.wins>0).sort((a,b)=>b.wins-a.wins||b.mean-a.mean).slice(0,A.SKILL_LIMIT).map(x=>({...x,source:x.source||w.name}));
 return validatePack({schema:PACK_SCHEMA,engine:ENGINE,id:'CAIN-'+w.seed+'-'+s.cycle,source:'Estado exportado de '+w.name+'; pode incluir evidência importada',model:s.model,skills,neural:w.learning.neural});
}
function descriptor(s){
 const o=s.objects,n=o.length;if(!n)return Array(10).fill(0);
 const center=['x','y','z'].map(k=>o.reduce((a,p)=>a+p[k],0)/n);let near=0,links=0,axis=[0,0,0],col=0,rad=0,spread=0;
 for(let i=0;i<n;i++){const p=o[i];rad+=p.r;spread+=Math.hypot(p.x-center[0],p.y-center[1],p.z-center[2]);let min=Infinity;
  for(let j=0;j<n;j++)if(i!==j){const q=o[j],d=Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z);min=Math.min(min,d-p.r-q.r);
   if(j>i&&d<p.r+q.r+.8){links++;const dif=[Math.abs(p.x-q.x),Math.abs(p.y-q.y),Math.abs(p.z-q.z)];axis[dif.indexOf(Math.max(...dif))]++;col+=(1+Math.cos((p.hue-q.hue)*Math.PI/180))/2;}
  }near+=Number.isFinite(min)?Math.min(4,Math.max(0,min)):4;
 }
 return [n/96,clamp01(spread/n/8),near/n/4,clamp01(links/n/3),...axis.map(v=>v/Math.max(1,links)),col/Math.max(1,links),rad/n/1.2,new Set(o.map(p=>p.kind)).size/4];
}
function noveltyScore(s,archive){
 const v=descriptor(s),ds=archive.map(x=>Math.sqrt(x.reduce((sum,y,i)=>sum+(y-v[i])**2,0)/10)).sort((a,b)=>a-b),k=Math.min(5,ds.length),n=s.objects.length;
 return (k?ds.slice(0,k).reduce((a,b)=>a+b,0)/k:0)+.04*Math.min(1,n/8)-.26*Math.max(0,(6-n)/6)-.26*Math.max(0,(n-84)/12);
}
function setStrategy(w,strategy){if(!['original','balanced'].includes(strategy))throw Error('Estratégia inválida');if(w.learning.strategy!==strategy){w.learning.strategy=strategy;w.agent.episodes=[];if(!w.learning.novelty.length)w.learning.novelty=[descriptor(w.agent)];}}
function setNeural(w,enabled){if(enabled&&!w.learning.neural)throw Error('Importe uma base com rede compatível');w.learning.neuralEnabled=!!enabled;w.agent.episodes=[];}
function neuralProposal(w,policy){
 const n=w.learning.neural,m=w.mission;if(!w.learning.neuralEnabled||!n||volume(m))return policy;
 function feature(s,o){const x=o.x/m.scale,y=o.y/m.scale;let around=0;for(let j=0;j<8;j++){const a=j*Math.PI/4;if(targetAt(m.kind,x+Math.cos(a)*o.r/m.scale,y+Math.sin(a)*o.r/m.scale,0,m.mask))around++;}
  const nearest=s.objects.length?Math.min(...s.objects.map(p=>Math.hypot(p.x-o.x,p.y-o.y,p.z-o.z)-p.r-o.r)):2;
  return [+targetAt(m.kind,x,y,0,m.mask),around/8,clamp01(Math.hypot(x,y)/1.5),o.r/1.2,clamp01(Math.abs(o.z)/(o.r+.35)),clamp01((nearest+1)/3),clamp01(s.objects.filter(p=>Math.hypot(p.x-o.x,p.y-o.y,p.z-o.z)<2*o.r).length/5),s.objects.length/96,...kinds.map(k=>+(o.kind===k))];}
 function predict(x){return n.b+n.out.reduce((a,v,i)=>a+v*Math.tanh(n.bias[i]+n.weights[i].reduce((t,k,j)=>t+k*x[j],0)),0);}
 return {score:policy.score,propose(s,r,fallback){if(r()<.5)return policy.propose(s,r,fallback);const opts=Array.from({length:4},()=>policy.propose(s,r,fallback));const bodies=opts.filter(a=>a.op==='new');if(!bodies.length)return opts[0];return bodies.sort((a,b)=>predict(feature(s,b.object))-predict(feature(s,a.object)))[0];}};
}
function examineTransfer(w,teacher){
 if(w===teacher)throw Error('Selecione outro mundo');
 const l=w.learning,s=w.agent;if(w.mission?.status==='pending'||w.reference||w.mode!=='learn')throw Error('Troca experimental somente em exploração livre sem referência');
 const known=new Set([...s.skills,...s.skillMemory,...l.quarantine.map(x=>x.skill)].map(x=>x.id));
 const pool=[...teacher.agent.skills,...teacher.agent.skillMemory].filter(x=>x.wins>0&&!known.has(x.id)).sort((a,b)=>b.wins-a.wins||b.mean-a.mean).slice(0,4);
 const scenes=[{objects:s.objects,world:s.world},...Object.values(w.archive).filter(x=>x.context==='free'&&x.objects.length>=3).sort((a,b)=>b.cycle-a.cycle).slice(0,2).map(x=>({objects:x.objects,world:x.room}))];
 const unique=scenes.filter((x,i)=>scenes.findIndex(y=>JSON.stringify(x)===JSON.stringify(y))===i);
 if(unique.length<3)return {tested:0,qualified:0,reason:'São necessários três estados distintos de exploração livre.'};
 const archive=l.novelty.length?l.novelty:[descriptor(s)],policy={score:q=>noveltyScore(q,archive),propose:(q,r,f)=>f()};
 let qualified=0;for(const raw of pool){const skill=cleanSkill({...raw,source:teacher.name}),results=[];
  for(let i=0;i<3;i++){const scene=unique[i],q=A.state((w.seed+i*931+17)>>>0);q.objects=clone(scene.objects);q.world=clone(scene.world);q.serial=Math.max(0,...q.objects.map(o=>o.id));q.model=clone(s.model);
   const test=A.skillTrial(q,skill.steps),control=A.restore(clone(q));for(let j=0;j<skill.steps.length;j++)A.tick(control,'learn',policy);
   const own=test.ok?policy.score(test)-policy.score(q):null,gain=test.ok?policy.score(test)-policy.score(control):null;
   results.push({ok:!!test.ok,own,gain});l.transferTrials++;
  }
  const pass=results.every(x=>x.ok&&x.own>=-.005&&x.gain>=-.005)&&results.filter(x=>x.own>.005&&x.gain>.015).length>=2;
  if(pass)qualified++;
  bounded(l.quarantine,{skill,source:teacher.name,cycle:s.cycle,results,status:pass?'qualified':'rejected'},24);
 }
 return {tested:pool.length,qualified};
}
function setObservers(lab,index,indices){
 if(!Number.isInteger(index)||index<0||index>=lab.worlds.length||!Array.isArray(indices)||indices.length>4||new Set(indices).size!==indices.length||indices.some(i=>!Number.isInteger(i)||i<0||i>=lab.worlds.length||i===index))throw Error('Selecione até quatro outros mundos');
 const l=lab.worlds[index].learning;l.observers=indices.slice();l.observerCursor=0;
}
function observeTeachers(lab,index){
 const w=lab.worlds[index],l=w.learning;
 if(!l.observers.length||w.agent.cycle===0||w.agent.cycle%100!==0||w.mode!=='learn'||w.mission?.status==='pending'||w.reference||l.observationLog.some(x=>x.cycle===w.agent.cycle))return null;
 const source=l.observers[l.observerCursor%l.observers.length];l.observerCursor=(l.observerCursor+1)%l.observers.length;
 const teacher=lab.worlds[source];const result=examineTransfer(w,teacher);
 const rec={cycle:w.agent.cycle,teacher:teacher.name,teacherCycle:teacher.agent.cycle,tested:result.tested,qualified:result.qualified,reason:result.reason||null};bounded(l.observationLog,rec,48);return rec;
}
function admitTransfers(w){
 const l=w.learning,s=w.agent;let n=0;
 for(const q of l.quarantine){if(q.status!=='qualified')continue;if(s.skillMemory.length>=A.MEMORY_LIMIT)break;
  if([...s.skills,...s.skillMemory].some(x=>x.id===q.skill.id)){q.status='duplicate';continue;}
  const x=cleanSkill(q.skill);s.skillMemory.push({...x,sourceOrigin:x.origin.slice(),origin:[s.cycle,s.cycle],sourceEvidence:{tests:x.tests,wins:x.wins},tests:0,wins:0,mean:0});q.status='admitted';l.transferAccepted++;bounded(l.importedIds,x.id,512);n++;
 }return n;
}
// Contextual effect prediction from the local journal. Fixed ridge regression,
// chronological holdout, no mutation of the existing learned EMA or weights.
function actionClass(a){if(!a)return null;if(['new','copy','erase'].includes(a.op))return a.op;if(a.op==='world'&&['x','y','z','gravity'].includes(a.field)||a.op==='edit'&&['x','y','z','r','hue','kind'].includes(a.field)){if(Number.isFinite(a.delta)&&a.delta!==0)return a.op+':'+a.field+':'+Math.sign(a.delta);}return null;}
const contextVector=v=>Array.isArray(v)&&v.length===9&&v.every(x=>numeric(x,0,1));
function eligibleExperience(e){return e&&e.mode==='learn'&&e.context==='free'&&Number.isSafeInteger(e.cycle)&&e.cycle>0&&actionClass(e.action)&&contextVector(e.before)&&contextVector(e.after);}
function ridge(rows){
 const n=rows.length,mean=Array(9).fill(0),avg=Array(9).fill(0);
 for(const e of rows)for(let j=0;j<9;j++){mean[j]+=e.before[j]/n;avg[j]+=(e.after[j]-e.before[j])/n;}
 const mat=Array.from({length:9},(_,i)=>Array.from({length:18},(_,j)=>j===i?.5:0));
 for(const e of rows){const x=e.before.map((v,i)=>v-mean[i]),y=e.after.map((v,i)=>v-e.before[i]-avg[i]);for(let i=0;i<9;i++)for(let j=0;j<9;j++){mat[i][j]+=x[i]*x[j];mat[i][j+9]+=x[i]*y[j];}}
 for(let k=0;k<9;k++){let pivot=k;for(let i=k+1;i<9;i++)if(Math.abs(mat[i][k])>Math.abs(mat[pivot][k]))pivot=i;[mat[k],mat[pivot]]=[mat[pivot],mat[k]];const scale=mat[k][k];for(let j=k;j<18;j++)mat[k][j]/=scale;for(let i=0;i<9;i++)if(i!==k){const v=mat[i][k];for(let j=k;j<18;j++)mat[i][j]-=v*mat[k][j];}}
 return {n,mean,avg,weights:mat.map(a=>a.slice(9))};
}
function contextualOutput(m,v){return v.map((x,j)=>clamp01(x+m.avg[j]+m.weights.reduce((sum,row,i)=>sum+(v[i]-m.mean[i])*row[j],0)));}
function trainContext(rows){
 if(!Array.isArray(rows)||rows.length>5000)throw Error('Use até 5000 registros');
 const data=rows.filter(eligibleExperience).sort((a,b)=>a.cycle-b.cycle);
 if(data.length<240)throw Error('São necessárias 240 experiências primitivas livres válidas');
 if(new Set(data.map(e=>e.cycle)).size!==data.length)throw Error('Ciclos duplicados ou sessões misturadas');
 const split=Math.floor(data.length*.60),validationEnd=Math.floor(data.length*.80),groups={};for(const e of data.slice(0,split))(groups[actionClass(e.action)]||=[]).push(e);
 const models={};for(const [key,items] of Object.entries(groups))if(items.length>=16)models[key]=ridge(items);
 function evaluate(rows){const sums={};for(const e of rows){const k=actionClass(e.action),m=models[k];if(!m)continue;const v=contextualOutput(m,e.before),base=e.before.map((x,j)=>clamp01(x+m.avg[j]));const s=sums[k]||(sums[k]={n:0,baseline:0,error:0});s.n++;for(let j=0;j<9;j++){s.baseline+=(base[j]-e.after[j])**2/9;s.error+=(v[j]-e.after[j])**2/9;}}return sums;}
 const validation=evaluate(data.slice(split,validationEnd)),selected={};
 for(const [k,s] of Object.entries(validation))if(s.n>=8&&s.baseline>1e-12&&s.error<=s.baseline*.98)selected[k]=models[k];
 const test=evaluate(data.slice(validationEnd));let n=0,base=0,error=0,qualified=0;
 for(const [k,s] of Object.entries(test)){n+=s.n;base+=s.baseline;error+=selected[k]?s.error:s.baseline;if(selected[k])qualified+=s.n;}
 const passed=qualified>=20&&base>1e-12&&error<=base*.98;
 const report={schema:'cain-context-1',trained:data.length,trainEnd:data[split-1].cycle,validationEnd:data[validationEnd-1].cycle,testEnd:data[data.length-1].cycle,holdout:data.length-validationEnd,compared:n,qualified,baselineMSE:n?base/n:0,selectedMSE:n?error/n:0,classes:passed?Object.keys(selected).length:0,passed};
 if(!passed)for(const key of Object.keys(selected))delete selected[key];
 return {models:selected,report};
}
function validateContext(c){
 if(c===null)return null;
 if(!c||!c.models||Array.isArray(c.models)||Object.keys(c.models).length>23||!c.report||c.report.schema!=='cain-context-1'||!['trained','trainEnd','validationEnd','testEnd','holdout','compared','qualified','classes'].every(k=>Number.isSafeInteger(c.report[k])&&c.report[k]>=0)||c.report.trained>5000||c.report.classes!==Object.keys(c.models).length||c.report.qualified>c.report.compared||c.report.compared>c.report.holdout||c.report.holdout>c.report.trained||c.report.trainEnd>=c.report.validationEnd||c.report.validationEnd>=c.report.testEnd||typeof c.report.passed!=='boolean'||c.report.passed!==(c.report.classes>0)||!numeric(c.report.baselineMSE,0,1)||!numeric(c.report.selectedMSE,0,1))throw Error('Previsor contextual inválido');
 for(const [k,m] of Object.entries(c.models))if(!/^(new|copy|erase|world:(x|y|z|gravity):-?1|edit:(x|y|z|r|hue|kind):-?1)$/.test(k)||!m||!Number.isSafeInteger(m.n)||m.n<16||m.n>5000||!contextVector(m.mean)||!Array.isArray(m.avg)||m.avg.length!==9||!m.avg.every(x=>numeric(x,-1,1))||!Array.isArray(m.weights)||m.weights.length!==9||!m.weights.every(v=>Array.isArray(v)&&v.length===9&&v.every(x=>numeric(x,-100,100))))throw Error('Coeficientes inválidos');
 return clone(c);
}
function fitContext(w,rows){const c=validateContext(trainContext(rows));w.learning.contextCandidate=c;return clone(c.report);}
function activateContext(w,on){if(on&&(!w.learning.contextCandidate||!w.learning.contextCandidate.report.classes))throw Error('Nenhuma classe passou pela validação');w.learning.contextActive=on?clone(w.learning.contextCandidate):null;w.agent.episodes=[];}
function predictContext(c,a,v,base){const m=c?.models[actionClass(a)];return m?contextualOutput(m,v):base;}

function validateLearning(raw){
 if(raw===undefined)return freshLearning();
 raw={...freshLearning(),...raw};
 if(!raw||!['original','balanced'].includes(raw.strategy)||typeof raw.neuralEnabled!=='boolean'||!Array.isArray(raw.novelty)||raw.novelty.length>40||!raw.novelty.every(v=>Array.isArray(v)&&v.length===10&&v.every(x=>numeric(x,0,1)))||!Array.isArray(raw.experience)||raw.experience.length>128||!Array.isArray(raw.importedIds)||raw.importedIds.length>512||!raw.importedIds.every(x=>textOK(x,4096))||!Array.isArray(raw.quarantine)||raw.quarantine.length>24||!['importedUses','transferTrials','transferAccepted'].every(k=>Number.isSafeInteger(raw[k])&&raw[k]>=0))throw Error('Memória de aprendizagem inválida');
 if(!Array.isArray(raw.observers)||raw.observers.length>4||new Set(raw.observers).size!==raw.observers.length||raw.observers.some(i=>!Number.isInteger(i)||i<0||i>=16)||!Number.isSafeInteger(raw.observerCursor)||raw.observerCursor<0||raw.observerCursor>3||!Array.isArray(raw.observationLog)||raw.observationLog.length>48||!raw.observationLog.every(x=>x&&Number.isSafeInteger(x.cycle)&&x.cycle>=0&&Number.isSafeInteger(x.teacherCycle)&&x.teacherCycle>=0&&textOK(x.teacher)&&Number.isInteger(x.tested)&&x.tested>=0&&x.tested<=4&&Number.isInteger(x.qualified)&&x.qualified>=0&&x.qualified<=x.tested&&(x.reason===null||textOK(x.reason))))throw Error('Observatório inválido');
 const neural=raw.neural?validateNet(raw.neural):null;if(raw.neuralEnabled&&!neural)throw Error('Rede ausente');
 if(raw.pack&&(!textOK(raw.pack.id,80)||!textOK(raw.pack.source,240)||raw.pack.engine!==ENGINE||!Number.isSafeInteger(raw.pack.classes)||raw.pack.classes<0||raw.pack.classes>23||!Number.isSafeInteger(raw.pack.skills)||raw.pack.skills<0||raw.pack.skills>A.SKILL_LIMIT||!Number.isSafeInteger(raw.pack.sourceSamples)||raw.pack.sourceSamples<0))throw Error('Procedência inválida');
 for(const q of raw.quarantine){cleanSkill(q.skill);if(!textOK(q.source)||!Number.isSafeInteger(q.cycle)||q.cycle<0||!['qualified','rejected','admitted','duplicate'].includes(q.status)||!Array.isArray(q.results)||q.results.length!==3||!q.results.every(x=>x&&typeof x.ok==='boolean'&&(x.ok?numeric(x.own,-3,3)&&numeric(x.gain,-3,3):x.own===null&&x.gain===null)))throw Error('Quarentena inválida');if(q.status==='qualified'&&!(q.results.every(x=>x.ok&&x.own>=-.005&&x.gain>=-.005)&&q.results.filter(x=>x.own>.005&&x.gain>.015).length>=2))throw Error('Aprovação de transferência inválida');}
 for(const e of raw.experience)if(!e||!Number.isSafeInteger(e.cycle)||e.cycle<0||!textOK(e.context,80)||!textOK(e.action,80)||typeof e.ok!=='boolean'||![e.before,e.after].every(v=>Array.isArray(v)&&v.length===A.DIM&&v.every(x=>numeric(x,0,1))))throw Error('Experiência inválida');
 return {...clone(raw),neural,contextCandidate:validateContext(raw.contextCandidate),contextActive:validateContext(raw.contextActive)};
}

// Experimental non-solid geometric matter. Separate RNG and topology from core solids.
const MESH_LIMIT={nodes:48,edges:96,faces:48,templates:12};
const edgeKey=(a,b)=>[a,b].sort((x,y)=>x-y).join(':');
const faceKey=a=>a.slice().sort((x,y)=>x-y).join(':');
const xyz=p=>[p.x,p.y,p.z],gap=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
function area(a,b,c){const u=xyz(b).map((x,i)=>x-xyz(a)[i]),v=xyz(c).map((x,i)=>x-xyz(a)[i]);return Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])/2;}
function geometryOK(m){
 if(!m||!Array.isArray(m.nodes)||!Array.isArray(m.edges)||!Array.isArray(m.faces)||m.nodes.length>48||m.edges.length>96||m.faces.length>48||!Number.isSafeInteger(m.serial)||m.serial<0)return false;
 const nodes=new Map();for(const p of m.nodes){if(!p||!Number.isSafeInteger(p.id)||p.id<1||p.id>m.serial||nodes.has(p.id)||!xyz(p).every(v=>numeric(v,-3.8,3.8)))return false;for(const q of nodes.values())if(gap(p,q)<.08-1e-8)return false;nodes.set(p.id,p);}
 const edges=new Set();for(const e of m.edges){if(!Array.isArray(e)||e.length!==2||e[0]>=e[1]||!e.every(x=>nodes.has(x)))return false;const k=edgeKey(...e);if(edges.has(k))return false;edges.add(k);}
 const faces=new Set(),inc=new Map();for(const t of m.faces){if(!Array.isArray(t)||t.length!==3||new Set(t).size!==3||!t.every(x=>nodes.has(x))||area(...t.map(x=>nodes.get(x)))<.015)return false;const k=faceKey(t);if(faces.has(k))return false;faces.add(k);for(let i=0;i<3;i++){const e=edgeKey(t[i],t[(i+1)%3]);if(!edges.has(e))return false;inc.set(e,(inc.get(e)||0)+1);if(inc.get(e)>2)return false;}}
 return true;
}
function components(m){const adj=new Map(m.nodes.map(p=>[p.id,[]]));for(const [a,b] of m.edges){adj.get(a).push(b);adj.get(b).push(a);}const seen=new Set(),out=[];for(const p of m.nodes){if(seen.has(p.id))continue;const ids=[],stack=[p.id];seen.add(p.id);while(stack.length){const id=stack.pop();ids.push(id);for(const q of adj.get(id))if(!seen.has(q)){seen.add(q);stack.push(q);}}out.push(ids.sort((a,b)=>a-b));}return out;}
function meshDescriptor(m){const n=m.nodes.length,c=components(m);return [n/48,m.edges.length/96,m.faces.length/48,c.length/48,n?Math.max(...c.map(x=>x.length))/48:0,...['x','y','z'].map(k=>n?(Math.max(...m.nodes.map(p=>p[k]))-Math.min(...m.nodes.map(p=>p[k])))/7.6:0)];}
function meshSignature(m){return meshDescriptor(m).map(v=>Math.min(7,Math.floor(v*8))).join(':');}
function meshCreate(seed){return {enabled:true,seed:seed>>>0||1,nodes:[],edges:[],faces:[],serial:0,templates:[],archive:[],model:{},stats:{attempts:0,accepted:0,rejected:0,reused:0,saved:0},trace:[]};}
function meshEnable(w,on){if(!w.mesh&&on)w.mesh=meshCreate((w.seed^0x7f4a7c15)>>>0);if(w.mesh)w.mesh.enabled=!!on;}
function shapeCopy(m){return {nodes:clone(m.nodes),edges:clone(m.edges),faces:clone(m.faces),serial:m.serial};}
function meshApply(m,a){
 if(!a||!geometryOK(m))return false;const q=shapeCopy(m),find=id=>q.nodes.find(p=>p.id===id);
 function link(a,b){const e=[a,b].sort((x,y)=>x-y);if(!q.edges.some(x=>edgeKey(...x)===edgeKey(...e)))q.edges.push(e);}
 if(a.op==='node'){if(!a.point||!xyz(a.point).every(Number.isFinite))return false;q.nodes.push({id:++q.serial,x:a.point.x,y:a.point.y,z:a.point.z});}
 else if(a.op==='link'){if(a.a===a.b||!find(a.a)||!find(a.b)||q.edges.some(e=>edgeKey(...e)===edgeKey(a.a,a.b)))return false;link(a.a,a.b);}
 else if(a.op==='face'){if(!Array.isArray(a.ids)||a.ids.length!==3||new Set(a.ids).size!==3||!a.ids.every(find))return false;for(let i=0;i<3;i++)link(a.ids[i],a.ids[(i+1)%3]);q.faces.push(a.ids.slice());}
 else if(a.op==='move'){const p=find(a.id);if(!p||!['x','y','z'].includes(a.axis)||!numeric(a.delta,-1,1)||a.delta===0)return false;p[a.axis]+=a.delta;}
 else if(a.op==='erase'){if(!find(a.id))return false;q.nodes=q.nodes.filter(p=>p.id!==a.id);q.edges=q.edges.filter(e=>!e.includes(a.id));q.faces=q.faces.filter(e=>!e.includes(a.id));}
 else if(a.op==='unlink'){const k=edgeKey(a.a,a.b);if(!q.edges.some(e=>edgeKey(...e)===k))return false;q.edges=q.edges.filter(e=>edgeKey(...e)!==k);q.faces=q.faces.filter(t=>!(t.includes(a.a)&&t.includes(a.b)));}
 else if(a.op==='reuse'){const t=m.templates?.[a.index];if(!t||!a.point||!xyz(a.point).every(Number.isFinite)||!numeric(a.scale,.3,1.5))return false;const map=new Map();for(const p of t.nodes){const id=++q.serial;map.set(p.id,id);q.nodes.push({id,x:p.x*a.scale+a.point.x,y:p.y*a.scale+a.point.y,z:p.z*a.scale+a.point.z});}for(const e of t.edges)link(...e.map(id=>map.get(id)));for(const t0 of t.faces)q.faces.push(t0.map(id=>map.get(id)));}
 else return false;
 if(!geometryOK(q))return false;Object.assign(m,q);return true;
}
function meshRemember(m,cycle){
 const groups=components(m).filter(a=>a.length>=3&&a.length<=12);for(const ids of groups){
  const points=m.nodes.filter(p=>ids.includes(p.id)),center=['x','y','z'].map(k=>points.reduce((s,p)=>s+p[k],0)/points.length),map=new Map(points.map((p,i)=>[p.id,i+1])),scale=Math.max(.5,...points.map(p=>Math.hypot(p.x-center[0],p.y-center[1],p.z-center[2])));
  // Preserve original size for small components; center and normalize larger ones.
  const divisor=Math.max(1,scale/2);
  const t={nodes:points.map(p=>({id:map.get(p.id),x:(p.x-center[0])/divisor,y:(p.y-center[1])/divisor,z:(p.z-center[2])/divisor})),edges:m.edges.filter(e=>e.every(id=>map.has(id))).map(e=>e.map(id=>map.get(id)).sort((a,b)=>a-b)),faces:m.faces.filter(e=>e.every(id=>map.has(id))).map(e=>e.map(id=>map.get(id))),serial:points.length,cycle};
  if(!geometryOK(t))continue;
  const sig=JSON.stringify([t.nodes.map(p=>xyz(p).map(x=>Math.round(x*5))),t.edges,t.faces]);if(m.templates.some(x=>x.signature===sig))continue;
  t.signature=sig;m.templates.push(t);if(m.templates.length>12)m.templates.shift();m.stats.saved++;break;
 }
}
function meshTick(m,cycle,learn){
 let rng=m.seed;const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;},pick=a=>a[Math.floor(rand()*a.length)],point=()=>({x:rand()*6-3,y:rand()*6-3,z:rand()*6-3});
 const propose=()=>{const n=m.nodes.length,p=pick(m.nodes),q=pick(m.nodes),r=pick(m.nodes),ops=n?['node','node','link','face','face','move','erase','unlink',...(m.templates.length?['reuse']:[])]:['node'];const op=pick(ops);
  if(op==='node'){const v=p&&rand()<.7?{x:p.x+(rand()-.5)*2,y:p.y+(rand()-.5)*2,z:p.z+(rand()-.5)*2}:point();return {op,point:v};}
  if(op==='link')return {op,a:p.id,b:q.id};
  if(op==='face'){const neighbors=m.edges.filter(e=>e.includes(p.id)).map(e=>e.find(x=>x!==p.id));return {op,ids:[p.id,neighbors.length?pick(neighbors):q.id,r.id]};}
  if(op==='move')return {op,id:p.id,axis:pick(['x','y','z']),delta:rand()*1.2-.6};
  if(op==='erase')return {op,id:p.id};
  if(op==='reuse')return {op,index:Math.floor(rand()*m.templates.length),point:point(),scale:.6+rand()*.5};
  const e=pick(m.edges);return {op,a:e?.[0]??0,b:e?.[1]??0};
 };
 function score(q){const v=meshDescriptor(q),ds=m.archive.map(x=>Math.sqrt(x.reduce((s,y,i)=>s+(y-v[i])**2,0)/8)).sort((a,b)=>a-b),k=Math.min(3,ds.length);return (k?ds.slice(0,k).reduce((a,b)=>a+b,0)/k:0)+.02*Math.min(1,q.faces.length/3)-.15*Math.max(0,(4-q.nodes.length)/4)-.2*Math.max(0,(q.nodes.length-42)/6);}
 const old=score(m),choices=Array.from({length:learn?8:1},propose),random=rand()<.15;let chosen=null;
 for(const a of choices){const q={...shapeCopy(m),templates:m.templates};const ok=meshApply(q,a);const gain=ok?score(q)-old:-.25,rank=gain+.03*(m.model[a.op]?.mean||0)+.005/Math.sqrt(1+(m.model[a.op]?.n||0));if(!chosen||(!random&&rank>chosen.rank))chosen={a,ok,gain,rank,q};}
 m.seed=rng;m.stats.attempts++;if(chosen.ok){Object.assign(m,shapeCopy(chosen.q));m.stats.accepted++;if(chosen.a.op==='reuse')m.stats.reused++;}else m.stats.rejected++;
 if(learn){const v=m.model[chosen.a.op]||(m.model[chosen.a.op]={n:0,mean:0});v.n++;v.mean+=(chosen.gain-v.mean)*Math.max(.03,1/v.n);}
 const event={cycle,action:chosen.a,ok:chosen.ok,gain:chosen.gain,signature:meshSignature(m)};bounded(m.trace,event,128);
 if(cycle%10===0)bounded(m.archive,meshDescriptor(m),40);if(learn&&cycle%25===0)meshRemember(m,cycle);return event;
}
function restoreMesh(m){if(m==null)return null;if(!geometryOK(m)||typeof m.enabled!=='boolean'||!Number.isSafeInteger(m.seed)||m.seed<1||m.seed>4294967295||!Array.isArray(m.templates)||m.templates.length>12||!m.templates.every(t=>geometryOK(t)&&t.nodes.length>=3&&t.nodes.length<=12&&textOK(t.signature,10000)&&Number.isSafeInteger(t.cycle)&&t.cycle>=0)||!Array.isArray(m.archive)||m.archive.length>40||!m.archive.every(v=>Array.isArray(v)&&v.length===8&&v.every(x=>numeric(x,0,1)))||!m.stats||!['attempts','accepted','rejected','reused','saved'].every(k=>Number.isSafeInteger(m.stats[k])&&m.stats[k]>=0)||m.stats.attempts!==m.stats.accepted+m.stats.rejected||m.stats.reused>m.stats.accepted||!m.model||Object.keys(m.model).length>7||!Object.entries(m.model).every(([k,v])=>['node','link','face','move','erase','unlink','reuse'].includes(k)&&Number.isSafeInteger(v.n)&&v.n>0&&numeric(v.mean,-2,2))||!Array.isArray(m.trace)||m.trace.length>128)throw Error('Malha inválida');return clone(m);}
function meshOBJ(w){const m=w.mesh;if(!m||!geometryOK(m))throw Error('Sem malha válida');const ids=new Map(m.nodes.map((p,i)=>[p.id,i+1]));return ['# CAIN experimental non-solid surface','o CAIN_mesh',...m.nodes.map(p=>'v '+xyz(p).map(v=>v.toFixed(7)).join(' ')),...m.edges.map(e=>'l '+e.map(id=>ids.get(id)).join(' ')),...m.faces.map(t=>'f '+t.map(id=>ids.get(id)).join(' '))].join('\n')+'\n';}

// Mechanical test bench: bounded position-based dynamics, independent from solids and mesh.
const MECH_DT=1/60,MECH_OPS=['pin','mass','spring','motor','kick'];
function mechanicsCreate(seed){return {enabled:true,seed:(seed^0x91a2c3d4)>>>0||1,rig:null,stats:{captures:0,steps:0,attempts:0,accepted:0,rejected:0,rollouts:0},archive:[],model:{},trace:[]};}
function mechanicsEnable(w,on){if(on&&!w.mechanics)w.mechanics=mechanicsCreate(w.seed);if(w.mechanics)w.mechanics.enabled=!!on;}
function rigOK(r){
 if(!r||!Array.isArray(r.nodes)||r.nodes.length<2||r.nodes.length>12||!Array.isArray(r.edges)||r.edges.length<1||r.edges.length>24||!Number.isSafeInteger(r.time)||r.time<0||!Number.isSafeInteger(r.sourceCycle)||r.sourceCycle<0)return false;
 const ids=new Set();for(const p of r.nodes){if(!p||!Number.isSafeInteger(p.id)||p.id<1||ids.has(p.id)||!xyz(p).every(v=>numeric(v,-3.8,3.8))||!Array.isArray(p.v)||p.v.length!==3||!p.v.every(v=>numeric(v,-12,12))||!numeric(p.mass,.5,3)||typeof p.pin!=='boolean'||p.pin&&p.v.some(v=>v!==0))return false;ids.add(p.id);}
 const seen=new Set();for(const e of r.edges){if(!e||!ids.has(e.a)||!ids.has(e.b)||e.a>=e.b||!numeric(e.rest,.08,13.2)||!numeric(e.stiff,.1,.95)||!numeric(e.motor,0,.18)||seen.has(edgeKey(e.a,e.b)))return false;seen.add(edgeKey(e.a,e.b));}
 return true;
}
function captureMechanics(w){
 if(!w.mechanics||!w.mesh||!geometryOK(w.mesh))return false;
 const m=w.mesh,group=components(m).filter(x=>x.length>=2).sort((a,b)=>b.length-a.length)[0];
 if(!group)return false;
 // Take a connected induced fragment when the discovered component exceeds
 // the bench budget; never discard edges between selected nodes.
 const ids=[group[0]];while(ids.length<12){const candidate=group.find(id=>!ids.includes(id)&&m.edges.some(e=>e.includes(id)&&e.some(x=>ids.includes(x)))&&m.edges.filter(e=>e.every(x=>x===id||ids.includes(x))).length<=24);if(candidate===undefined)break;ids.push(candidate);}
 if(ids.length<2)return false;
 const nodes=m.nodes.filter(p=>ids.includes(p.id)).map(p=>({...p,v:[0,0,0],mass:1,pin:false})),map=new Map(nodes.map(p=>[p.id,p]));
 const edges=m.edges.filter(e=>e.every(id=>map.has(id))).map(([a,b])=>({a,b,rest:gap(map.get(a),map.get(b)),stiff:.65,motor:0}));
 const rig={nodes,edges,time:0,sourceCycle:w.agent.cycle};if(!rigOK(rig))return false;
 w.mechanics.rig=rig;w.mechanics.stats.captures++;w.mechanics.archive=[];return true;
}
function mechanicalTarget(e,time){return e.rest*(1+e.motor*Math.sin(time*MECH_DT*2*Math.PI));}
function mechStep(r){
 const old=r.nodes.map(p=>xyz(p)),map=new Map(r.nodes.map(p=>[p.id,p])),axes=['x','y','z'];let contacts=0;
 for(const p of r.nodes)if(!p.pin){for(let j=0;j<3;j++){p.v[j]=Math.max(-12,Math.min(12,p.v[j]*.995+(j===1?-9.81*MECH_DT:0)));p[axes[j]]+=p.v[j]*MECH_DT;}}
 r.time++;
 for(let iter=0;iter<6;iter++){
  for(const e of r.edges){const a=map.get(e.a),b=map.get(e.b),d=gap(a,b);if(d<1e-9)continue;const wa=a.pin?0:1/a.mass,wb=b.pin?0:1/b.mass;if(!wa&&!wb)continue;const c=(d-mechanicalTarget(e,r.time))*e.stiff/d/(wa+wb);for(const k of axes){const dv=b[k]-a[k];a[k]+=dv*c*wa;b[k]-=dv*c*wb;}}
  // Node contacts only; no edge/face contact or solid interaction.
  for(let i=0;i<r.nodes.length;i++)for(let j=i+1;j<r.nodes.length;j++){const a=r.nodes[i],b=r.nodes[j],d=gap(a,b),wa=a.pin?0:1/a.mass,wb=b.pin?0:1/b.mass;if(d>=.08||!wa&&!wb)continue;const u=d>1e-9?axes.map(k=>(b[k]-a[k])/d):[1,0,0],c=(.08-d)/(wa+wb);for(let k=0;k<3;k++){a[axes[k]]-=u[k]*c*wa;b[axes[k]]+=u[k]*c*wb;}}
  for(const p of r.nodes)if(!p.pin)for(const k of axes)p[k]=Math.max(-3.8,Math.min(3.8,p[k]));
 }
 for(let i=0;i<r.nodes.length;i++){const p=r.nodes[i];if(p.pin){p.v=[0,0,0];continue;}p.v=axes.map((k,j)=>Math.max(-12,Math.min(12,(p[k]-old[i][j])/MECH_DT)));if(p.y<=-3.8+1e-8){contacts++;p.v[0]*=.8;p.v[2]*=.8;if(p.v[1]<0)p.v[1]=0;}}
 return contacts;
}
function mechMetrics(r){
 const map=new Map(r.nodes.map(p=>[p.id,p]));const errors=r.edges.map(e=>Math.abs(gap(map.get(e.a),map.get(e.b))-mechanicalTarget(e,r.time))/e.rest);
 let energy=0,speed=0;for(const p of r.nodes){const v=Math.hypot(...p.v);energy+=.5*p.mass*v*v;speed+=v;}
 return {strain:errors.reduce((a,b)=>a+b,0)/errors.length,maxStrain:Math.max(...errors),speed:speed/r.nodes.length,energy,pinned:r.nodes.filter(p=>p.pin).length,motors:r.edges.filter(e=>e.motor>0).length,floor:r.nodes.filter(p=>p.y<=-3.8+1e-8).length};
}
function mechApply(r,a){
 if(!rigOK(r)||!a)return false;const p=r.nodes.find(p=>p.id===a.id),e=r.edges[a.edge];
 if(a.op==='pin'&&p&&typeof a.value==='boolean'&&p.pin!==a.value){p.pin=a.value;p.v=[0,0,0];return true;}
 if(a.op==='mass'&&p&&numeric(a.value,.5,3)&&p.mass!==a.value){p.mass=a.value;return true;}
 if(a.op==='spring'&&e&&numeric(a.value,.1,.95)&&e.stiff!==a.value){e.stiff=a.value;return true;}
 if(a.op==='motor'&&e&&numeric(a.value,0,.18)&&e.motor!==a.value){e.motor=a.value;return true;}
 if(a.op==='kick'&&p&&!p.pin&&Number.isInteger(a.axis)&&a.axis>=0&&a.axis<3&&numeric(a.value,-2,2)&&a.value!==0){p.v[a.axis]=Math.max(-12,Math.min(12,p.v[a.axis]+a.value));return true;}
 return false;
}
function mechVector(r){const m=mechMetrics(r);return [Math.min(1,m.strain),Math.min(1,m.speed/5),m.pinned/r.nodes.length,m.motors/r.edges.length,m.floor/r.nodes.length,r.nodes.reduce((s,p)=>s+p.mass,0)/r.nodes.length/3];}
function mechanicsTick(w){
 const m=w.mechanics;if(!m.rig&&!captureMechanics(w))return null;
 let rng=m.seed;const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;};
 const r=m.rig,cycle=w.agent.cycle;let decision=null;
 if(cycle%10===0){
  const propose=()=>{const p=r.nodes[Math.floor(rand()*r.nodes.length)],edge=Math.floor(rand()*r.edges.length),op=MECH_OPS[Math.floor(rand()*MECH_OPS.length)];return op==='pin'?{op,id:p.id,value:!p.pin}:op==='mass'?{op,id:p.id,value:.5+rand()*2.5}:op==='spring'?{op,edge,value:.1+rand()*.85}:op==='motor'?{op,edge,value:rand()<.3?0:.04+rand()*.14}:{op,id:p.id,axis:Math.floor(rand()*3),value:rand()*4-2};};
  const simulate=a=>{const q=clone(r);if(a&&!mechApply(q,a))return null;for(let i=0;i<12;i++)mechStep(q);m.stats.rollouts++;if(!rigOK(q))return null;const v=mechVector(q),mm=mechMetrics(q),ds=m.archive.map(x=>Math.sqrt(x.reduce((s,y,i)=>s+(y-v[i])**2,0)/6)).sort((a,b)=>a-b),k=Math.min(3,ds.length);return {score:(k?ds.slice(0,k).reduce((s,x)=>s+x,0)/k:0)+.03*Math.min(1,mm.speed)-.5*Math.max(0,mm.maxStrain-.15)-.12*(mm.pinned===q.nodes.length?1:0),metrics:mm};};
  const baseline=simulate(null),choices=Array.from({length:w.mode==='learn'?6:1},propose),explore=rand()<.15;let best=null;
  for(const a of choices){const v=simulate(a);if(!v)continue;const gain=v.score-(baseline?.score??0),rank=gain+.02*(m.model[a.op]?.mean||0);if(!best||(!explore&&rank>best.rank))best={a,gain,rank,metrics:v.metrics};}
  m.stats.attempts++;const ok=!!best&&(w.mode==='random'||explore||best.gain>=.001)&&mechApply(r,best.a);
  if(ok)m.stats.accepted++;else m.stats.rejected++;
  if(best&&w.mode==='learn'){const q=m.model[best.a.op]||(m.model[best.a.op]={n:0,mean:0});q.n++;q.mean+=(best.gain-q.mean)*Math.max(.03,1/q.n);}
  decision={action:best?.a||null,ok,gain:best?.gain??null,predicted:best?.metrics||null};m.seed=rng;
 }
 for(let i=0;i<4;i++){mechStep(r);m.stats.steps++;}
 if(!rigOK(r))throw Error('Estado mecânico inválido');
 if(cycle%10===0){bounded(m.archive,mechVector(r),40);bounded(m.trace,{cycle,...decision,actual:mechMetrics(r)},128);}
 return {cycle,decision,metrics:mechMetrics(r)};
}
function restoreMechanics(m){
 if(m==null)return null;
 if(typeof m.enabled!=='boolean'||!Number.isSafeInteger(m.seed)||m.seed<1||m.seed>4294967295||m.rig!==null&&!rigOK(m.rig)||!m.stats||!['captures','steps','attempts','accepted','rejected','rollouts'].every(k=>Number.isSafeInteger(m.stats[k])&&m.stats[k]>=0)||m.stats.attempts!==m.stats.accepted+m.stats.rejected||!Array.isArray(m.archive)||m.archive.length>40||!m.archive.every(v=>Array.isArray(v)&&v.length===6&&v.every(x=>numeric(x,0,1)))||!m.model||Object.keys(m.model).length>5||!Object.entries(m.model).every(([k,v])=>MECH_OPS.includes(k)&&Number.isSafeInteger(v.n)&&v.n>0&&Number.isFinite(v.mean))||!Array.isArray(m.trace)||m.trace.length>128)throw Error('Bancada mecânica inválida');
 return clone(m);
}

// Functional assays: identical starting states and matched-duration controls.
// Independent of the novelty score and the existing physics decision policy.
const FUNCTION_LIMIT=12,FUNCTION_STEPS=120;
function functionalEnable(w,on){if(on&&!w.functional)w.functional={enabled:true,tests:0,qualified:0,saved:0,reused:0,last:null,library:[]};if(w.functional)w.functional.enabled=!!on;}
function functionalAssay(r){
 if(!rigOK(r))throw Error('Estrutura mecânica inválida');
 const base=clone(r);base.time=0;for(const p of base.nodes)p.v=[0,0,0];
 const active=clone(base),passive=clone(base),loaded=clone(base),unloaded=clone(base);
 for(const q of [passive,loaded,unloaded])for(const e of q.edges)e.motor=0;
 const direct=new Set(base.edges.filter(e=>e.motor>0).flatMap(e=>[e.a,e.b]));
 const remote=base.nodes.map((p,i)=>!p.pin&&!direct.has(p.id)?i:-1).filter(i=>i>=0);
 const payload=base.nodes.map((p,i)=>!p.pin&&p.mass<=1.5&&p.y>-2.8?i:-1).filter(i=>i>=0);
 // Extra payload is represented by doubling selected masses within solver bounds.
 for(const i of payload)loaded.nodes[i].mass*=2;
 let motion2=0,peak=0,strain=0,loadStrain=0,loadDrop=0,baselineDrop=0,above=true,samples=0;
 for(let k=0;k<FUNCTION_STEPS;k++){
  for(const q of [active,passive,loaded,unloaded])mechStep(q);
  strain=Math.max(strain,mechMetrics(active).maxStrain);loadStrain=Math.max(loadStrain,mechMetrics(loaded).maxStrain);
  if(k>=60){
   samples++;
   for(const i of remote){const d=gap(active.nodes[i],passive.nodes[i]);motion2+=d*d;peak=Math.max(peak,d);}
   for(const i of payload){loadDrop=Math.max(loadDrop,base.nodes[i].y-loaded.nodes[i].y);baselineDrop=Math.max(baselineDrop,base.nodes[i].y-unloaded.nodes[i].y);if(loaded.nodes[i].y<=-3.7)above=false;}
  }
 }
 const valid=[active,passive,loaded,unloaded].every(rigOK);
 const rms=remote.length?Math.sqrt(motion2/(samples*remote.length)):0;
 const transmission=valid&&direct.size>0&&remote.length>0&&rms>=.035&&strain<=.25;
 const support=valid&&payload.length>0&&base.nodes.some(p=>p.pin)&&above&&loadDrop<=.25&&loadStrain<=.15;
 return {steps:FUNCTION_STEPS,valid,remote:remote.length,payload:payload.length,rms,peak,strain,loadStrain,loadDrop,baselineDrop,transmission,support};
}
function functionalKey(r){
 // Exact parameter/geometry identity; this does not claim shape equivalence.
 return JSON.stringify([r.nodes.map(p=>[p.id,...xyz(p).map(v=>Math.round(v*100)),p.pin,Math.round(p.mass*100)]),r.edges.map(e=>[e.a,e.b,Math.round(e.rest*100),Math.round(e.stiff*100),Math.round(e.motor*100)])]);
}
function functionalTest(w){
 const f=w.functional,r=w.mechanics?.rig;if(!f||!r)throw Error('Ative a avaliação e capture um componente');
 const evidence=functionalAssay(r);f.tests++;f.last={cycle:w.agent.cycle,...evidence};
 if(evidence.transmission||evidence.support){
  f.qualified++;
  const key=functionalKey(r);
  if(!f.library.some(x=>x.key===key)){
   const testedRig=clone(r);testedRig.time=0;for(const p of testedRig.nodes)p.v=[0,0,0];
   const item={key,cycle:w.agent.cycle,rig:testedRig,evidence};
   // Bounded archive with distinct function classes; replace only a weaker
   // item in the same class, never erase the only example of another class.
   const kind=e=>String(e.transmission)+':'+String(e.support);
   const value=e=>(e.transmission?Math.min(1,e.rms):0)+(e.support?1-Math.min(1,e.loadDrop):0)-.2*e.strain;
   if(f.library.length<FUNCTION_LIMIT){f.library.push(item);f.saved++;}
   else {const candidates=f.library.map((x,i)=>({x,i})).filter(x=>kind(x.x.evidence)===kind(evidence)).sort((a,b)=>value(a.x.evidence)-value(b.x.evidence));const weakest=candidates[0];
    if(weakest&&value(evidence)>value(weakest.x.evidence)+.001){f.library[weakest.i]=item;f.saved++;}
    else if(!weakest){const counts={};for(const x of f.library)counts[kind(x.evidence)]=(counts[kind(x.evidence)]||0)+1;const replace=f.library.map((x,i)=>({x,i})).filter(x=>counts[kind(x.x.evidence)]>1).sort((a,b)=>value(a.x.evidence)-value(b.x.evidence))[0];if(replace){f.library[replace.i]=item;f.saved++;}}
   }
  }
 }
 return clone(f.last);
}
function functionalReuse(w,index){
 const f=w.functional,item=f?.library[index];if(!item||!w.mechanics)throw Error('Descoberta inexistente');
 const evidence=functionalAssay(item.rig);
 if(!evidence.valid||(!evidence.transmission&&!evidence.support)||evidence.transmission!==item.evidence.transmission||evidence.support!==item.evidence.support)throw Error('Reteste funcional reprovado');
 const next=clone(item.rig);next.time=0;for(const p of next.nodes)p.v=[0,0,0];w.mechanics.rig=next;w.mechanics.archive=[];f.reused++;return evidence;
}
function functionalEvidenceOK(e){
 return e&&e.steps===FUNCTION_STEPS&&typeof e.valid==='boolean'&&typeof e.transmission==='boolean'&&typeof e.support==='boolean'&&['remote','payload'].every(k=>Number.isInteger(e[k])&&e[k]>=0&&e[k]<=12)&&['rms','peak','strain','loadStrain','loadDrop','baselineDrop'].every(k=>Number.isFinite(e[k])&&e[k]>=0&&e[k]<=200)&&(!e.transmission||(e.valid&&e.remote>0&&e.rms>=.035&&e.strain<=.25))&&(!e.support||(e.valid&&e.payload>0&&e.loadDrop<=.25&&e.loadStrain<=.15));
}
function restoreFunctional(f){
 if(f==null)return null;
 if(typeof f.enabled!=='boolean'||!['tests','qualified','saved','reused'].every(k=>Number.isSafeInteger(f[k])&&f[k]>=0)||f.qualified>f.tests||f.saved>f.qualified||!Array.isArray(f.library)||f.library.length>FUNCTION_LIMIT||f.library.length>f.saved||f.last!==null&&(!functionalEvidenceOK(f.last)||!Number.isSafeInteger(f.last.cycle)||f.last.cycle<0)||!f.library.every(x=>x&&rigOK(x.rig)&&functionalEvidenceOK(x.evidence)&&(x.evidence.transmission||x.evidence.support)&&x.key===functionalKey(x.rig)&&evolutionOriginOK(x)&&Number.isSafeInteger(x.cycle)&&x.cycle>=0)||new Set(f.library.map(x=>x.key)).size!==f.library.length)throw Error('Memória funcional inválida');
 return clone(f);
}

// Transfer mechanical parameters by relative graph roles; never copy donor geometry.
function adaptationEnable(w,on){if(on&&!w.adaptation)w.adaptation={enabled:true,runs:0,candidates:0,passed:0,archived:0,log:[]};if(w.adaptation)w.adaptation.enabled=!!on;}
function topology(r){const d=r.nodes.map(p=>r.edges.filter(e=>e.a===p.id||e.b===p.id).length).sort((a,b)=>a-b);return r.nodes.length+':'+r.edges.length+':'+d.join(',');}
function roles(r){const ys=r.nodes.map(p=>p.y),lo=Math.min(...ys),span=Math.max(.08,Math.max(...ys)-lo),maxDegree=Math.max(1,...r.nodes.map(p=>r.edges.filter(e=>e.a===p.id||e.b===p.id).length));return new Map(r.nodes.map(p=>[p.id,[(p.y-lo)/span,r.edges.filter(e=>e.a===p.id||e.b===p.id).length/maxDegree]]));}
function adaptParameters(target,source,part,bias){
 const q=clone(target),sr=roles(source),tr=roles(q),dist=(a,b)=>Math.abs(a[0]-b[0])*bias+Math.abs(a[1]-b[1])*(1-bias);
 const nearest=(id)=>source.nodes.slice().sort((a,b)=>dist(sr.get(a.id),tr.get(id))-dist(sr.get(b.id),tr.get(id))||a.id-b.id)[0];
 if(part!=='motor'){
  const pins=source.nodes.filter(p=>p.pin),available=q.nodes.slice();for(const p of q.nodes){p.pin=false;p.v=[0,0,0];p.mass=nearest(p.id).mass;}
  for(const p of pins.slice(0,q.nodes.length-1)){available.sort((a,b)=>dist(sr.get(p.id),tr.get(a.id))-dist(sr.get(p.id),tr.get(b.id))||a.id-b.id);available.shift().pin=true;}
  for(const e of q.edges){const rank=s=>Math.min(dist(sr.get(s.a),tr.get(e.a))+dist(sr.get(s.b),tr.get(e.b)),dist(sr.get(s.b),tr.get(e.a))+dist(sr.get(s.a),tr.get(e.b)));e.stiff=source.edges.slice().sort((a,b)=>rank(a)-rank(b))[0].stiff;}
 }
 if(part!=='support'){
  const available=q.edges.slice();for(const e of q.edges)e.motor=0;
  for(const s of source.edges.filter(e=>e.motor>0).sort((a,b)=>b.motor-a.motor)){
   if(!available.length)break;
   const rank=e=>Math.min(dist(sr.get(s.a),tr.get(e.a))+dist(sr.get(s.b),tr.get(e.b)),dist(sr.get(s.b),tr.get(e.a))+dist(sr.get(s.a),tr.get(e.b)));
   available.sort((a,b)=>rank(a)-rank(b));available.shift().motor=s.motor;
  }
 }
 q.time=0;for(const p of q.nodes)p.v=[0,0,0];return q;
}
function adaptationEvidence(r){const changed=clone(r);for(const p of changed.nodes)if(!p.pin)p.mass=Math.min(3,p.mass*1.1);return [functionalAssay(r),functionalAssay(changed)];}
function functionValue(e){return (e.transmission?1+Math.min(.5,e.rms):0)+(e.support?1+.2*(1-e.loadDrop/.25):0);}
function adaptationPass(a,b){return a.every((e,i)=>e.valid&&(!b[i].transmission||e.transmission)&&(!b[i].support||e.support)&&functionValue(e)>functionValue(b[i])+.005);}
function adaptFunctions(w){
 const a=w.adaptation,f=w.functional;
 if(!a||!f?.library.length||!w.mesh||!w.mechanics)throw Error('Necessário descoberta funcional e matéria geométrica');
 if(w.mission?.status==='pending'||w.reference||w.mode!=='learn')throw Error('Adaptação somente em exploração livre');
 // Capture a new target from the mesh without touching the live bench.
 const shadow={...w,mechanics:{...w.mechanics,stats:{...w.mechanics.stats}}};
 if(!captureMechanics(shadow))return {reason:'Sem componente conectado'};
 const target=shadow.mechanics.rig,shape=topology(target),sources=f.library.filter(x=>topology(x.rig)!==shape).slice(-3);
 if(!sources.length)return {reason:'Nenhuma descoberta com topologia suficientemente diferente'};
 const baseline=adaptationEvidence(target),candidates=[];
 for(const s of sources){candidates.push({rig:adaptParameters(target,s.rig,'all',.65),sources:[s.key]});}
 const support=sources.find(x=>x.evidence.support),motor=sources.find(x=>x.evidence.transmission&&x!==support);
 if(support&&motor)candidates.push({rig:adaptParameters(adaptParameters(target,support.rig,'support',.65),motor.rig,'motor',.65),sources:[support.key,motor.key]});
 // Another role weighting, fixed budget <= 6.
 for(const s of sources.slice(0,2))candidates.push({rig:adaptParameters(target,s.rig,'all',.25),sources:[s.key]});
 let best=null,tested=0,combined=0;const seen=new Set();
 for(const c of candidates){const key=functionalKey(c.rig);if(seen.has(key)||!rigOK(c.rig))continue;seen.add(key);tested++;if(c.sources.length===2)combined++;
  const evidence=adaptationEvidence(c.rig),pass=adaptationPass(evidence,baseline);if(w.functionalReplay)bounded(w.functionalReplay,{cycle:w.agent.cycle,x:neuralFeatures(c.rig),y:+pass},1000);if(!pass)continue;
  const value=Math.min(...evidence.map(functionValue));if(!best||value>best.value)best={...c,key,evidence,value};
 }
 a.runs++;a.candidates+=tested;let archived=false;
 if(best){a.passed++;const n=f.saved;functionalTest({...w,mechanics:{...w.mechanics,rig:best.rig}});archived=f.saved>n;if(archived)a.archived++;}
 const result={cycle:w.agent.cycle,topology:shape,tested,combined,baseline,passed:!!best,archived,sources:best?.sources||[],key:best?.key||null,evidence:best?.evidence||null};bounded(a.log,result,24);return clone(result);
}
function restoreAdaptation(a){
 if(a==null)return null;
 const pair=x=>Array.isArray(x)&&x.length===2&&x.every(functionalEvidenceOK);
 if(typeof a.enabled!=='boolean'||!['runs','candidates','passed','archived'].every(k=>Number.isSafeInteger(a[k])&&a[k]>=0)||a.passed>a.runs||a.archived>a.passed||a.candidates>a.runs*6||!Array.isArray(a.log)||a.log.length>24||!a.log.every(x=>x&&Number.isSafeInteger(x.cycle)&&x.cycle>=0&&textOK(x.topology,100)&&Number.isInteger(x.tested)&&x.tested>=0&&x.tested<=6&&Number.isInteger(x.combined)&&x.combined>=0&&x.combined<=1&&x.combined<=x.tested&&pair(x.baseline)&&typeof x.passed==='boolean'&&typeof x.archived==='boolean'&&(!x.archived||x.passed)&&Array.isArray(x.sources)&&x.sources.length<=2&&x.sources.every(k=>textOK(k,10000))&&(x.passed?textOK(x.key,10000)&&x.sources.length>0&&pair(x.evidence)&&adaptationPass(x.evidence,x.baseline):x.key===null&&x.evidence===null&&x.sources.length===0)))throw Error('Histórico de adaptação inválido');
 return clone(a);
}


// Native donor evidence, reproduced with Alpha 9 in 1000 ticks, not external weights.
const BOOT_DONORS=[{"seed":1907,"key":"[[[1,-318,-380,200,false,100],[2,75,-380,-243,false,100],[4,185,-380,98,false,95]],[[1,4,514,24,0],[2,4,359,67,0],[1,2,567,65,8]]]","cycle":100,"rig":{"nodes":[{"id":1,"x":-3.182764779274697,"y":-3.8,"z":2.002185188516264,"v":[0,0,0],"mass":1,"pin":false},{"id":2,"x":0.7536027806463208,"y":-3.8,"z":-2.432363887185115,"v":[0,0,0],"mass":1,"pin":false},{"id":4,"x":1.854764927847888,"y":-3.8,"z":0.9843438450063975,"v":[0,0,0],"mass":0.9475832747993991,"pin":false}],"edges":[{"a":1,"b":4,"rest":5.140958436349737,"stiff":0.2437190941418521,"motor":0},{"a":2,"b":4,"rest":3.5899117298598497,"stiff":0.666381761978846,"motor":0},{"a":1,"b":2,"rest":5.671700850275785,"stiff":0.65,"motor":0.07731411011889577}],"time":0,"sourceCycle":5},"evidence":{"steps":120,"valid":true,"remote":1,"payload":0,"rms":0.08876278758227708,"peak":0.1331005976626912,"strain":0.006065888179626967,"loadStrain":0.0073028949815009455,"loadDrop":0,"baselineDrop":0,"transmission":true,"support":false}},{"seed":1951,"key":"[[[1,-185,-380,138,false,206],[3,226,-380,341,false,124],[4,-153,-380,76,false,272]],[[3,4,464,38,11],[1,4,70,18,0],[1,3,457,30,0]]]","cycle":350,"rig":{"nodes":[{"id":1,"x":-1.8515763409234827,"y":-3.8,"z":1.3796175696649373,"v":[0,0,0],"mass":2.0618535835528746,"pin":false},{"id":3,"x":2.2588051586615445,"y":-3.8,"z":3.413768210423786,"v":[0,0,0],"mass":1.2421513309236616,"pin":false},{"id":4,"x":-1.5266477785657004,"y":-3.8,"z":0.7599669684149174,"v":[0,0,0],"mass":2.718102226033807,"pin":false}],"edges":[{"a":3,"b":4,"rest":4.637790697329956,"stiff":0.37735927107278255,"motor":0.10955371640156955},{"a":1,"b":4,"rest":0.7001541324364001,"stiff":0.18218465831596403,"motor":0},{"a":1,"b":3,"rest":4.5703680749625635,"stiff":0.29803575987461955,"motor":0}],"time":0,"sourceCycle":6},"evidence":{"steps":120,"valid":true,"remote":1,"payload":0,"rms":0.18180588834111078,"peak":0.29720677229343184,"strain":0.02222202998571439,"loadStrain":0.001488853009623509,"loadDrop":0,"baselineDrop":0,"transmission":true,"support":false}},{"seed":1951,"key":"[[[1,-151,-380,157,false,279],[3,254,-380,370,true,124],[4,-119,-380,94,false,272]],[[3,4,464,38,14],[1,4,70,18,0],[1,3,457,30,0]]]","cycle":500,"rig":{"nodes":[{"id":1,"x":-1.5098779920518703,"y":-3.8,"z":1.572660909701682,"v":[0,0,0],"mass":2.7946384840179235,"pin":false},{"id":3,"x":2.537535879652942,"y":-3.8,"z":3.6955912194624507,"v":[0,0,0],"mass":1.2421513309236616,"pin":true},{"id":4,"x":-1.1945783065738467,"y":-3.8,"z":0.9440700021755285,"v":[0,0,0],"mass":2.718102226033807,"pin":false}],"edges":[{"a":3,"b":4,"rest":4.637790697329956,"stiff":0.37735927107278255,"motor":0.14498504012823105},{"a":1,"b":4,"rest":0.7001541324364001,"stiff":0.18218465831596403,"motor":0},{"a":1,"b":3,"rest":4.5703680749625635,"stiff":0.29803575987461955,"motor":0}],"time":0,"sourceCycle":6},"evidence":{"steps":120,"valid":true,"remote":1,"payload":0,"rms":0.3396967284577373,"peak":0.7548978090686743,"strain":0.1661807587452136,"loadStrain":0.0014314786914023242,"loadDrop":0,"baselineDrop":0,"transmission":true,"support":false}}];
// IEEE-754 transcendental functions may differ in the last digits across V8/OS.
 // Require identical categorical results and node counts; continuous readings
 // must agree within 1e-8 absolute + 1e-6 relative (not the acceptance thresholds).
function donorEvidenceMatches(actual,reference){
 if(!functionalEvidenceOK(actual)||!functionalEvidenceOK(reference))return false;
 if(!['steps','valid','remote','payload','transmission','support'].every(k=>actual[k]===reference[k]))return false;
 return ['rms','peak','strain','loadStrain','loadDrop','baselineDrop'].every(k=>Math.abs(actual[k]-reference[k])<=1e-8+1e-6*Math.max(Math.abs(actual[k]),Math.abs(reference[k])));
}
function bootstrapFunctional(w){
 if(w.agent.cycle||w.functional?.library.length||w.learning.pack)throw Error('Bootstrap somente em mundo novo sem base');
 const shadow=clone(w);importKnowledge(shadow);functionalEnable(shadow,true);
 for(const donor of BOOT_DONORS){const e=functionalAssay(donor.rig);if(functionalKey(donor.rig)!==donor.key||!donorEvidenceMatches(e,donor.evidence))throw Error('Doador não reproduzido: '+donor.seed+'/'+donor.cycle);const n=shadow.functional.saved;functionalTest({...shadow,mechanics:{rig:donor.rig}});if(shadow.functional.saved>n){const item=shadow.functional.library.find(x=>x.key===donor.key);if(item)item.origin={kind:'native-donor',seed:donor.seed,cycle:donor.cycle};}}
 if(!shadow.functional.library.length)throw Error('Nenhum doador válido');
 meshEnable(shadow,true);mechanicsEnable(shadow,true);adaptationEnable(shadow,true);Object.assign(w,shadow);return {donors:w.functional.library.length,classes:w.learning.pack.classes};
}
// Fixed-budget comparison: two individual proposals and one either combined or alternate individual.
function compareCombination(target,support,motor,combine){
 if(!rigOK(target)||!rigOK(support)||!rigOK(motor))throw Error('Bancada inválida');
 const base=adaptationEvidence(target),q=[adaptParameters(target,support,'all',.65),adaptParameters(target,motor,'all',.65),combine?adaptParameters(adaptParameters(target,support,'support',.65),motor,'motor',.65):adaptParameters(target,motor,'all',.25)];
 const rows=q.map((rig,i)=>{const evidence=adaptationEvidence(rig);return {index:i,combined:combine&&i===2,passed:adaptationPass(evidence,base),value:Math.min(...evidence.map(functionValue)),evidence,rig};});
 const best=rows.filter(x=>x.passed).sort((a,b)=>b.value-a.value||a.index-b.index)[0]||null;return {base,rows,best};
}
// Experimental discovery: parameter search on geometry created by the world.
 // Does not generate/hand-build donor geometry and never edits the live bench.
function discoveryTarget(w){
 if(w.mode!=='learn'||w.reference||w.mission?.status==='pending'||!w.mesh||!w.mechanics)throw Error('Descoberta exige exploração livre com malha e bancada');
 const shadow={...w,mechanics:{...w.mechanics,stats:{...w.mechanics.stats}}};
 return captureMechanics(shadow)?shadow.mechanics.rig:null;
}
function functionalProposals(w,target,budget){
 let rng=(w.seed^Math.imul(w.agent.cycle+1,0x9e3779b1))>>>0||1;
 const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;};
 const proposals=[];
 for(let i=0;i<budget;i++){
  const r=clone(target),mode=i%3,rank=r.nodes.map(p=>({p,rank:p.y+.5*r.edges.filter(e=>e.a===p.id||e.b===p.id).length+(rand()-.5)*2})).sort((a,b)=>b.rank-a.rank||a.p.id-b.p.id);
  // Candidate families: support, transmission, mixed. Coordinates and edges stay fixed.
  const pins=mode===1?Math.floor(rand()*2):Math.max(1,Math.ceil(rank.length*(.15+rand()*.35)));
  for(let j=0;j<rank.length;j++){rank[j].p.pin=j<Math.min(rank.length-1,pins);rank[j].p.mass=.5+rand();}
  for(const e of r.edges){e.stiff=.65+rand()*.3;e.motor=0;}
  if(mode!==0){const eligible=r.edges.filter(e=>!r.nodes.find(p=>p.id===e.a).pin||!r.nodes.find(p=>p.id===e.b).pin);if(eligible.length)eligible[Math.floor(rand()*eligible.length)].motor=.09+rand()*.09;}
  proposals.push({index:i,mode:['support','transmission','mixed'][mode],rig:r,x:neuralFeatures(r)});
 }
 return proposals;
}
function discoverFunctional(w,budget=12){
 if(!Number.isInteger(budget)||budget<4||budget>24)throw Error('Orçamento entre 4 e 24');
 if(w.functionalSearch?.cycle===w.agent.cycle)return {reason:'Avance o mundo antes de repetir a busca',tested:0,accepted:0,rows:[]};
 const target=discoveryTarget(w);if(!target)return {reason:'Sem componente conectado',tested:0,accepted:0,rows:[]};
 if(!w.functional){functionalEnable(w,true);functionalEnable(w,false);}
 return evaluateFunctionalProposals(w,target,functionalProposals(w,target,budget));
}
function evaluateFunctionalProposals(w,target,proposals){
 const baseline=adaptationEvidence(target),rows=[];
 for(const {index:i,mode,rig:r,x} of proposals){
  const evidence=adaptationEvidence(r),support=evidence.every(e=>e.support),transmission=evidence.every(e=>e.transmission);
  const pass=adaptationPass(evidence,baseline)&&(support||transmission),key=functionalKey(r);let saved=false;
  if(pass){const count=w.functional.saved;functionalTest({...w,mechanics:{...w.mechanics,rig:r}});saved=w.functional.saved>count;if(saved){const item=w.functional.library.find(x=>x.key===key);if(item)item.origin={kind:'autonomous-search',seed:w.seed,cycle:w.agent.cycle,candidate:i,robust:{support,transmission}};}}
  if(w.functionalReplay)bounded(w.functionalReplay,{cycle:w.agent.cycle,x,y:+pass},1000);
  rows.push({index:i,mode,key,x,pass,saved,support,transmission,value:Math.min(...evidence.map(functionValue)),evidence});
 }
 const result={tested:rows.length,accepted:rows.filter(x=>x.pass).length,saved:rows.filter(x=>x.saved).length,rows};
 w.functionalSearch={cycle:w.agent.cycle,tested:result.tested,accepted:result.accepted,saved:result.saved,support:rows.filter(x=>x.pass&&x.support).length,transmission:rows.filter(x=>x.pass&&x.transmission).length};return result;
}
// Experimental fixed-budget policy: only selected candidates run the physical assay.
function discoverGuidedFunctional(w,budget=6,pool=24,network=null){
 if(!Number.isInteger(budget)||budget<6||budget>24||budget%3||!Number.isInteger(pool)||pool<budget||pool>24)throw Error('Orçamento da política inválido');
 const net=network??w.functionalGuard?.net;
 if(!neuralValid(net)||(network===null&&net.generation<1))throw Error('Treine a rede funcional protegida antes da seleção');
 if(w.functionalSearch?.cycle===w.agent.cycle)return {reason:'Avance o mundo antes de repetir a busca',tested:0,accepted:0,rows:[]};
 const target=discoveryTarget(w);if(!target)return {reason:'Sem componente conectado',tested:0,accepted:0,rows:[]};
 const all=functionalProposals(w,target,pool);
 const selected=['support','transmission','mixed'].flatMap(mode=>all.filter(p=>p.mode===mode).map(p=>({...p,prediction:neuralForward(net,p.x).p})).sort((a,b)=>b.prediction-a.prediction||a.index-b.index).slice(0,budget/3));
 if(!w.functional){functionalEnable(w,true);functionalEnable(w,false);}
 const r=evaluateFunctionalProposals(w,target,selected);
 const summary={cycle:w.agent.cycle,pool:all.length,tested:r.tested,accepted:r.accepted,saved:r.saved,selected:selected.map(p=>({index:p.index,mode:p.mode,prediction:p.prediction})),generation:net.generation};w.functionalPolicy=restorePolicySummary(summary);return {...r,...summary};
}
function restorePolicySummary(o){
 if(o==null)return null;
 if(!['cycle','pool','tested','accepted','saved','generation'].every(k=>Number.isSafeInteger(o[k])&&o[k]>=0)||o.tested<6||o.tested%3||o.pool<o.tested||o.pool>24||o.accepted>o.tested||o.saved>o.accepted||o.generation>1000||!Array.isArray(o.selected)||o.selected.length!==o.tested||new Set(o.selected.map(x=>x.index)).size!==o.tested||!o.selected.every(x=>x&&Number.isInteger(x.index)&&x.index>=0&&x.index<o.pool&&x.mode===['support','transmission','mixed'][x.index%3]&&numeric(x.prediction,0,1))||['support','transmission','mixed'].some(k=>o.selected.filter(x=>x.mode===k).length!==o.tested/3))throw Error('Histórico da política neural inválido');
 return clone(o);
}
// Only actual discoveries from two distinct worlds. Re-test all donor evidence;
// no trust in a copied provenance label as proof of external origin.
function selectAutonomousPair(teachers,supportOnly=false){
 const candidates=[];
 for(const w of teachers){for(const item of w.functional?.library||[]){const o=item.origin;if(o?.kind!=='autonomous-search'||o.seed!==w.seed||!rigOK(item.rig)||item.key!==functionalKey(item.rig))continue;
  const ev=adaptationEvidence(item.rig);if(!donorEvidenceMatches(ev[0],item.evidence))continue;
  candidates.push({seed:w.seed,key:item.key,cycle:o.cycle,rig:clone(item.rig),support:ev.every(e=>e.support),transmission:ev.every(e=>e.transmission),value:Math.min(...ev.map(functionValue))});
 }}
 candidates.sort((a,b)=>b.value-a.value||a.seed-b.seed||a.key.localeCompare(b.key));
 for(const support of candidates.filter(x=>x.support&&(!supportOnly||!x.transmission))){const motor=candidates.find(x=>x.transmission&&x.seed!==support.seed&&x.key!==support.key);if(motor)return {support,motor};}
 return null;
}
function discoverSupportFragments(w,budget=12){
 if(!Number.isInteger(budget)||budget<4||budget>24||!w.mesh||!geometryOK(w.mesh)||w.mode!=='learn'||w.reference||w.mission?.status==='pending')throw Error('Busca de fragmentos exige malha válida e exploração livre');
 if(w.fragmentSearch?.cycle===w.agent.cycle)return {reason:'Avance o mundo antes de repetir a busca de carga',tested:0,accepted:0,rows:[]};
 const mesh=w.mesh,byId=new Map(mesh.nodes.map(x=>[x.id,x])),neighbors=new Map(mesh.nodes.map(x=>[x.id,[]]));for(const [a,b] of mesh.edges){neighbors.get(a).push(b);neighbors.get(b).push(a);}
 // Determine all connected components and sample connected subgraphs. No new
 // node coordinates are constructed; every vertex and edge belongs to the native mesh.
 const components=[],seen=new Set();for(const n of mesh.nodes){if(seen.has(n.id))continue;const queue=[n.id];seen.add(n.id);for(let i=0;i<queue.length;i++)for(const x of neighbors.get(queue[i]))if(!seen.has(x)){seen.add(x);queue.push(x);}if(queue.length>=4)components.push(queue);}
 if(!components.length)return {reason:'Sem fragmento conectado de quatro nós',tested:0,accepted:0,rows:[]};
 let rng=(w.seed^Math.imul(w.agent.cycle+17,0x7f4a7c15))>>>0||1;const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;};
 const rows=[];if(!w.functional){functionalEnable(w,true);functionalEnable(w,false);}
 for(let i=0;i<budget;i++){
  const component=components[Math.floor(rand()*components.length)],size=4+Math.floor(rand()*Math.min(5,component.length-3)),seedRoot=component.map(id=>({id,score:byId.get(id).y+(rand()-.5)*2})).sort((a,b)=>b.score-a.score||a.id-b.id)[0].id,ids=[seedRoot];
  while(ids.length<size){const frontier=[...new Set(ids.flatMap(id=>neighbors.get(id))).values()].filter(x=>!ids.includes(x));if(!frontier.length)break;
   // Prefer short, near-vertical links to upper anchored vertices, with
   // stochastic exploration; this is a structural heuristic, not a scripted fixture.
   const score=id=>{const n=byId.get(id);return Math.max(...ids.filter(x=>neighbors.get(x).includes(id)).map(x=>{const p=byId.get(x),dx=n.x-p.x,dy=n.y-p.y,dz=n.z-p.z;return .8*Math.max(0,-dy)-.6*Math.hypot(dx,dz);}))+(rand()-.5)*2;};
   const ranked=frontier.map(id=>({id,score:score(id)})).sort((a,b)=>b.score-a.score||a.id-b.id);ids.push(ranked[0].id);
  }
  const nodes=mesh.nodes.filter(p=>ids.includes(p.id)).map(p=>({...p,v:[0,0,0],mass:.65+rand()*.6,pin:false})),edges=mesh.edges.filter(([a,b])=>ids.includes(a)&&ids.includes(b)).map(([a,b])=>{const p=byId.get(a),q=byId.get(b);return {a,b,rest:Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z),stiff:.8+rand()*.15,motor:0};});
  const pinCount=Math.min(nodes.length-2,Math.max(1,Math.floor(nodes.length*(.25+rand()*.25))));
  const ranked=nodes.map(p=>({p,rank:p.y+.25*edges.filter(e=>e.a===p.id||e.b===p.id).length+(rand()-.5)*.6})).sort((a,b)=>b.rank-a.rank||a.p.id-b.p.id);
  for(let j=0;j<pinCount;j++)ranked[j].p.pin=true;
  const rig={nodes,edges,time:0,sourceCycle:w.agent.cycle};
  if(!rigOK(rig)){rows.push({index:i,pass:false,reason:'invalid',nodes:nodes.length,edges:edges.length});continue;}
  const perturb=clone(rig);for(const p of perturb.nodes)if(!p.pin)p.mass=Math.min(3,p.mass*1.1);
  const evidence=[functionalAssay(rig),functionalAssay(perturb)],pass=evidence.every(e=>e.support&&e.payload>=2);let saved=false;
  if(pass){const count=w.functional.saved;functionalTest({...w,mechanics:{rig}});saved=w.functional.saved>count;if(saved){const item=w.functional.library.find(x=>x.key===functionalKey(rig));if(!item)throw Error('Arquivo não encontrado');item.origin={kind:'autonomous-search',method:'native-fragment',seed:w.seed,cycle:w.agent.cycle,candidate:i,robust:{support:true,transmission:false},tests:clone(evidence)};}}
  rows.push({index:i,pass,saved,nodes:nodes.length,edges:edges.length,pins:pinCount,evidence,rig});
 }
 const result={tested:rows.length,accepted:rows.filter(x=>x.pass).length,saved:rows.filter(x=>x.saved).length,invalid:rows.filter(x=>x.reason==='invalid').length,rows};w.fragmentSearch={cycle:w.agent.cycle,tested:result.tested,accepted:result.accepted,saved:result.saved,invalid:result.invalid};return result;
}

// Geometry-aware transfer: retain donor support mass/stiffness and anchor count,
 // choosing anchors on the target graph by height and coverage, not donor ids.
function guidedSupport(target,source,bias){
 const q=adaptParameters(target,source,'support',bias),count=Math.min(q.nodes.length-1,Math.max(1,Math.round(source.nodes.filter(p=>p.pin).length/source.nodes.length*q.nodes.length)));
 const byId=new Map(q.nodes.map(p=>[p.id,p])),ys=q.nodes.map(p=>p.y),lo=Math.min(...ys),span=Math.max(.08,Math.max(...ys)-lo),anchors=[];
 for(const p of q.nodes)p.pin=false;
 for(let i=0;i<count;i++){
  const priority=p=>{const neighbors=q.edges.filter(e=>e.a===p.id||e.b===p.id).map(e=>byId.get(e.a===p.id?e.b:e.a));const uncovered=neighbors.filter(n=>!n.pin&&!anchors.some(a=>q.edges.some(e=>[e.a,e.b].includes(a.id)&&[e.a,e.b].includes(n.id))));return bias*(p.y-lo)/span+(1-bias)*uncovered.length/Math.max(1,q.nodes.length-1);};
  const choice=q.nodes.filter(p=>!p.pin).sort((a,b)=>priority(b)-priority(a)||a.id-b.id)[0];choice.pin=true;anchors.push(choice);
 }
 return q;
}
function compareAutonomousPair(target,pair,combine,guided=false){
 if(!rigOK(target)||!pair||!rigOK(pair.support.rig)||!rigOK(pair.motor.rig)||pair.support.seed===pair.motor.seed)throw Error('São necessários dois doadores distintos');
 const s=pair.support.rig,m=pair.motor.rig,base=adaptationEvidence(target);
 const q=[adaptParameters(target,s,'all',.65),adaptParameters(target,m,'all',.65),adaptParameters(target,s,'all',.25),adaptParameters(target,m,'all',.25)];
 if(guided){const p=guidedSupport(target,s,.65),r=guidedSupport(target,s,.25);q.push(...(combine?[adaptParameters(p,m,'motor',.65),adaptParameters(r,m,'motor',.25)]:[p,r]));}
 else q.push(...(combine?[.65,.25].map(b=>adaptParameters(adaptParameters(target,s,'support',b),m,'motor',b)):[adaptParameters(target,s,'all',.9),adaptParameters(target,m,'all',.9)]));
 const rows=q.map((rig,index)=>{const evidence=adaptationEvidence(rig);return {index,combined:combine&&index>=4,passed:adaptationPass(evidence,base),value:Math.min(...evidence.map(functionValue)),support:evidence.every(e=>e.support),transmission:evidence.every(e=>e.transmission),evidence,rig};});
 return {base,rows,best:rows.filter(x=>x.passed).sort((a,b)=>b.value-a.value||a.index-b.index)[0]||null};
}
function combineAutonomous(w,teachers,guided=true){
 const target=discoveryTarget(w);if(!target)return {reason:'Sem componente conectado'};
 const pair=selectAutonomousPair(teachers.filter(t=>t.seed!==w.seed));if(!pair)return {reason:'Não existem dois doadores autônomos distintos e retestados'};
 const a=compareAutonomousPair(target,pair,false,guided),b=compareAutonomousPair(target,pair,true,guided);
 const selected=b.best?.combined&&(!a.best||b.best.value>a.best.value+.005)&&b.best.support&&b.best.transmission;
 let archived=false;if(selected){if(!w.functional){functionalEnable(w,true);functionalEnable(w,false);}const n=w.functional.saved,k=functionalKey(b.best.rig);functionalTest({...w,mechanics:{...w.mechanics,rig:b.best.rig}});archived=w.functional.saved>n;if(archived){const item=w.functional.library.find(x=>x.key===k);if(item)item.origin={kind:'autonomous-combination',sources:[{seed:pair.support.seed,key:pair.support.key,cycle:pair.support.cycle},{seed:pair.motor.seed,key:pair.motor.key,cycle:pair.motor.cycle}],cycle:w.agent.cycle};}}
 const result={a:a.best?.value??0,b:b.best?.value??0,combinedWinner:!!b.best?.combined,both:!!(b.best?.support&&b.best?.transmission),archived,donors:[pair.support.seed,pair.motor.seed],tests:a.rows.length+b.rows.length};w.functionalCombination={cycle:w.agent.cycle,...result};return result;
}

// Preserve all passive parameters of the support parent. The alternative
 // control uses native motor exploration; the treatment transfers motor roles.
function compareParentPreserved(pair,combine){
 const target=pair.support.rig,source=pair.motor.rig,base=adaptationEvidence(target),q=[adaptParameters(target,target,'all',.65),adaptParameters(target,source,'all',.65),adaptParameters(target,target,'all',.25),adaptParameters(target,source,'all',.25)];
 let rng=(pair.support.seed^Math.imul(pair.motor.seed,0x9e3779b1))>>>0||1;
 const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;};
 const sr=roles(source),tr=roles(target),motors=source.edges.filter(e=>e.motor>0).sort((a,b)=>b.motor-a.motor);
 for(let i=0;i<8;i++){
  const r=clone(target),bias=[.2,.4,.6,.8][i%4];r.time=0;for(const p of r.nodes)p.v=[0,0,0];for(const e of r.edges)e.motor=0;
  if(combine){
   const available=r.edges.slice(),dist=(a,b)=>Math.abs(a[0]-b[0])*bias+Math.abs(a[1]-b[1])*(1-bias);
   for(const e of motors){if(!available.length)break;const rank=x=>Math.min(dist(sr.get(e.a),tr.get(x.a))+dist(sr.get(e.b),tr.get(x.b)),dist(sr.get(e.a),tr.get(x.b))+dist(sr.get(e.b),tr.get(x.a)));
    available.sort((a,b)=>rank(a)-rank(b)||a.a-b.a||a.b-b.b);const index=Math.min(available.length-1,Math.floor(i/4)),dst=available.splice(index,1)[0];dst.motor=e.motor;
   }
  }else{const edge=r.edges[Math.floor(rand()*r.edges.length)];edge.motor=.09+rand()*.09;}
  q.push(r);
 }
 const rows=q.map((rig,index)=>{const evidence=adaptationEvidence(rig);return {index,combined:combine&&index>=4,passed:adaptationPass(evidence,base),value:Math.min(...evidence.map(functionValue)),support:evidence.every(e=>e.support),transmission:evidence.every(e=>e.transmission),evidence,rig};});
 return {base,rows,best:rows.filter(x=>x.passed).sort((a,b)=>b.value-a.value||a.index-b.index)[0]||null};
}

// Independent receiver: preserve native coordinates, edges, and anchor placement.
 // Both donors contribute role-mapped parameters; control uses single donors
 // or a native random actuator on the same passive receiver.
function compareIndependentReceiver(target,pair,combine,seed){
 if(!rigOK(target)||!pair||!rigOK(pair.support.rig)||!rigOK(pair.motor.rig)||pair.support.seed===pair.motor.seed||![pair.support.rig,pair.motor.rig].every(r=>topology(r)!==topology(target)))throw Error('Receptor e dois doadores de topologias independentes necessários');
 const source=pair.motor.rig,support=pair.support.rig,baseline=adaptationEvidence(target),targetRoles=roles(target),sourceRoles=roles(source),motors=source.edges.filter(e=>e.motor>0).sort((a,b)=>b.motor-a.motor),rows=[];
 const passive=(bias)=>{const q=adaptParameters(target,support,'support',bias);for(let i=0;i<q.nodes.length;i++)q.nodes[i].pin=target.nodes[i].pin;for(const e of q.edges)e.motor=0;return q;};
 const transferMotor=(r,bias,alt)=>{const q=clone(r),available=q.edges.slice();for(const e of q.edges)e.motor=0;const dist=(a,b)=>Math.abs(a[0]-b[0])*bias+Math.abs(a[1]-b[1])*(1-bias);for(const e of motors){if(!available.length)break;const rank=x=>Math.min(dist(sourceRoles.get(e.a),targetRoles.get(x.a))+dist(sourceRoles.get(e.b),targetRoles.get(x.b)),dist(sourceRoles.get(e.a),targetRoles.get(x.b))+dist(sourceRoles.get(e.b),targetRoles.get(x.a)));available.sort((a,b)=>rank(a)-rank(b)||a.a-b.a||a.b-b.b);const dst=available.splice(Math.min(available.length-1,alt),1)[0];dst.motor=e.motor;}return q;};
 let rng=(seed^Math.imul(pair.motor.seed,0x9e3779b1))>>>0||1;const rand=()=>{rng^=rng<<13;rng^=rng>>>17;rng^=rng<<5;rng=rng>>>0||1;return rng/4294967296;};
 const q=[passive(.35),passive(.65),transferMotor(target,.35,0),transferMotor(target,.65,1)];
 for(let i=0;i<8;i++){const bias=[.2,.4,.6,.8][i%4],alt=Math.floor(i/4);let r;
  if(combine)r=transferMotor(passive(bias),bias,alt);else{r=clone(target);for(const e of r.edges)e.motor=0;const edge=r.edges[Math.floor(rand()*r.edges.length)];edge.motor=.09+rand()*.09;}
  q.push(r);
 }
 for(let index=0;index<q.length;index++){const rig=q[index],evidence=adaptationEvidence(rig);rows.push({index,combined:combine&&index>=4,passed:adaptationPass(evidence,baseline),value:Math.min(...evidence.map(functionValue)),support:evidence.every(e=>e.support&&e.payload>=2),transmission:evidence.every(e=>e.transmission),evidence,rig});}
 return {baseline,rows,best:rows.filter(x=>x.passed).sort((a,b)=>b.value-a.value||a.index-b.index)[0]||null};
}
// Autonomous parent recombination: preserve the support parent's geometry.
 // Unlike topology transfer, this tests assembling a new functional child from
 // two independent archives on one parent's existing component.
function composeAutonomousParents(w,teachers,method='mapped'){
 if(!['mapped','preserved'].includes(method))throw Error('Método parental inválido');
 if(w.mode!=='learn'||w.reference||w.mission?.status==='pending')throw Error('Composição exige exploração livre');
 const pair=selectAutonomousPair(teachers.filter(t=>t.seed!==w.seed),method==='preserved');if(!pair)return {reason:'Doadores robustos distintos indisponíveis'};
 const target=pair.support.rig,a=method==='preserved'?compareParentPreserved(pair,false):compareAutonomousPair(target,pair,false),b=method==='preserved'?compareParentPreserved(pair,true):compareAutonomousPair(target,pair,true);
 const candidate=b.best,margin=(candidate?.value??0)-(a.best?.value??0),sources=[pair.support,pair.motor].map(p=>({seed:p.seed,cycle:p.cycle,key:p.key}));
 let archived=false,extra=null,qualified=false;
 if(candidate?.combined&&candidate.support&&candidate.transmission&&margin>.005){
  // Independent post-selection stress gate, not used in A/B scoring.
  extra=[.9,1.2].map(factor=>{const q=clone(candidate.rig);for(const p of q.nodes)if(!p.pin)p.mass=Math.max(.5,Math.min(3,p.mass*factor));return {factor,evidence:functionalAssay(q)};});
  qualified=extra.every(x=>x.evidence.support&&x.evidence.transmission);
  if(qualified){
   if(!w.functional){functionalEnable(w,true);functionalEnable(w,false);}
   const count=w.functional.saved,key=functionalKey(candidate.rig);functionalTest({...w,mechanics:{rig:candidate.rig}});archived=w.functional.saved>count;
   if(archived){const child=w.functional.library.find(x=>x.key===key);if(!child)throw Error('Resultado parental não localizado');child.origin={kind:'autonomous-parent-composition',geometrySource:pair.support.seed,sources:clone(sources),cycle:w.agent.cycle};}
  }
 }
 const result={cycle:w.agent.cycle,method,donors:sources,a:a.best?.value??0,b:b.best?.value??0,aPass:!!a.best,bPass:!!b.best,combinedWinner:!!candidate?.combined,both:!!(candidate?.support&&candidate?.transmission),qualified,archived,extra,tested:[a.rows.length,b.rows.length],baseline:a.base,selectedEvidence:candidate?.evidence||null,sharedIdentical:JSON.stringify(a.rows.slice(0,4))===JSON.stringify(b.rows.slice(0,4)),combinedCandidates:b.rows.slice(4).map(x=>({passed:x.passed,support:x.support,transmission:x.transmission,value:x.value,evidence:x.evidence}))};
 w.functionalParent=clone(result);return result;
}
function restoreParentSummary(o){
 if(o==null)return null;const pair=x=>Array.isArray(x)&&x.length===2&&x.every(functionalEvidenceOK);
 if(!['mapped','preserved'].includes(o.method)||!Number.isSafeInteger(o.cycle)||o.cycle<0||!Array.isArray(o.donors)||o.donors.length!==2||!o.donors.every(p=>p&&Number.isSafeInteger(p.seed)&&Number.isSafeInteger(p.cycle)&&p.cycle>=0&&textOK(p.key,10000))||o.donors[0].seed===o.donors[1].seed||!numeric(o.a,0,3)||!numeric(o.b,0,3)||!['aPass','bPass','combinedWinner','both','qualified','archived','sharedIdentical'].every(k=>typeof o[k]==='boolean')||!o.sharedIdentical||!pair(o.baseline)||!(o.selectedEvidence===null||pair(o.selectedEvidence))||!Array.isArray(o.tested)||o.tested.length!==2||o.tested.some(x=>x!==(o.method==='preserved'?12:6))||!Array.isArray(o.combinedCandidates)||o.combinedCandidates.length!==(o.method==='preserved'?8:2)||!o.combinedCandidates.every(x=>x&&['passed','support','transmission'].every(k=>typeof x[k]==='boolean')&&numeric(x.value,0,3)&&pair(x.evidence))||!(o.extra===null||Array.isArray(o.extra)&&o.extra.length===2&&o.extra.every((x,i)=>x.factor===[.9,1.2][i]&&functionalEvidenceOK(x.evidence)))||o.qualified&&(!o.combinedWinner||!o.both||!o.bPass||o.b<=o.a+.005||!o.extra?.every(x=>x.evidence.support&&x.evidence.transmission)||!o.selectedEvidence?.every(x=>x.support&&x.transmission))||o.archived&&!o.qualified)throw Error('Composição parental inválida');
 return clone(o);
}
function autoDiscoveryEnable(w,on){
 if(typeof on!=='boolean')throw Error('Estado de busca inválido');
 if(on){if(!w.mesh?.enabled)meshEnable(w,true);if(!w.mechanics?.enabled)mechanicsEnable(w,true);}
 if(!w.functionalAutomation)w.functionalAutomation={enabled:on,runs:0,tested:0,accepted:0};
 else w.functionalAutomation.enabled=on;
}
function restoreAutomation(o){
 if(o==null)return null;if(typeof o.enabled!=='boolean'||!['runs','tested','accepted'].every(k=>Number.isSafeInteger(o[k])&&o[k]>=0)||o.tested>o.runs*12||o.accepted>o.tested)throw Error('Busca automática inválida');return clone(o);
}
function autoDiscoveryTick(w){
 const a=w.functionalAutomation;if(!a?.enabled||w.mode!=='learn'||!w.mesh?.enabled||!w.mechanics?.enabled||w.reference||w.mission?.status==='pending'||w.agent.cycle%150!==0||w.functionalSearch?.cycle===w.agent.cycle)return null;
 const r=discoverFunctional(w,12);a.runs++;a.tested+=r.tested;a.accepted+=r.accepted;return {cycle:w.agent.cycle,tested:r.tested,accepted:r.accepted,saved:r.saved||0,reason:r.reason||null};
}

function rigConnected(r){const ids=new Set([r.nodes[0].id]),q=[r.nodes[0].id];for(let i=0;i<q.length;i++)for(const e of r.edges){const x=e.a===q[i]?e.b:e.b===q[i]?e.a:null;if(x!==null&&!ids.has(x)){ids.add(x);q.push(x);}}return ids.size===r.nodes.length;}
function evolutionEvidence(r){return [1,1.1,.9,1.2].map(factor=>{const q=clone(r);for(const p of q.nodes)if(!p.pin)p.mass=Math.max(.5,Math.min(3,p.mass*factor));return functionalAssay(q);});}
function evaluateEvolution(r){const e=evolutionEvidence(r);return {pass:e.every(t=>t.transmission&&t.support&&t.payload>=2),score:Math.min(...e.map(functionValue)),evidence:e};}
function evolveChildTrials(r,seed,topologyMutation,budget=12,exclude=[]){
 if(!rigOK(r)||!Number.isInteger(budget)||budget<4||budget>24)throw Error('Bancada inválida');
 const baseline=evaluateEvolution(r);let x=seed>>>0||1;const rand=()=>{x^=x<<13;x^=x>>>17;x^=x<<5;x=x>>>0||1;return x/4294967296;};const rows=[];
 for(let i=0;i<budget;i++){const q=clone(r),v=rand(),z=rand(),u=rand();let operation;
  if(topologyMutation){const additions=[];for(const a of q.nodes)for(const b of q.nodes)if(a.id<b.id&&!q.edges.some(e=>e.a===a.id&&e.b===b.id))additions.push([a,b]);const removals=q.edges.map((e,i)=>({e,i})).filter(x=>x.e.motor===0&&rigConnected({...q,edges:q.edges.filter((_,i)=>i!==x.i)}));
   if(additions.length&&q.edges.length<24&&(v<.55||!removals.length)){const [a,b]=additions[Math.floor(z*additions.length)];q.edges.push({a:a.id,b:b.id,rest:Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z),stiff:.3+u*.6,motor:0});operation='add';}
   else if(removals.length){q.edges.splice(removals[Math.floor(z*removals.length)].i,1);operation='remove';}
   else {rows.push({index:i,pass:false,reason:'no-edge-mutation'});continue;}
  }else{const e=q.edges[Math.floor(z*q.edges.length)];e.stiff=.1+u*.85;operation='stiffness';}
  if(!rigOK(q)||!rigConnected(q)){rows.push({index:i,pass:false,reason:'invalid',operation});continue;}
  const t=evaluateEvolution(q);rows.push({index:i,operation,topology:topology(q),novel:topology(q)!==topology(r),...t,rig:q});
 }
 return {baseline,rows,best:rows.filter(x=>x.pass&&(!topologyMutation||x.novel&&!exclude.includes(x.topology))).sort((a,b)=>b.score-a.score||a.index-b.index)[0]||null};
}

// Recover the conservative degree fingerprint from an archived parent key.
function topologyFromKey(key){
 try{const [nodes,edges]=JSON.parse(key);if(!Array.isArray(nodes)||!Array.isArray(edges)||nodes.length<2||nodes.length>12||edges.length<1||edges.length>24)return null;const ids=nodes.map(n=>n[0]);if(new Set(ids).size!==ids.length||!edges.every(e=>ids.includes(e[0])&&ids.includes(e[1])))return null;return nodes.length+':'+edges.length+':'+ids.map(id=>edges.filter(e=>e[0]===id||e[1]===id).length).sort((a,b)=>a-b).join(',');}catch{return null;}
}
function evolveAutonomousChild(w,index){
 const item=w.functional?.library[index],o=item?.origin;
 if(w.mode!=='learn'||w.reference||w.mission?.status==='pending'||!item||!['autonomous-parent-composition','autonomous-evolution'].includes(o?.kind)||!Array.isArray(o.sources)||o.sources.length!==2)throw Error('Selecione um filho parental na exploração livre');
 const parents=o.sources.map(p=>topologyFromKey(p.key));if(parents.some(x=>!x))throw Error('Genealogia inválida');
 const a=evolveChildTrials(item.rig,w.seed,false),b=evolveChildTrials(item.rig,w.seed,true,12,parents),best=b.best;
 const qualified=!!best&&b.baseline.pass&&best.score>=b.baseline.score-.05;let archived=false,key=null;
 if(qualified){key=functionalKey(best.rig);const n=w.functional.saved;functionalTest({...w,mechanics:{rig:best.rig}});archived=w.functional.saved>n;if(archived){const child=w.functional.library.find(x=>x.key===key);if(!child)throw Error('Evolução não localizada');child.origin={kind:'autonomous-evolution',geometrySource:o.geometrySource,sources:clone(o.sources),parentKey:item.key,generation:(o.generation||0)+1,cycle:w.agent.cycle,operation:best.operation,tests:clone(best.evidence),score:best.score};}}
 const report={cycle:w.agent.cycle,parentKey:item.key,parents,sourceTopology:topology(item.rig),generation:(o.generation||0)+1,a:a.best?.score??0,b:best?.score??0,baseline:b.baseline.score,aPassed:a.rows.filter(x=>x.pass).length,bPassed:b.rows.filter(x=>x.pass&&x.novel&&!parents.includes(x.topology)).length,tested:[a.rows.length,b.rows.length],qualified,archived,key,topology:best?.topology||null,operation:best?.operation||null,evidence:best?.evidence||null};
 w.functionalEvolution=clone(report);return report;
}
function evolutionOriginOK(item){
 const o=item.origin;if(!o)return true;
 if(o.kind==='autonomous-search'&&o.method==='native-fragment')return Array.isArray(o.tests)&&o.tests.length===2&&o.tests.every(x=>functionalEvidenceOK(x)&&x.support&&x.payload>=2)&&item.evidence.support&&item.evidence.payload>=2;
 if(o.kind!=='autonomous-evolution')return true;
 if(!Number.isSafeInteger(o.generation)||o.generation<1||!Number.isSafeInteger(o.cycle)||o.cycle<0||!['add','remove'].includes(o.operation)||!textOK(o.parentKey,10000)||!Array.isArray(o.sources)||o.sources.length!==2||!o.sources.every(p=>p&&Number.isSafeInteger(p.seed)&&Number.isSafeInteger(p.cycle)&&p.cycle>=0&&textOK(p.key,10000))||o.sources[0].seed===o.sources[1].seed||o.geometrySource!==o.sources[0].seed||!Array.isArray(o.tests)||o.tests.length!==4||!o.tests.every(x=>functionalEvidenceOK(x)&&x.support&&x.transmission&&x.payload>=2)||!numeric(o.score,0,3)||Math.abs(o.score-Math.min(...o.tests.map(functionValue)))>1e-8||!item.evidence.support||!item.evidence.transmission)return false;
 const parent=topologyFromKey(o.parentKey),sources=o.sources.map(p=>topologyFromKey(p.key));return !!parent&&sources.every(Boolean)&&topology(item.rig)!==parent&&!sources.includes(topology(item.rig));
}
function restoreEvolutionSummary(o){
 if(o==null)return null;
 if(!Number.isSafeInteger(o.cycle)||o.cycle<0||!textOK(o.parentKey,10000)||!Array.isArray(o.parents)||o.parents.length!==2||!o.parents.every(x=>textOK(x,100))||!textOK(o.sourceTopology,100)||!Number.isSafeInteger(o.generation)||o.generation<1||!['a','b','baseline'].every(k=>numeric(o[k],0,3))||!['aPassed','bPassed'].every(k=>Number.isInteger(o[k])&&o[k]>=0&&o[k]<=12)||!Array.isArray(o.tested)||o.tested.length!==2||o.tested.some(x=>x!==12)||typeof o.qualified!=='boolean'||typeof o.archived!=='boolean'||!(o.evidence===null||Array.isArray(o.evidence)&&o.evidence.length===4&&o.evidence.every(functionalEvidenceOK))||!(o.topology===null||textOK(o.topology,100))||![null,'add','remove'].includes(o.operation)||o.qualified&&(!o.evidence?.every(e=>e.support&&e.transmission&&e.payload>=2)||!o.topology||o.topology===o.sourceTopology||o.parents.includes(o.topology)||o.b<o.baseline-.05||!textOK(o.key,10000))||o.archived&&!o.qualified)throw Error('Evolução funcional inválida');return clone(o);
}
function restoreFragmentSummary(o){
 if(o==null)return null;if(!['cycle','tested','accepted','saved','invalid'].every(k=>Number.isSafeInteger(o[k])&&o[k]>=0)||o.tested>24||o.accepted+o.invalid>o.tested||o.saved>o.accepted)throw Error('Busca de fragmentos inválida');return clone(o);
}
function autoFragmentEnable(w,on){
 if(typeof on!=='boolean')throw Error('Estado de busca inválido');if(on){if(!w.mesh?.enabled)meshEnable(w,true);if(!w.mechanics?.enabled)mechanicsEnable(w,true);}
 if(!w.fragmentAutomation)w.fragmentAutomation={enabled:on,runs:0,tested:0,accepted:0};else w.fragmentAutomation.enabled=on;
}
function autoFragmentTick(w){
 const a=w.fragmentAutomation;if(!a?.enabled||w.mode!=='learn'||!w.mesh?.enabled||!w.mechanics?.enabled||w.reference||w.mission?.status==='pending'||w.agent.cycle%150!==0||w.fragmentSearch?.cycle===w.agent.cycle)return null;
 const r=discoverSupportFragments(w,12);a.runs++;a.tested+=r.tested;a.accepted+=r.accepted;return {cycle:w.agent.cycle,tested:r.tested,accepted:r.accepted,saved:r.saved||0,reason:r.reason||null};
}

// Optional summaries; older backups omit these fields and remain compatible.
function restoreSearchSummary(o){
 if(o==null)return null;
 if(!['cycle','tested','accepted','saved','support','transmission'].every(k=>Number.isSafeInteger(o[k])&&o[k]>=0)||o.tested>24||o.accepted>o.tested||o.saved>o.accepted||o.support>o.accepted||o.transmission>o.accepted)throw Error('Histórico de descoberta inválido');return clone(o);
}
function restoreCombinationSummary(o){
 if(o==null)return null;
 if(!Number.isSafeInteger(o.cycle)||o.cycle<0||!numeric(o.a,0,3)||!numeric(o.b,0,3)||!['combinedWinner','both','archived'].every(k=>typeof o[k]==='boolean')||o.archived&&(!o.combinedWinner||!o.both||o.b<=o.a+.005)||o.tests!==12||!Array.isArray(o.donors)||o.donors.length!==2||o.donors[0]===o.donors[1]||!o.donors.every(Number.isSafeInteger))throw Error('Histórico de combinação inválido');return clone(o);
}
// Import a bounded, declarative stroke-5 trace. No checkpoint execution or network request.
function creativeObservation(w,packet=null){
 if(packet===null)return {status:'offline',source:'CAIN-native',reference:null};
 if(packet.schema!=='cain-stroke5-1'||packet.model!=='Sketch-RNN'||typeof packet.checkpoint!=='string'||!packet.checkpoint.length||packet.checkpoint.length>200||!Array.isArray(packet.strokes)||packet.strokes.length<2||packet.strokes.length>4096)throw Error('Trajetória externa inválida');
 let x=0,y=0,pen=true;const lines=[];for(const s of packet.strokes){if(!Array.isArray(s)||s.length!==5||!s.slice(0,2).every(v=>numeric(v,-10000,10000))||!s.slice(2).every(v=>v===0||v===1)||s.slice(2).reduce((a,b)=>a+b,0)!==1)throw Error('Stroke-5 inválido');if(s[4])break;const nx=x+s[0],ny=y+s[1];if(pen)lines.push([x,y,nx,ny]);x=nx;y=ny;pen=s[2]===1;}
 if(!lines.length)throw Error('Trajetória sem linhas');
 const xs=lines.flatMap(v=>[v[0],v[2]]),ys=lines.flatMap(v=>[v[1],v[3]]),loX=Math.min(...xs),loY=Math.min(...ys),scale=Math.max(1,Math.max(...xs)-loX,Math.max(...ys)-loY);
 const points=lines.map(v=>v.map((x,i)=>(x-(i%2?loY:loX))/scale));const obs={status:'imported-unverified',source:packet.model,checkpoint:packet.checkpoint,segments:points};w.creative=obs;return clone(obs);
}
// Convert an observed vector drawing into the existing 8×8 visual target.
 // This is explicit imitation of a teacher output, not weight transfer.
function creativeReference(w){
 if(!w.creative?.segments?.length)throw Error('Importe uma trajetória antes');
 const obs=restoreCreative(w.creative),mass=Array(64).fill(0),hues=Array(64).fill(-1);
 for(const [x,y,X,Y] of obs.segments){const n=Math.max(1,Math.ceil(Math.hypot(X-x,Y-y)*32));for(let i=0;i<=n;i++){const f=i/n,col=Math.min(7,Math.floor((x+(X-x)*f)*8)),row=Math.min(7,Math.floor((y+(Y-y)*f)*8));mass[row*8+col]=1;}}
 const ref={mass,hues};if(!A.validVisual(ref))throw Error('Nenhuma célula visual válida');
 if(w.mission?.status==='pending')throw Error('Encerre a missão antes de adotar a referência');setReference(w,ref);w.referenceProvenance=null;return clone(ref);
}
// Neural classifier of functional candidate outcomes. Fixed topology 8→8→1.
function restoreReplay(a){if(a===undefined)return [];if(!Array.isArray(a)||a.length>1000||!a.every(e=>e&&Number.isSafeInteger(e.cycle)&&e.cycle>=0&&Array.isArray(e.x)&&e.x.length===8&&e.x.every(v=>numeric(v,0,1))&&(e.y===0||e.y===1)))throw Error('Replay inválido');return clone(a);}
function restoreCreative(o){if(o==null)return null;if(o.status!=='imported-unverified'||o.source!=='Sketch-RNN'||!textOK(o.checkpoint,200)||!Array.isArray(o.segments)||o.segments.length>4096||!o.segments.every(v=>Array.isArray(v)&&v.length===4&&v.every(x=>numeric(x,0,1))))throw Error('Observação inválida');return clone(o);}
function neuralFeatures(r){return [r.nodes.length/12,r.edges.length/24,r.nodes.filter(p=>p.pin).length/r.nodes.length,r.edges.filter(e=>e.motor>0).length/r.edges.length,r.nodes.reduce((s,p)=>s+p.mass,0)/r.nodes.length/3,r.edges.reduce((s,e)=>s+e.stiff,0)/r.edges.length,r.edges.reduce((s,e)=>s+e.motor,0)/r.edges.length/.18,(Math.max(...r.nodes.map(p=>p.y))-Math.min(...r.nodes.map(p=>p.y)))/7.6];}
function neuralNew(seed=17){let x=seed>>>0||1;const rand=()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return ((x>>>0)/4294967296-.5)*.2;};return {generation:0,weights:Array.from({length:8},()=>Array.from({length:8},rand)),bias:Array(8).fill(0),out:Array.from({length:8},rand),b:0,curve:[]};}
function neuralValid(n){return n&&Number.isSafeInteger(n.generation)&&n.generation>=0&&n.generation<=1000&&Array.isArray(n.weights)&&n.weights.length===8&&n.weights.every(v=>Array.isArray(v)&&v.length===8&&v.every(x=>numeric(x,-100,100)))&&[n.bias,n.out].every(v=>Array.isArray(v)&&v.length===8&&v.every(x=>numeric(x,-100,100)))&&numeric(n.b,-100,100)&&Array.isArray(n.curve)&&n.curve.length<=100&&n.curve.every(v=>Number.isSafeInteger(v.generation)&&numeric(v.train,0,100)&&numeric(v.test,0,100));}
function neuralForward(n,x){const h=n.weights.map((row,i)=>Math.tanh(n.bias[i]+row.reduce((s,v,j)=>s+v*x[j],0)));return {h,p:1/(1+Math.exp(-Math.max(-30,Math.min(30,n.b+n.out.reduce((s,v,i)=>s+v*h[i],0)))))};}
function trainFunctionalReplay(w){const rows=w.functionalReplay||[],cycles=[...new Set(rows.map(e=>e.cycle))];if(cycles.length<5||rows.length<20)throw Error('São necessários 20 candidatos em pelo menos 5 ciclos de adaptação');const cut=cycles[Math.floor(cycles.length*.8)],train=rows.filter(e=>e.cycle<cut),test=rows.filter(e=>e.cycle>=cut);return neuralTrain(w,train,test);}
function neuralTrain(w,train,test){
 const valid=a=>Array.isArray(a)&&a.length>=2&&a.length<=5000&&a.every(e=>Array.isArray(e.x)&&e.x.length===8&&e.x.every(v=>numeric(v,0,1))&&(e.y===0||e.y===1));
 if(!valid(train)||!valid(test))throw Error('Amostras inválidas');const n=clone(w.functionalNet||neuralNew(w.seed));if(!neuralValid(n))throw Error('Pesos inválidos');
 const loss=a=>a.reduce((s,e)=>{const p=neuralForward(n,e.x).p;return s-e.y*Math.log(p)-(1-e.y)*Math.log(1-p);},0)/a.length;
 for(let epoch=0;epoch<12;epoch++)for(const e of train){const {h,p}=neuralForward(n,e.x),g=p-e.y,old=n.out.slice();for(let i=0;i<8;i++){const d=g*old[i]*(1-h[i]*h[i]);n.out[i]-=.025*g*h[i];n.bias[i]-=.025*d;for(let j=0;j<8;j++)n.weights[i][j]-=.025*d*e.x[j];}n.b-=.025*g;}
 n.generation++;bounded(n.curve,{generation:n.generation,train:loss(train),test:loss(test)},100);if(!neuralValid(n))throw Error('Treino inválido');w.functionalNet=n;return clone(n.curve[n.curve.length-1]);
}

// Cumulative guarded network: fixed validation cycles are never used for
 // gradient updates. Rejected candidates cannot alter the accepted weights.
function functionalBCELoss(net,rows){if(!neuralValid(net)||!Array.isArray(rows)||!rows.length)throw Error('Amostras ou pesos inválidos');return rows.reduce((sum,e)=>{const p=neuralForward(net,e.x).p;return sum-e.y*Math.log(p)-(1-e.y)*Math.log(1-p);},0)/rows.length;}
function guardedFunctionalTrain(w){
 const rows=restoreReplay(w.functionalReplay||[]),cycles=[...new Set(rows.map(e=>e.cycle))].sort((a,b)=>a-b);
 let g=w.functionalGuard?restoreFunctionalGuard(w.functionalGuard):null;
 if(!g){
  if(cycles.length<5||rows.length<20)throw Error('São necessários 20 candidatos em cinco ciclos para validação fixa');
  const reserved=cycles.slice(Math.floor(cycles.length*.8)),validation=rows.filter(e=>reserved.includes(e.cycle));
  if(validation.length<2||!validation.some(e=>e.y===0)||!validation.some(e=>e.y===1))throw Error('Validação fixa precisa aprovações e reprovações; avance a busca');
  const net=neuralNew(w.seed);
  g={net,reserved,validation,attempts:0,accepted:0,rejected:0,bestLoss:functionalBCELoss(net,validation),history:[]};
 }
 const train=rows.filter(e=>!g.reserved.includes(e.cycle));if(train.length<2)throw Error('Sem treino fora da validação');
 const shadow={seed:w.seed,functionalNet:clone(g.net)},before=g.bestLoss;neuralTrain(shadow,train,g.validation);const candidate=functionalBCELoss(shadow.functionalNet,g.validation),accept=candidate<before-1e-6;
 g.attempts++;if(accept){g.net=shadow.functionalNet;g.bestLoss=candidate;g.accepted++;}else g.rejected++;
 const report={attempt:g.attempts,generation:g.net.generation,before,candidate,accepted:accept,loss:g.bestLoss,train:train.length,validation:g.validation.length};bounded(g.history,report,100);w.functionalGuard=restoreFunctionalGuard(g);return clone(report);
}
function restoreFunctionalGuard(g){
 if(g==null)return null;
 if(!neuralValid(g.net)||!Array.isArray(g.reserved)||g.reserved.length<1||g.reserved.length>200||new Set(g.reserved).size!==g.reserved.length||!g.reserved.every(v=>Number.isSafeInteger(v)&&v>=0)||!Array.isArray(g.validation)||g.validation.length<2||g.validation.length>1000||!['attempts','accepted','rejected'].every(k=>Number.isSafeInteger(g[k])&&g[k]>=0)||g.attempts!==g.accepted+g.rejected||g.net.generation!==g.accepted||!numeric(g.bestLoss,0,100)||!Array.isArray(g.history)||g.history.length>100||!g.history.every(x=>x&&['attempt','generation','train','validation'].every(k=>Number.isSafeInteger(x[k])&&x[k]>=0)&&['before','candidate','loss'].every(k=>numeric(x[k],0,100))&&typeof x.accepted==='boolean'&&x.loss<=x.before&&x.accepted===(x.candidate<x.before-1e-6)&&x.loss===(x.accepted?x.candidate:x.before)))throw Error('Rede cumulativa protegida inválida');
 const validation=restoreReplay(g.validation);if(!validation.every(e=>g.reserved.includes(e.cycle))||!validation.some(e=>e.y===0)||!validation.some(e=>e.y===1)||Math.abs(g.bestLoss-functionalBCELoss(g.net,validation))>1e-8)throw Error('Validação fixa inválida');return clone(g);
}
function world(i,seed){return {name:'CAIN '+String.fromCharCode(65+i),seed,agent:A.state(seed),learning:freshLearning(),mode:'learn',mission:null,reference:null,referenceReview:null,curriculum:null,archive:{},transferLog:[],material:null,materialStats:{trials:0,accepted:0,changed:0},evaluations:[],gravityActions:0,steps:0,mesh:null,mechanics:null,functional:null,adaptation:null,creative:null,functionalNet:null,functionalReplay:[]};}
function create(seed=17,count=4){if(!COUNTS.includes(count))throw Error('Quantidade inválida');return {schema:2,count,worlds:Array.from({length:count},(_,i)=>world(i,(seed+i*2654435761)>>>0||1))};}
function resize(lab,count){if(!COUNTS.includes(count))throw Error('Quantidade inválida');while(lab.worlds.length<count)lab.worlds.push(world(lab.worlds.length,(lab.worlds[0].seed+lab.worlds.length*2654435761)>>>0||1));lab.count=count;return lab;}
function targetAt(kind,x,y,z=0,mask=null){if(kind==='triangle')return y>=-1&&y<=1&&Math.abs(x)<=(1-y)/2;if(kind==='square')return Math.abs(x)<=1&&Math.abs(y)<=1;if(kind==='circle')return x*x+y*y<=1;if(kind==='star')return Math.hypot(x,y)<=.7+.3*Math.cos(5*(Math.atan2(y,x)-Math.PI/2));if(kind==='sphere3d')return x*x+y*y+z*z<=1;if(kind==='cube3d')return Math.max(Math.abs(x),Math.abs(y),Math.abs(z))<=1;if(kind==='silhouette'&&mask&&Math.abs(x)<1&&Math.abs(y)<1)return mask[Math.min(7,Math.floor((1-y)*4))*8+Math.min(7,Math.floor((x+1)*4))]>=.35;return false;}
function makeMission(w,kind,repeat=1){
 if(!MISSIONS.includes(kind)||![1,3,5,10].includes(repeat))throw Error('Missão inválida');
 if(kind==='silhouette'&&(!w.reference||Math.max(...w.reference.mass)<.35))throw Error('Importe uma referência visual válida primeiro.');
 const scale=Math.min(kind.endsWith('3d')?2:3,w.agent.world.x*.7,w.agent.world.y*.7,w.agent.world.z*.7);
 w.mission={kind,repeat,scale,...(kind==='silhouette'?{mask:w.reference.mass.slice()}:{}),start:w.agent.cycle,status:'pending',coverage:0,precision:0,best:0,hold:0,armed:true,lastEvaluated:-1,solutions:[],feedbacks:0};w.agent.episodes=[];w.archive={};return w.mission;
}
function footprint(o,x,y){
 const dx=(x-o.x)/o.r,dy=(y-o.y)/o.r,q=dx*dx+dy*dy;
 if(o.kind==='cube')return Math.abs(dx)<=.707&&Math.abs(dy)<=.707;
 if(o.kind==='pyramid')return dy>=-.65&&dy<=1&&Math.abs(dx)<=(1-dy)*.52;
 if(o.kind==='ring')return q<=1&&q>=.42;
 return q<=1;
}
// Raster/voxel evaluator. Fixed absolute target; no points for shrinking the room.
function measure(s,m,fast=false){
 const is3=volume(m),n=is3?12:(fast?20:N),nz=is3?n:1,span=m.scale*1.4,unit=2*span/n,occ=new Uint8Array(n*n*nz),target=new Uint8Array(occ.length);
 let hit=0,fill=0,required=0,outside=0;
 const pos=i=>-span+(i+.5)*unit;
 for(let z=0;z<nz;z++)for(let y=0;y<n;y++)for(let x=0;x<n;x++){const i=(z*n+y)*n+x;if(targetAt(m.kind,pos(x)/m.scale,pos(y)/m.scale,is3?pos(z)/m.scale:0,m.mask)){target[i]=1;required++;}}
 const bodies=s.objects.filter(o=>is3||Math.abs(o.z)<=o.r+.35);
 for(const o of bodies){
  const lo=v=>Math.max(0,Math.floor((v-o.r+span)/unit)),hi=v=>Math.min(n-1,Math.floor((v+o.r+span)/unit));
  // Approximate actual primitive volume, not the collision envelope.
  for(let z=is3?lo(o.z):0;z<=(is3?hi(o.z):0);z++)for(let y=lo(o.y);y<=hi(o.y);y++)for(let x=lo(o.x);x<=hi(o.x);x++){
   const px=pos(x),py=pos(y),pz=is3?pos(z):0;
   const dz=(pz-o.z)/o.r,dx=(px-o.x)/o.r,dy=(py-o.y)/o.r;
   let inside=footprint(o,px,py);
   if(is3){if(o.kind==='cube')inside=Math.max(Math.abs(dx),Math.abs(dy),Math.abs(dz))<=1/Math.sqrt(3);else if(o.kind==='ring')inside=(Math.hypot(dx,dy)-.65)**2+dz*dz<=.12;else if(o.kind==='pyramid')inside=inside&&Math.abs(dz)<=(1-dy)*.52&&dx*dx+dy*dy+dz*dz<=1;else inside=dx*dx+dy*dy+dz*dz<=1;}
   if(inside)occ[(z*n+y)*n+x]=1;
  }
  // Penalize protrusions; conservative estimate for out-of-window extent.
  const excess=Math.max(0,Math.abs(o.x)+o.r-span,Math.abs(o.y)+o.r-span,is3?Math.abs(o.z)+o.r-span:0);
  if(excess)outside+=Math.min(1,excess/(2*o.r))*(is3?4*Math.PI*o.r**3/(3*unit**3):Math.PI*o.r**2/unit**2);
 }
 for(let i=0;i<occ.length;i++)if(occ[i]){fill++;if(target[i])hit++;}
 const coverage=hit/Math.max(1,required),precision=hit/Math.max(1,fill+outside),score=coverage+precision?2*coverage*precision/(coverage+precision):0;
 const hist=kinds.map(k=>bodies.filter(o=>o.kind===k&&Math.abs(o.x)<=span&&Math.abs(o.y)<=span&&(!is3||Math.abs(o.z)<=span)).length),total=hist.reduce((a,b)=>a+b,0)||1;
 const local=bodies.filter(o=>Math.abs(o.x)<=span&&Math.abs(o.y)<=span&&(!is3||Math.abs(o.z)<=span));
 const signature=[...hist.map(x=>x/total),local.length/96,local.length?local.reduce((a,o)=>a+o.r,0)/local.length/1.2:0];
 return {coverage,precision,score,signature,occ:Array.from(occ),target:Array.from(target),n,nz,span};
}
function distanceSignature(a,b){return a.reduce((sum,v,i)=>sum+Math.abs(v-(b[i]||0)),0);}
function missionPolicy(w){
 const m=w.mission;
 const score=s=>{
  const q=measure(s,m);
  if(!m.armed)return 1-q.score;
  const novelty=m.solutions.length?Math.min(...m.solutions.map(p=>distanceSignature(q.signature,p.signature))):1;
  return q.coverage*.65+q.score*.35-.85*Math.max(0,.8-q.precision)+(m.solutions.length?Math.min(.5,novelty)*.22:0);
 };
 let cacheState=null,cache=null;
 function propose(s,rnd,fallback){
  if(cacheState!==s){cacheState=s;cache=measure(s,m,true);}
  const q=cache,missing=[];for(let i=0;i<q.target.length;i++)if(q.target[i]&&!q.occ[i])missing.push(i);
  if(!m.armed)return fallback();
  const outside=s.objects.filter(o=>Math.abs(o.x)>m.scale*1.05||Math.abs(o.y)>m.scale*1.05||(volume(m)&&Math.abs(o.z)>m.scale*1.05)||(!volume(m)&&Math.abs(o.z)>o.r+.35));
  if(outside.length&&rnd()<.3)return {op:'erase',id:outside[Math.floor(rnd()*outside.length)].id};
  if(rnd()<.16||!missing.length)return fallback();
  const cell=missing[Math.floor(rnd()*missing.length)],x=cell%q.n,y=Math.floor(cell/q.n)%q.n,z=Math.floor(cell/(q.n*q.n)),unit=2*q.span/q.n,pos=i=>-q.span+(i+rnd())*unit;
  const radius=.30+.65*rnd(),o={kind:kinds[Math.floor(rnd()*kinds.length)],r:radius,x:pos(x),y:pos(y),z:volume(m)?pos(z):(rnd()-.5)*Math.min(1.6,radius*2+.65),hue:rnd()*360};
  if(rnd()<.22&&s.objects.length){const a=s.objects[Math.floor(rnd()*s.objects.length)],field=['x','y','z'][Math.floor(rnd()*3)];return {op:'edit',id:a.id,field,delta:Math.max(-1,Math.min(1,o[field]-a[field]))};}
  return {op:'new',object:o};
 }
 return {score,propose};
}
function missionReference(s,m){
 const mass=[];for(let y=0;y<8;y++)for(let x=0;x<8;x++){let n=0;for(let j=0;j<4;j++)for(let i=0;i<4;i++){
  const px=((x+(i+.5)/4)/4-1)*s.world.x,py=(1-(y+(j+.5)/4)/4)*s.world.y;
  if(targetAt(m.kind,px/m.scale,py/m.scale,0,m.mask))n++;
 }mass.push(n/16);}
 return {mass,hues:Array(64).fill(-1)};
}
function evaluate(w){
 const m=w.mission;if(!m||m.status==='complete'||m.lastEvaluated===w.agent.cycle)return null;
 if(m.lastEvaluated!==w.agent.cycle-1)m.hold=0;m.lastEvaluated=w.agent.cycle;
 const q=measure(w.agent,m);m.coverage=q.coverage;m.precision=q.precision;m.best=Math.max(m.best,q.score);
 if(!m.armed&&(q.coverage<.55||q.precision<.55)){m.armed=true;m.hold=0;w.agent.episodes=[];}
 const qualifies=q.coverage>=(volume(m)?.45:.75)&&q.precision>=.8&&A.check(w.agent);
 m.hold=qualifies?m.hold+1:0;
 if(m.armed&&m.hold>=3){
  const different=m.solutions.every(p=>distanceSignature(q.signature,p.signature)>=.5);
  if(different){m.solutions.push({cycle:w.agent.cycle,coverage:q.coverage,precision:q.precision,signature:q.signature,objects:clone(w.agent.objects),room:clone(w.agent.world)});m.armed=false;w.agent.episodes=[];if(w.mode==='learn'){m.feedbacks++;A.feedback(w.agent,1);}
   w.evaluations.push({cycle:w.agent.cycle,mission:m.kind,reward:w.mode==='learn'?1:0,coverage:q.coverage,precision:q.precision,solution:m.solutions.length});if(w.evaluations.length>100)w.evaluations.shift();
   if(m.solutions.length>=m.repeat)m.status='complete';
  }
 }
 return q;
}
function remember(w){
 const v=A.observe(w.agent),bin=[Math.min(3,Math.floor(v[0]*4)),Math.min(3,Math.floor(v[2]*4)),Math.min(3,Math.floor(v[3]*4))].join(':');
 const score=w.mission?measure(w.agent,w.mission).score:w.reference?A.visualScore(w.agent,w.reference):null;
 if(score!==null&&w.archive[bin]&&w.archive[bin].score!==null&&w.archive[bin].score>=score)return;
 if(score===null&&w.archive[bin])return;
 w.archive[bin]={cycle:w.agent.cycle,score,context:w.mission?'mission:'+w.mission.kind:w.reference?'reference':'free',objects:clone(w.agent.objects),room:clone(w.agent.world),vector:v};
}
function setReference(w,ref){if(!A.validVisual(ref))throw Error('Referência inválida');w.reference=clone(ref);w.referenceReview={score:0,best:0,hold:0,validated:false,feedbacks:0};w.archive={};w.agent.episodes=[];}
function reviewReference(w){
 if(!w.reference||w.mission?.status==='pending')return;
 const v=w.referenceReview||(w.referenceReview={score:0,best:0,hold:0,validated:false,feedbacks:0});
 v.score=A.visualScore(w.agent,w.reference);v.best=Math.max(v.best,v.score);v.hold=v.score>=.7&&w.agent.objects.length>=5&&A.check(w.agent)?v.hold+1:0;
 if(!v.validated&&v.hold>=3){v.validated=true;if(w.mode==='learn'){A.feedback(w.agent,1);v.feedbacks++;}w.evaluations.push({cycle:w.agent.cycle,reference:true,reward:w.mode==='learn'?1:0,score:v.score});if(w.evaluations.length>100)w.evaluations.shift();}
}
// Image matter: a separate, non-solid collage layer bound to existing bodies.
// Every tile preserves real sampled RGBA pixels from its source. The core
// still owns all solid geometry and collision rules.
function setMaterial(w,rgba){
 if(!rgba||rgba.length!==1024||!Array.from(rgba).every(v=>Number.isInteger(v)&&v>=0&&v<=255))throw Error('Material inválido');
 w.material={pixels:Array.from(rgba),bindings:{},revision:0};w.materialStats={trials:0,accepted:0,changed:0};
}
function materialTrial(w){
 const m=w.material,s=w.agent;if(!m||!s.objects.length||w.mode!=='learn')return;
 const rand=()=>{let x=s.seed|0;x^=x<<13;x^=x>>>17;x^=x<<5;s.seed=x>>>0||1;return s.seed/4294967296;};
 for(const id of Object.keys(m.bindings))if(!s.objects.some(o=>String(o.id)===id))delete m.bindings[id];
 const o=s.objects[Math.floor(rand()*s.objects.length)],old=m.bindings[o.id],tile=Math.floor(rand()*16),turn=Math.floor(rand()*4);
 const cost=(id,t)=>{let h=0,sat=0;const x=(t%4)*4,y=Math.floor(t/4)*4;for(let j=0;j<4;j++)for(let i=0;i<4;i++){const k=((y+j)*16+x+i)*4,r=m.pixels[k],g=m.pixels[k+1],b=m.pixels[k+2];h+=(r-b)/255;sat+=(Math.max(r,g,b)-Math.min(r,g,b))/255;}
 const body=s.objects.find(q=>q.id===id);const warmth=Math.cos(body.hue*Math.PI/180);const uses=Object.values(m.bindings).filter(b=>b.tile===t).length;return .6*(1-Math.abs(h/16-warmth)/2)+.25*sat/16-.04*uses;};
 w.materialStats.trials++;
 // Stochastic local evaluation. Rotations remain exploratory; do not claim
 // they improve the metric (the metric is invariant to rotation).
 if(!old||cost(o.id,tile)>cost(o.id,old.tile)+.015||rand()<.08){
  m.bindings[o.id]={tile,turn};m.revision++;w.materialStats.accepted++;if(!old||old.tile!==tile||old.turn!==turn)w.materialStats.changed++;
 }
}
function startCurriculum(w){w.curriculum={index:0,completed:[],order:['triangle','square','circle','star','sphere3d','cube3d'],finished:false};makeMission(w,w.curriculum.order[0],1);}
function advanceCurriculum(w){const c=w.curriculum;if(!c||c.finished||w.mission?.status!=='complete')return;c.completed.push({kind:w.mission.kind,cycle:w.agent.cycle,solutions:clone(w.mission.solutions)});c.index++;if(c.index>=c.order.length){c.finished=true;return;}makeMission(w,c.order[c.index],1);}
function tick(w){
 const s=w.agent;s.visualPlane=!!(w.mission?.status==='pending');s.visualRef=s.visualPlane?missionReference(s,w.mission):w.reference;
 const learn=w.learning,before=A.observe(s),context=s.visualPlane?'mission:'+w.mission.kind:w.reference?'reference':'free';
 let policy=w.mode==='learn'&&s.visualPlane?neuralProposal(w,missionPolicy(w)):null;
 if(w.mode==='learn'&&!s.visualPlane&&!w.reference&&learn.strategy==='balanced'){if(!learn.novelty.length)learn.novelty=[descriptor(s)];policy={score:q=>noveltyScore(q,learn.novelty),propose:(q,r,f)=>f()};}
 const predictor=w.mode==='learn'&&context==='free'&&learn.contextActive?(a,v,base)=>predictContext(learn.contextActive,a,v,base):null;
 const row=A.tick(s,w.mode,policy,predictor),actions=row.action.op==='skill'?row.action.steps:[row.action];
 if(w.mode==='learn'){bounded(learn.experience,{cycle:s.cycle,context,action:row.key,ok:row.ok,before,after:A.observe(s)},128);if(row.skill&&learn.importedIds.includes(row.skill.id))learn.importedUses++;if(!s.visualPlane&&!w.reference&&s.cycle%10===1)bounded(learn.novelty,descriptor(s),40);}
 w.steps+=actions.length;w.gravityActions+=actions.filter(a=>a.op==='world'&&a.field==='gravity').length;
 evaluate(w);reviewReference(w);if(w.material){for(const id of Object.keys(w.material.bindings))if(!s.objects.some(o=>String(o.id)===id))delete w.material.bindings[id];if(s.cycle%3===0)materialTrial(w);}
 const meshEvent=w.mesh?.enabled&&!s.visualPlane&&!w.reference?meshTick(w.mesh,s.cycle,w.mode==='learn'):null;
 const mechanical=w.mechanics?.enabled&&!s.visualPlane&&!w.reference?mechanicsTick(w):null;
 const functional=mechanical&&w.functional?.enabled&&w.mode==='learn'&&s.cycle%50===0?functionalTest(w):null;
 const adaptation=mechanical&&w.mesh&&w.functional?.enabled&&w.functional.library.length&&w.adaptation?.enabled&&w.mode==='learn'&&s.cycle%100===0?adaptFunctions(w):null;
 const discovery=autoDiscoveryTick(w),fragment=autoFragmentTick(w);
 if(s.cycle%25===0)remember(w);advanceCurriculum(w);return meshEvent||mechanical||functional||adaptation||discovery||fragment?{...row,...(meshEvent?{mesh:meshEvent}:{}),...(mechanical?{mechanical}: {}),...(functional?{functional}:{}),...(adaptation?{adaptation}:{}),...(discovery?{discovery}:{}),...(fragment?{fragment}:{})}:row;
}
function report(w){return {name:w.name,seed:w.seed,mode:w.mode,cycles:w.agent.cycle,steps:w.steps,gravityActions:w.gravityActions,gravityRate:w.steps?w.gravityActions/w.steps:0,objects:w.agent.objects.length,accepted:w.agent.stats.accepted,blocked:w.agent.stats.blocked,goalHits:w.agent.stats.goalHits,skills:clone(w.agent.skillStats),referenceScore:w.reference&&!w.agent.visualPlane?A.visualScore(w.agent,w.reference):null,referenceReview:clone(w.referenceReview||null),referenceProvenance:clone(w.referenceProvenance||null),mission:clone(w.mission),curriculum:clone(w.curriculum||null),transferLog:clone(w.transferLog||[]),learning:{contextCandidate:clone(w.learning.contextCandidate?.report||null),contextActive:clone(w.learning.contextActive?.report||null),strategy:w.learning.strategy,pack:clone(w.learning.pack),neuralEnabled:w.learning.neuralEnabled,importedUses:w.learning.importedUses,experience:clone(w.learning.experience),transferTrials:w.learning.transferTrials,transferAccepted:w.learning.transferAccepted,observers:clone(w.learning.observers),observationLog:clone(w.learning.observationLog),quarantine:clone(w.learning.quarantine)},materialStats:clone(w.materialStats||null),materialBindings:w.material?Object.keys(w.material.bindings).length:0,evaluations:clone(w.evaluations),archive:clone(w.archive),mesh:clone(w.mesh),mechanics:clone(w.mechanics),functional:clone(w.functional),adaptation:clone(w.adaptation),creative:clone(w.creative),functionalNet:clone(w.functionalNet),functionalReplay:clone(w.functionalReplay),functionalSearch:clone(w.functionalSearch||null),functionalCombination:clone(w.functionalCombination||null),functionalParent:clone(w.functionalParent||null),functionalAutomation:clone(w.functionalAutomation||null),functionalGuard:clone(w.functionalGuard||null),fragmentSearch:clone(w.fragmentSearch||null),fragmentAutomation:clone(w.fragmentAutomation||null),functionalEvolution:clone(w.functionalEvolution||null),functionalPolicy:clone(w.functionalPolicy||null)};}
function restore(lab){
 if(!lab||lab.schema!==2||!COUNTS.includes(lab.count)||!Array.isArray(lab.worlds)||lab.worlds.length<lab.count||lab.worlds.length>LIMIT)throw Error('Laboratório inválido');
 return {schema:2,count:lab.count,worlds:lab.worlds.map((w,index)=>{
  if(typeof w.name!=='string'||!w.name.length||w.name.length>60||!['learn','random'].includes(w.mode)||!Number.isSafeInteger(w.seed)||!Number.isSafeInteger(w.steps)||w.steps<0||!Number.isSafeInteger(w.gravityActions)||w.gravityActions<0||w.gravityActions>w.steps)throw Error('Mundo inválido');
  if(w.reference&&!A.validVisual(w.reference))throw Error('Referência inválida');
  const agent=A.restore(w.agent);
  if(w.mission&&(!MISSIONS.includes(w.mission.kind)||![1,3,5,10].includes(w.mission.repeat)||!Number.isFinite(w.mission.scale)||w.mission.scale<=0||w.mission.scale>3||!Array.isArray(w.mission.solutions)||w.mission.solutions.length>w.mission.repeat||!['pending','complete'].includes(w.mission.status)))throw Error('Missão inválida');
  if(!w.archive||typeof w.archive!=='object'||Object.keys(w.archive).length>64||!Array.isArray(w.evaluations)||w.evaluations.length>100)throw Error('Histórico inválido');
  if(w.material&&(!Array.isArray(w.material.pixels)||w.material.pixels.length!==1024||!w.material.pixels.every(v=>Number.isInteger(v)&&v>=0&&v<=255)||!w.material.bindings||Object.keys(w.material.bindings).length>A.MAX||!Object.values(w.material.bindings).every(v=>v&&Number.isInteger(v.tile)&&v.tile>=0&&v.tile<16&&Number.isInteger(v.turn)&&v.turn>=0&&v.turn<4)))throw Error('Material inválido');
  const learning=validateLearning(w.learning);if(learning.observers.some(i=>i>=lab.worlds.length||i===index))throw Error('Professor inexistente');
  return {...clone(w),learning,material:w.material||null,materialStats:w.materialStats||{trials:0,accepted:0,changed:0},referenceReview:w.referenceReview||null,curriculum:w.curriculum||null,transferLog:w.transferLog||[],agent,mesh:restoreMesh(w.mesh),mechanics:restoreMechanics(w.mechanics),functional:restoreFunctional(w.functional),adaptation:restoreAdaptation(w.adaptation),creative:restoreCreative(w.creative),functionalReplay:restoreReplay(w.functionalReplay),...(w.functionalSearch!==undefined?{functionalSearch:restoreSearchSummary(w.functionalSearch)}:{}),...(w.functionalCombination!==undefined?{functionalCombination:restoreCombinationSummary(w.functionalCombination)}:{}),...(w.functionalParent!==undefined?{functionalParent:restoreParentSummary(w.functionalParent)}:{}),...(w.functionalAutomation!==undefined?{functionalAutomation:restoreAutomation(w.functionalAutomation)}:{}),...(w.functionalGuard!==undefined?{functionalGuard:restoreFunctionalGuard(w.functionalGuard)}:{}),...(w.fragmentSearch!==undefined?{fragmentSearch:restoreFragmentSummary(w.fragmentSearch)}:{}),...(w.fragmentAutomation!==undefined?{fragmentAutomation:restoreAutomation(w.fragmentAutomation)}:{}),...(w.functionalEvolution!==undefined?{functionalEvolution:restoreEvolutionSummary(w.functionalEvolution)}:{}),...(w.functionalPolicy!==undefined?{functionalPolicy:restorePolicySummary(w.functionalPolicy)}:{}),functionalNet:w.functionalNet==null?null:neuralValid(w.functionalNet)?clone(w.functionalNet):(()=>{throw Error('Rede funcional inválida');})()};
 })};
}
const api={create,resize,bootstrapFunctional,donorEvidenceMatches,compareCombination,discoverFunctional,discoverGuidedFunctional,discoverSupportFragments,autoFragmentEnable,evolveChildTrials,evolveAutonomousChild,selectAutonomousPair,compareAutonomousPair,combineAutonomous,composeAutonomousParents,compareParentPreserved,compareIndependentReceiver,autoDiscoveryEnable,creativeObservation,creativeReference,neuralFeatures,neuralTrain,trainFunctionalReplay,guardedFunctionalTrain,functionalBCELoss,neuralNew,neuralForward,adaptationEnable,adaptFunctions,functionalEnable,functionalAssay,functionalTest,functionalReuse,mechanicsEnable,captureMechanics,rigOK,mechStep,mechApply,mechMetrics,meshEnable,meshApply,meshOBJ,geometryOK,meshDescriptor,fitContext,activateContext,predictContext,trainContext,initialPack,validatePack,importKnowledge,exportKnowledge,setStrategy,setNeural,examineTransfer,setObservers,observeTeachers,admitTransfers,descriptor,makeMission,startCurriculum,setMaterial,measure,missionReference,evaluate,tick,setReference,report,restore,targetAt,MISSIONS,COUNTS,LIMIT};if(typeof module!=='undefined')module.exports=api;else root.CainLab=api;
})(globalThis);
