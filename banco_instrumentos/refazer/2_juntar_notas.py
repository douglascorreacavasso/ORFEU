"""Junta as notas do banco: {classe: [(fonte, instrumento, nota int16 16 kHz)]}"""
import sys,os,glob,json,random,pickle,subprocess,re,collections,numpy as np,soundfile as sf,librosa,imageio_ffmpeg
import tinysoundfont as T
random.seed(3);D='banco_instrumentos/baixados/';B=collections.defaultdict(list)
def por(c,fonte,inst,x):
    x=np.asarray(x,'f4');x=x if x.ndim==1 else x.mean(1);i=np.flatnonzero(abs(x)>abs(x).max()*.02) if len(x) else []
    if len(i)<800:return
    x=x[i[0]:min(i[-1]+800,i[0]+16000*4)];x=x/abs(x).max()*.9;x[-200:]*=np.linspace(1,0,len(x[-200:]));B[c].append((fonte,inst,(x*32767).astype('i2')))
G={}
def g(c,*ps):
    for p in ps:G[p]=c
g('piano',0,1,2,3);g('piano_eletrico',4,5);g('cravo',6,7);g('mallets',8,9,10,11,12,13,14,108);g('orgao',16,17,18,19,20);g('acordeao',21,23);g('gaita',22);g('violao',24,25);g('guitarra',26,27,28,29,30);g('baixo',32,33,34,35,36,37);g('baixo_sint',38,39)
g('violino',40);g('viola_violoncelo',41,42,43);g('cordas',44,48,49);g('sintetizador',50,51,62,63,*range(80,96),98,99,100,102,103);g('harpa',45,46);g('coro',52,53);g('sintetizador',54);g('trompete',56,59);g('trombone_tuba',57,58);g('trompa',60);g('metais',61);g('saxofone',64,65,66,67);g('palhetas',68,69,70,71);g('flauta',72,73,74,75,77,79);g('banjo_sitar',104,105,106,107)
R={'baixo':(28,55),'baixo_sint':(28,55),'viola_violoncelo':(36,70),'trombone_tuba':(34,65),'violao':(40,80),'guitarra':(40,84),'flauta':(60,95),'violino':(55,95),'mallets':(55,95)}
s=T.Synth(samplerate=16000,gain=0);sid=s.sfload(D+'gu.sf2')
def nota(ch,prog,banco,k,v,dur,drum=False):
    s.program_select(ch,sid,banco,prog,drum) if drum else s.program_select(ch,sid,banco,prog)
    s.noteon(ch,k,v);a=np.frombuffer(bytes(s.generate(int(dur*16000))),'f4').reshape(-1,2).mean(1).copy();s.noteoff(ch,k);b=np.frombuffer(bytes(s.generate(8000)),'f4').reshape(-1,2).mean(1).copy();s.sounds_off(ch) if hasattr(s,'sounds_off') else None;s.generate(1600);return np.r_[a,b]
for p,c in G.items():
    lo,hi=R.get(c,(40,88))
    for banco in(0,8,11,12):
        if banco and (c not in('violao','guitarra','piano_eletrico','orgao','baixo','sintetizador')):continue
        try:
            for k in range(lo,hi,3 if c in('violao','guitarra') else 4):
                v=random.choice([60,85,110]);por(c,'sf2','gm%d.%d'%(banco,p),nota(0,p,banco,k,v,random.choice([.5,1,2])))
        except Exception as e:
            if not banco:print(p,e)
for kit in(0,8,16,25,32,40):
    for k in range(35,60):
        try:por('bateria','sf2','kit%d'%kit,nota(9,kit,128,k,random.choice([70,100,120]),.6,True))
        except Exception as e:print('kit',kit,e);break
print('sf2',{k:len(v) for k,v in B.items()})
def ler(f):
    r=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-t','6','-i',f,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True);return np.frombuffer(r.stdout,'<f4')
