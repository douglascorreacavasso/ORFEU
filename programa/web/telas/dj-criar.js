/* DJ: monta versões de remix a partir das partes medidas em cada música. Tudo em batidas; a pessoa muda o que quiser no editor. */
(()=>{'use strict';
const sorteio=s=>()=>{s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const id=p=>p+Math.random().toString(36).slice(2,9);
const ESTILOS={Livre:null,House:[120,128],Techno:[126,138],'Drum and bass':[168,176],'Hip-hop':[84,98],Funk:[128,136],'Lo-fi':[70,86]};
const DURACOES={'Automática':0,'1:30':90,'2:30':150,'3:30':210,'5:00':300,'8:00':480};
const FX=()=>[{tipo:'filtro',on:false,p:{modo:'agudo',hz:2400,q:1}},{tipo:'eco',on:false,p:{tempo:'1/4',retorno:.35,corte:6000,envio:.3}},{tipo:'reverb',on:false,p:{tam:.4,mistura:.25}}];
const PARTES={mix:'Música',vocals:'Vocal',base:'Base',drums:'Bateria',bass:'Baixo',guitar:'Guitarra',piano:'Piano',other:'Outros'};
const novaPista=(fonte,parte,db=0,mais={})=>({id:id('p'),fonte,parte,nome:fonte?`${fonte} ${PARTES[parte]}`:'Sons',db,pan:0,mudo:false,solo:false,fx:FX(),auto:{},...mais});
const novaVersao=(nome,descr,bpm)=>({id:id('v'),nome,descr,bpm,sync:true,manter:true,fav:false,tons:{},pistas:[],clips:[],passagens:[],marcas:[],master:{db:-3,limitar:true,teto:-1}});
const curvasPassagem=(tipo='graves')=>{const l=(a,b,on=true)=>({on,a,b}),x=()=>l([[0,1],[.28,.77],[.5,.5],[.74,.23],[1,0]],[[0,0],[.28,.23],[.5,.5],[.74,.8],[1,1]]);
  return {volume:tipo==='corte'?l([[0,1],[.97,1],[1,0]],[[0,0],[.94,0],[1,1]]):tipo==='volume'?x():l([[0,1],[.6,1],[1,0]],[[0,0],[.4,1],[1,1]]),graves:{...x(),on:tipo==='graves'||tipo==='longa'},medios:{...x(),on:tipo==='longa'},agudos:{...x(),on:false},filtro:l([[0,1],[1,.15]],[[0,1],[1,1]],tipo==='filtro')}};
const TIPOS_PASSAGEM={graves:'Troca de graves',volume:'Volume cruzado',longa:'Mistura longa',filtro:'Filtro fechando',corte:'Corte na batida'};
/* números vizinhos na roda combinam; procura a menor mudança de tom que aproxima as duas músicas */
const roda=c=>c&&[parseInt(c),c.at(-1)];
function combina(a,b){a=roda(a);b=roda(b);if(!a||!b)return true;const d=Math.min((a[0]-b[0]+12)%12,(b[0]-a[0]+12)%12);return a[1]===b[1]?d<=1:d===0}
const subir=(c,n)=>{const r=roda(c);return r&&((r[0]-1+7*n)%12+12)%12+1+r[1]};
const acertoDeTom=(a,b)=>[0,1,-1,2,-2,3,-3].find(n=>combina(a,subir(b,n)))??0;

const batidas=f=>Math.max(4,Math.floor((f.dur-f.an.zero)/(60/f.an.bpm)));
function partes(f){const t=batidas(f),l=f.an.partes.map((p,i,v)=>({...p,fim:Math.min(t,v[i+1]?.batida??t)})).filter(p=>p.fim-p.batida>=4);return l.length?l:[{nome:'Verso',batida:0,fim:t,energia:0}]}
const melhor=(l,nomes)=>{for(const n of nomes){const q=l.filter(p=>p.nome===n);if(q.length)return q.reduce((a,b)=>(b.fim-b.batida)*(1+(b.energia||0)*.02)>(a.fim-a.batida)*(1+(a.energia||0)*.02)?b:a)}return l[Math.floor(l.length/2)]};

function bpmAlvo(fs,estilo){let b=fs[0].an.bpm;const f=ESTILOS[estilo];if(f){const c=[b,b*2,b/2].map(x=>Math.max(f[0],Math.min(f[1],x))/x<1.12&&Math.max(f[0],Math.min(f[1],x))/x>.88?[Math.max(f[0],Math.min(f[1],x)),Math.abs(Math.log(Math.max(f[0],Math.min(f[1],x))/x))]:null).filter(Boolean).sort((p,q)=>p[1]-q[1]);if(c.length)b=c[0][0]}return Math.round(b*10)/10}
/* música com metade ou o dobro do andamento entra certa, sem esticar demais */
const velocidade=(f,bpm)=>{let v=bpm/f.an.bpm;while(v>1.45)v/=2;while(v<.69)v*=2;return v};

const NOMES={
  misturar:[['Encontro suave','Vocais alternados sobre uma batida contínua'],['Pulso quebrado','Refrão de A em loop sobre a bateria de B'],['Crescendo','Entrada gradual com ecos e pausas'],['Troca de lugar','B abre, A responde e as duas se encontram no refrão'],['Corte e volta','Pedaços curtos das duas, sempre na batida']],
  uma:[['Versão estendida','Entrada longa, refrão dobrado e saída limpa'],['Refrão em pedaços','Recortes curtos do refrão, sempre na batida'],['Onda lenta','Filtro abrindo aos poucos até o refrão'],['De trás para a frente','Partes em outra ordem, com viradas invertidas'],['Só o essencial','As partes fortes, sem espera']],
  sequencia:[['Passagem longa','Uma música entra enquanto a outra sai devagar'],['Troca de graves','O grave muda de dono no meio da passagem'],['Corte na batida','Troca seca no começo do compasso'],['Filtro e eco','A anterior se fecha e deixa um eco'],['Direto ao refrão','Só as partes fortes de cada música']]};

function criarVersao(S,qual,semente){
  const fs=S.fontes.filter(f=>f.usar&&f.an),r=sorteio(semente),o=S.opcoes,lib=S.liberdade,modo=fs.length<2?'uma':S.modo,[nome,descr]=NOMES[modo][qual%5];if(!fs.length)throw Error('Escolha pelo menos uma música.');
  const bpm=bpmAlvo(fs,S.estilo),v=novaVersao(nome,descr,bpm),A=fs[0],B=fs[1]||A,spb=60/bpm;
  const alvo=S.estilo&&DURACOES[S.duracao]?DURACOES[S.duracao]:[250,204,306,230,190][qual%5];let N=Math.max(4,Math.round(alvo/spb/16));
  for(const f of fs.slice(1)){const n=acertoDeTom(A.an.tom?.camelot,f.an.tom?.camelot);if(n&&o.suaves)v.tons[f.id]=n}
  const pistas=new Map(),pista=(f,parte,db)=>{const k=(f?.id||'')+parte;if(!pistas.has(k)){const p=novaPista(f?.id||'',f?parte:'sons',db??0);pistas.set(k,p)}return pistas.get(k)};
  const de=(f,papel)=>f.pistas?papel:'mix',por=(p,f,parte,ini,rec,dur,mais={})=>{const t=batidas(f);let q=rec;if(q+dur>t)q=Math.max(0,Math.floor((t-dur)/4)*4);const d=Math.min(dur,t-q);if(d<=0)return null;const c={id:id('c'),pista:p.id,fonte:f.id,parte,ini,rec:q,dur:d,rep:1,db:0,...mais};v.clips.push(c);return c};
  const som=(n,b,db=0)=>{const p=pista(null,'sons',-8),x=window.OFDJ.sons[n];if(!x||!o.efeitos)return;const d=x.duracao/spb,ini=n==='subida'?b-d:b;if(ini<0)return;v.clips.push({id:id('c'),pista:p.id,fonte:'',parte:'',som:n,ini,rec:0,dur:d,rep:1,db})};
  const curva=(p,par,pts)=>{const a=p.auto[par]??={pts:[],modo:'suave'};for(const x of pts)if(!a.pts.some(y=>Math.abs(y[0]-x[0])<.01))a.pts.push(x);a.pts.sort((x,y)=>x[0]-y[0])};
  const eco=(p,b)=>{if(o.efeitos)curva(p,'eco',[[Math.max(0,b-3),0],[b-1,.55],[b+.5,0]])};
  /* fundo contínuo: percorre as partes cheias da música sem sair do compasso */
  const fundo=(p,f,parte,a,z,comeco)=>{const t=batidas(f);let q=comeco??0;for(let b=a;b<z;){const d=Math.min(z-b,32,Math.max(4,t-q));por(p,f,parte,b,q,d);b+=d;q+=d;if(q+4>t)q=melhor(partes(f),['Refrão','Verso']).batida}};
  const picar=(p,f,parte,ini,rec,dur)=>{/* recortes: batidas repetidas, invertidas ou trocadas de lugar, conforme a liberdade */
    if(!o.recortes&&!o.repeticoes){por(p,f,parte,ini,rec,dur);return}let b=0;while(b<dur){const x=r();if(o.repeticoes&&x<.12+lib*.3&&b+4<=dur){const m=[2,1,.5][Math.floor(r()*(1+2*lib))]??2;por(p,f,parte,ini+b,rec+b,m,{rep:4/m});b+=4}
      else if(o.recortes&&x>1-lib*.22&&b+4<=dur){por(p,f,parte,ini+b,rec+b,2);por(p,f,parte,ini+b+2,rec+b,2,r()<lib*.6?{inv:true}:{});b+=4}else{const d=Math.min(dur-b,x<.5?8:4);por(p,f,parte,ini+b,rec+b,d);b+=d}}};
  const marca=(n,b)=>v.marcas.push({nome:n,b});

  if(modo==='sequencia'){
    const passa=[32,16,4,16,8][qual%5],tipo=['longa','graves','corte','filtro','graves'][qual%5],P=fs.map(f=>pista(f,'mix',0));let b=0;const limite=DURACOES[S.duracao]?DURACOES[S.duracao]/spb/fs.length:0;
    fs.forEach((f,i)=>{const t=batidas(f),ps=partes(f),forte=melhor(ps,['Refrão','Verso']);let a=qual%5===4&&i?Math.max(0,forte.batida-8):0,d=t-a;d=Math.floor(d/4)*4;if(qual%5===4)d=Math.min(d,forte.fim-a+16);if(limite)d=Math.min(d,Math.max(passa*2+16,Math.round(limite/4)*4));
      const ini=i?b-passa:0;por(P[i],f,'mix',ini,a,d);marca(f.nome.slice(0,28),ini);if(i){v.passagens.push({id:id('t'),de:fs[i-1].id,para:f.id,ini,fim:b,tipo,curvas:curvasPassagem(o.suaves?tipo:'corte')});if(tipo==='filtro')eco(P[i-1],b);if(r()<lib)som(tipo==='corte'?'estalo':'subida',b,-4);if(r()<lib)som('impacto',b,-3)}b=ini+d});
  }else if(modo==='uma'){
    const f=A,ps=partes(f),R=melhor(ps,['Refrão','Verso']),Ve=melhor(ps,['Verso','Ponte','Intro']),I=ps[0],Q=melhor(ps,['Quebra','Ponte','Intro']),F=ps.at(-1),inteira=pista(f,de(f,'base'),0),voz=f.pistas?pista(f,'vocals',0):null;
    const toca=(b,q,d,jeito)=>{const rec=q.batida+(jeito==='fim'?Math.max(0,q.fim-q.batida-d):0);if(jeito==='picado'){if(voz){fundo(inteira,f,'base',b,b+d,rec);picar(voz,f,'vocals',b,rec,d)}else picar(inteira,f,'mix',b,rec,d)}else for(const [p,x] of voz?[[inteira,'base'],[voz,'vocals']]:[[inteira,'mix']])for(let k=0;k<d;){const cabe=Math.min(d-k,Math.max(4,q.fim-rec));por(p,f,x,b+k,rec,cabe);k+=cabe}};
    const ordem=[[I,Ve,R,Q,R,F],[R,Ve,R,Q,R,F],[I,Ve,R,Q,Ve,R],[Q,R,Ve,Q,R,F],[Ve,R,Q,R,R,F]][qual%5],lista=[];while(lista.length<N)lista.push(...ordem);lista.length=N;if(N>ordem.length)lista[N-1]=F;
    lista.forEach((q,i)=>{const b=i*16,d=16,pic=(qual%5===1&&q===R)||(i&&r()<lib*.45);toca(b,q,d,pic?'picado':q===F&&i===N-1?'fim':'');if(q===R&&lista[i-1]!==R){marca('Refrão',b);som('subida',b,-3);som('impacto',b,-2)}});marca('Entrada',0);marca('Saída',(N-1)*16);
    if(qual%5===2)curva(inteira,'filtro',[[0,.25],[Math.min(N-1,2)*16,1]]);if(qual%5===3&&o.recortes)for(let i=1;i<N;i+=2)v.clips.filter(c=>c.fonte&&c.ini+c.dur===i*16&&c.dur>4&&c.rep===1).forEach(c=>{c.dur-=2;por(v.pistas.find?.(p=>p.id===c.pista)||{id:c.pista},f,c.parte,i*16-2,c.rec+c.dur-2,2,{inv:true})});if(voz)eco(voz,(N-1)*16);
  }else{
    const ra=partes(A),rb=partes(B),Ra=melhor(ra,['Refrão','Verso']),Va=melhor(ra,['Verso','Ponte','Intro']),Rb=melhor(rb,['Refrão','Verso']),Vb=melhor(rb,['Verso','Ponte','Intro']);
    const vA=pista(A,de(A,'vocals'),-1),bA=A.pistas?pista(A,'base',-5):null,bB=pista(B,de(B,'drums'),-2),xB=B.pistas?pista(B,'bass',-3):null,vB=B.pistas?pista(B,'vocals',-2):null,T=N*16,k=qual%5;
    /* sem pistas separadas, o grave fica só com uma música de cada vez */
    if(!A.pistas){vA.fx[0]={tipo:'filtro',on:true,p:{modo:'grave',hz:220,q:.8}}}
    const buracos=[];const bases=(a,z)=>{fundo(bB,B,de(B,'drums'),a,z,Rb.batida);if(xB)fundo(xB,B,'bass',a,z,Rb.batida)};
    if(k===0||k===3){bases(k===3?0:0,T);for(let i=0;i<N;i++){const b=i*16,vezA=(i+(k===3?1:0))%2===0,q=i%4>1?[Ra,Rb]:[Va,Vb];if(vezA||!vB){if(!(!vB&&!vezA))picar(vA,A,de(A,'vocals'),b,q[0].batida+(Math.floor(i/4)*16)%Math.max(16,q[0].fim-q[0].batida),16);if(!vezA&&!vB&&k===0)buracos.push(i)}else por(vB,B,'vocals',b,q[1].batida,16);if(bA&&i%4===2)por(bA,A,'base',b,Ra.batida,16)}}
    else if(k===1){bases(0,T);const m=[8,4,4,2][Math.floor(r()*(1+3*lib))]||4;for(let i=0;i<N;i++){const b=i*16;if(i%4===3){por(vA,A,de(A,'vocals'),b+4,Ra.batida+8,8)}else por(vA,A,de(A,'vocals'),b+(i?0:4),Ra.batida+(i%2?m:0),m,{rep:Math.floor((i?16:12)/m)});if(vB&&i%4===3)por(vB,B,'vocals',b,Rb.batida,8)}if(bA)for(let i=2;i<N;i+=4)por(bA,A,'base',i*16,Ra.batida,16)}
    else if(k===2){const s=Math.max(1,Math.floor(N/3));for(let i=0;i<N;i++){const b=i*16,pausa=i&&i%s===s-1&&i<N-1;if(i>=1)bases(b,b+(pausa?12:16));picar(vA,A,de(A,'vocals'),b,(i<s?Va:Ra).batida+(i%2)*16,pausa?14:16);if(pausa)eco(vA,b+14);if(vB&&i>s&&i%3===0)por(vB,B,'vocals',b+8,Rb.batida,8);if(bA&&i>=s)por(bA,A,'base',b,Ra.batida+(i%2)*16,16)}curva(bB,'filtro',[[16,.2],[s*16,1]]);if(o.suaves)curva(vA,'volume',[[0,.35],[16,1]])}
    else{bases(8,T);for(let i=0;i<N;i++){const b=i*16;for(let q=0;q<16;q+=4){const deA=!vB||r()<.6;if(deA){if(r()<.8)por(vA,A,de(A,'vocals'),b+q,(i%2?Ra:Va).batida+q,4,r()<lib*.3?{inv:true}:r()<lib*.5&&o.repeticoes?{dur:1,rep:4}:{})}else por(vB,B,'vocals',b+q,Rb.batida+q,4)}if(bA&&i%3===2)por(bA,A,'base',b,Ra.batida,16)}}
    if(buracos.length&&!B.pistas)curva(bB,'graves',[[0,1]]);
    marca('Entrada',0);const s=[2,1,Math.max(1,Math.floor(N/3)),2,2][k];for(let i=s;i<N-1;i+=4){marca('Refrão',i*16);som('subida',i*16,-3);som('impacto',i*16,-2)}marca('Saída',(N-1)*16);for(let i=1;i<N;i++)if(r()<lib*.6)som(r()<.5?'estalo':'palma',i*16-1,-5);if(o.suaves&&k!==2)eco(vA,T-4);
    if(o.suaves){const p=Math.min(N-2,2)*16;v.passagens.push({id:id('t'),de:A.id,para:B.id,ini:p-8,fim:p,tipo:'graves',curvas:{...curvasPassagem('graves'),volume:{on:false,a:[[0,1],[1,1]],b:[[0,1],[1,1]]}}})}
  }
  v.pistas=[...pistas.values()];const ordem=['vocals','mix','base','drums','bass','sons'];v.pistas.sort((a,b)=>(a.fonte||'Z').localeCompare(b.fonte||'Z')||ordem.indexOf(a.parte)-ordem.indexOf(b.parte));v.marcas.sort((a,b)=>a.b-b.b);
  v.pistas=v.pistas.filter(p=>v.clips.some(c=>c.pista===p.id));return v;
}
/* montagem à mão: cada música inteira na sua pista, com uma passagem pronta entre elas */
function versaoVazia(S){
  const fs=S.fontes.filter(f=>f.usar&&f.an);if(!fs.length)throw Error('Traga pelo menos uma música.');const v=novaVersao('Minha montagem','Montada à mão, pista por pista',Math.round(fs[0].an.bpm*10)/10);let b=0;
  fs.forEach((f,i)=>{const t=Math.floor(batidas(f)/4)*4,ini=i?Math.max(0,b-16):0;const ps=(f.pistas?['vocals','base']:['mix']).map(x=>novaPista(f.id,x));v.pistas.push(...ps);for(const p of ps)v.clips.push({id:id('c'),pista:p.id,fonte:f.id,parte:p.parte,ini,rec:0,dur:t,rep:1,db:0});if(i)v.passagens.push({id:id('t'),de:fs[i-1].id,para:f.id,ini,fim:b,tipo:'graves',curvas:curvasPassagem()});v.marcas.push({nome:f.nome.slice(0,28),b:ini});b=ini+t});
  v.pistas.push(novaPista('','sons',-8));return v;
}
window.OFDJCriar={ESTILOS,DURACOES,PARTES,TIPOS_PASSAGEM,FX,NOMES,novaPista,novaVersao,curvasPassagem,criarVersao,versaoVazia,velocidade,batidas,partes,combina,acertoDeTom,subir,id};
})();
