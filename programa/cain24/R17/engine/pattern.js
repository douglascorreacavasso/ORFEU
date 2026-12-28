// CAIN R14 · comparação visual de formas, sem interpretação do conteúdo.
(function(root,factory){
 if(typeof module==='object'&&module.exports)module.exports=factory();
 else root.Cain14=factory()
})(globalThis,function(){
const N=10,L=N*N+1;
function feature(a,w,h,slant=0){
 let minx=Infinity,maxx=-Infinity,miny=h,maxy=-1,sum=0;
 for(let i=0;i<a.length;i++)if(a[i]>=48){
 const y=Math.floor(i/w),x=i%w+slant*y;minx=Math.min(x,minx);maxx=Math.max(x,maxx);miny=Math.min(y,miny);maxy=Math.max(y,maxy);sum++
 }
 if(sum<3||maxx<minx)throw Error('Sem traço suficiente para comparar.');
 const dx=maxx-minx+1,dy=maxy-miny+1,b=new Float64Array(L);
 for(let i=0;i<a.length;i++)if(a[i]>=48){
 const v=Math.floor(i/w),x=(i%w+slant*v-minx+.5)*(N-1)/dx,y=(v-miny+.5)*(N-1)/dy,u=Math.floor(x),z=Math.floor(y);
 for(let j=0;j<2;j++)for(let k=0;k<2;k++)b[(z+k)*N+u+j]+=a[i]*(1-Math.abs(x-u-j))*(1-Math.abs(y-z-k))
 }
 const norm=Math.sqrt(b.reduce((s,v)=>s+v*v,0));
 const result=Uint8Array.from(b,x=>Math.round(255*x/norm));
 result[L-1]=Math.round(255*dx/(dx+dy));return result
}
function distance(a,b,off=0){
 let s=0;for(let j=0;j<L-1;j++){const d=a[j]-b[off+j];s+=d*d}
 return (s*.5+.82*(a[L-1]-b[off+L-1])**2)/65025
}
function catalog(data){
 const bytes=Uint8Array.from(atob(data.features),c=>c.charCodeAt(0));
 if(bytes.length!==data.chars.length*L)throw Error('Catálogo inconsistente');
 const indices=new Map(data.chars.map(([x],i)=>[x,i]));
 function match(a,w,h,{flex=true,scope='',prototypes=[]}={}){
 const v=feature(a,w,h),alts=flex?[v,feature(a,w,h,-.19),feature(a,w,h,.19)]:[v];
 const list=[];
 for(let i=0;i<data.chars.length;i++){
 const [x,script,group]=data.chars[i],langs=data.groups[group];
 if(scope&&scope!==script)continue;
 let cost=distance(v,bytes,i*L),mode=0;
 if(flex&&cost<.8)for(let k=1;k<3;k++){
 const d=distance(alts[k],bytes,i*L)+.024;
 if(d<cost){mode=k;cost=d}
 }
 list.push({x,script,langs,mode,cost})
 }
 for(const p of prototypes)if(indices.has(p.x)&&p.v?.length===L){
 const row=list.find(t=>t.x===p.x);
 if(row){const q=distance(v,p.v)+.002;if(q<row.cost){row.cost=q;row.mode=3}}
 }
 list.sort((a,b)=>a.cost-b.cost);
 if(!list.length)throw Error('Nenhuma referência nesse filtro');
 const top=list.slice(0,8).map(t=>({...t,score:Math.max(0,1-t.cost)}));
 return {v:Array.from(v),top,weak:top[0].score<.62,tied:top[0].cost+.035>=(top[1]?.cost??1)}
 }
 return {match,indices}
}
// Adaptação F1 SUTIL/MCRF. Apenas as classes visuais de traços são analisadas.
function repetition(labels){
 const unique=[...new Set(labels)].sort(),s=labels.map(t=>unique.indexOf(t)),n=s.length;
 if(n<12||unique.length>12)return {note:'F1 requer pelo menos 12 amostras e até 12 classes visuais.',rows:[]};
 const mean=s.reduce((a,b)=>a+b,0)/n,v=s.map(x=>x-mean),den=v.reduce((z,x)=>z+x*x,0);
 const ac=den?v.slice(1).reduce((z,x,i)=>z+x*v[i],0)/den:0;
 if(Math.abs(ac)>.2)return {note:'F1 suspenso por dependência entre vizinhos.',rows:[]};
 const rows=[];let state=131413;
 for(const k of [3,4,5]){
 if(n<4*k)continue;
 function maximum(a){
 let best=0,seq=[],code=Infinity;const counts=new Map();
 for(let i=0;i+k<=n;i++){
 const b=a.slice(i,i+k);if(b.every(t=>t===b[0]))continue;
 const key=b.reduceRight((acc,x)=>acc*unique.length+x,0),m=(counts.get(key)||0)+1;counts.set(key,m);if(m>best||m===best&&key<code){best=m;seq=b;code=key}
 }
 return {best,seq}
 }
 const hit=maximum(s);if(hit.best<3)continue;
 let ge=0;
 for(let t=0;t<199;t++){
 const z=s.slice();for(let i=n-1;i>0;i--){state=(Math.imul(1664525,state)+1013904223)>>>0;const j=Math.floor(state/4294967296*(i+1));[z[i],z[j]]=[z[j],z[i]]}
 if(maximum(z).best>=hit.best)ge++
 }
 rows.push({k,pattern:hit.seq.map(i=>unique[i]),count:hit.best,p:(ge+1)/200})
 }
 return {note:rows.length?'199 embaralhamentos por tamanho. Resultado exploratório.':'Nenhuma sequência não constante atingiu três repetições.',rows}
}
function aggregate(results){
 const groups=[],classes=[],scripts=new Map(),langs=new Map();
 for(const r of results){
 let idx=groups.findIndex(t=>distance(t.v,r.v)<.09);
 if(idx<0){idx=groups.length;groups.push(r)}
 classes.push('G'+String(idx+1).padStart(2,'0'))
 }
 for(const r of groups){
 if(r.weak)continue;
 const seen=new Set(),seenL=new Set();
 for(const t of r.top){
 if(t.cost>r.top[0].cost+.06)continue;
 if(!seen.has(t.script)){seen.add(t.script);scripts.set(t.script,(scripts.get(t.script)||0)+1)}
 for(const l of t.langs)if(!seenL.has(l)){seenL.add(l);langs.set(l,(langs.get(l)||0)+1)}
 }
 }
 const rank=m=>[...m].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],'pt'));
 return {classes,distinct:groups.length,scripts:rank(scripts),languages:rank(langs),f1:repetition(classes)}
}
function edgesMask(edges){
 const w=64,a=new Uint8Array(w*w);
 const mx=Math.max(...edges.flat().map(p=>Math.max(...p))),s=52/mx;
 for(const [[x,y],[u,v]] of edges)for(let i=0;i<=100;i++){
 const X=Math.round(5+s*(x+(u-x)*i/100)),Y=Math.round(5+s*(y+(v-y)*i/100));
 for(let dx=-2;dx<=2;dx++)for(let dy=-2;dy<=2;dy++)if(dx*dx+dy*dy<=5)a[(Y+dy)*w+X+dx]=255
 }
 return a
}
return {feature,distance,catalog,repetition,aggregate,edgesMask,L}
});