N={('guitar','acoustic'):'violao',('guitar','electronic'):'guitarra',('bass','electronic'):'baixo',('bass','synthetic'):'baixo_sint',('keyboard','acoustic'):'piano',('keyboard','electronic'):'piano_eletrico',('keyboard','synthetic'):'sintetizador',('mallet','acoustic'):'mallets',('organ','electronic'):'orgao',('flute','acoustic'):'flauta',('string','acoustic'):'cordas',('brass','acoustic'):'metais_n',('reed','acoustic'):'palhetas_n',('vocal','acoustic'):'coro',('flute','synthetic'):'sintetizador',('vocal','synthetic'):'sintetizador'}
J=collections.defaultdict(list)
for q in('test','valid'):
    for k,v in json.load(open(D+f'ns/nsynth-{q}/examples.json')).items():
        if 24<=v['pitch']<=96:J[v['instrument_str'],N[v['instrument_family_str'],v['instrument_source_str']]].append(D+f'ns/nsynth-{q}/audio/{k}.wav')
for (i,c),l in J.items():
    if c.endswith('_n'):continue     # metais e palhetas do NSynth nao dizem qual instrumento
    for f in random.sample(l,min(len(l),60)):por(c,'nsynth',i,sf.read(f)[0])
M=[('harmonica','gaita'),('organ','orgao'),('saxo','saxofone'),('recorder|ocarina|flute|picc','flauta'),('harpsi','cravo'),('strumstick|dan tranh|psaltery','banjo_sitar'),('harp','harpa'),('piano|upright','piano'),('tx81z',None),('kalimba|mbira|nyunga|balafon|glock|marimba|vibraphone|xylo|tubular|chimes','mallets'),('f horn','trompa'),('trombone|tuba','trombone_tuba'),('trumpet','trompete'),('cello|contrabass|viola','viola_violoncelo'),('solo violin','violino'),('violin','cordas'),('bassoon|clarinet|oboe','palhetas'),('siren|whistle|didger|wine|flexatone',None),('dioph|embranoph|percussion','bateria')]
for r in('vcsl','vsco'):
    for f in open(D+r+'.lst').read().split('\n'):
        p=f.lower()
        for m,c in M:
            if re.search(m,p):
                if c and os.path.exists(D+r+'/'+f):por(c,'cc0','/'.join(f.split('/')[:3 if r=='vcsl' else 2]) if c!='bateria' else r+'perc',ler(D+r+'/'+f))
                break
TJ={'bass-electric':'baixo','bassoon':'palhetas','cello':'viola_violoncelo','clarinet':'palhetas','contrabass':'viola_violoncelo','flute':'flauta','french-horn':'trompa','guitar-acoustic':'violao','guitar-electric':'guitarra','guitar-nylon':'violao','harmonium':'acordeao','harp':'harpa','organ':'orgao','piano':'piano','saxophone':'saxofone','trombone':'trombone_tuba','trumpet':'trompete','tuba':'trombone_tuba','violin':'violino','xylophone':'mallets'}
for d,c in TJ.items():
    l=sorted(glob.glob(D+'tj/samples/'+d+'/*.mp3'))or sorted(glob.glob(D+'tj/samples/'+d+'/*.*'))
    for f in l[:40]:por(c,'tonejs',d,ler(f))
for d,c in(('karoryfer.shinyguitar','guitarra'),('karoryfer.black-and-green-guitars','guitarra'),('spanish-classical-guitar','violao')):
    l=[y for y in glob.glob(D+d+'/**/*.*',recursive=True) if y.lower().endswith(('.wav','.flac'))]
    for f in random.sample(l,min(90,len(l))):por(c,'livre',d+'/'+f.split('/')[-2],ler(f))
pickle.dump(dict(B),open('banco_instrumentos/baixados/banco.pkl','wb'))
for c,v in sorted(B.items()):print(c,len(v),dict(collections.Counter(x[0] for x in v)),len({x[1] for x in v}))
